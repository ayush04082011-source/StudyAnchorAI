import os, io, re, csv, json, sqlite3, base64, datetime
import httpx
from fastapi import FastAPI, HTTPException, UploadFile, File, Header, Query
from fastapi.responses import Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from pypdf import PdfReader

KEY = os.getenv("GEMINI_API_KEY", "")
MODEL = os.getenv("GEMINI_MODEL", "gemini-2.0-flash")  # change if Google retires it
TEACHER_KEY = os.getenv("TEACHER_KEY", "teacher123")
DB = os.getenv("DB_PATH", "studyanchor.db")

app = FastAPI(title="StudyAnchor AI")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

def db(sql, args=()):
    c = sqlite3.connect(DB); c.row_factory = sqlite3.Row
    rows = c.execute(sql, args).fetchall(); c.commit(); c.close()
    return rows

for s in [
    "CREATE TABLE IF NOT EXISTS students(id INTEGER PRIMARY KEY, name, cls, email UNIQUE, phone)",
    "CREATE TABLE IF NOT EXISTS materials(id INTEGER PRIMARY KEY, student_id, text, topics)",
    "CREATE TABLE IF NOT EXISTS stats(student_id, material_id, topic, n, s, PRIMARY KEY(student_id, material_id, topic))",
    "CREATE TABLE IF NOT EXISTS attendance(student_id, day, method, PRIMARY KEY(student_id, day))",
    "CREATE TABLE IF NOT EXISTS doubts(student_id, ts)",
]: db(s)

def ai(prompt, as_json=True, image_b64=None):
    if not KEY:
        raise HTTPException(500, "GEMINI_API_KEY is not set on the server")
    parts = [{"text": prompt}]
    if image_b64:
        parts.append({"inline_data": {"mime_type": "image/jpeg", "data": image_b64}})
    body = {"contents": [{"parts": parts}]}
    if as_json:
        body["generationConfig"] = {"responseMimeType": "application/json"}
    r = httpx.post(f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent",
                   params={"key": KEY}, json=body, timeout=90)
    if r.status_code != 200:
        raise HTTPException(502, "AI error: " + r.text[:200])
    t = r.json()["candidates"][0]["content"]["parts"][0]["text"]
    if not as_json:
        return t
    try:
        return json.loads(re.sub(r"^```(?:json)?|```$", "", t.strip(), flags=re.M).strip())
    except Exception:
        raise HTTPException(502, "AI returned an unreadable answer, please retry")

def material(mid):
    r = db("SELECT * FROM materials WHERE id=?", (mid,))
    if not r:
        raise HTTPException(404, "Material not found (it may have been deleted)")
    return r[0]

def base(mat, lang):
    return (f"You are a strict study tutor. Use ONLY the MATERIAL below, never outside knowledge. "
            f"Write every word you output in {lang}. Output ONLY valid JSON.\n\nMATERIAL:\n{mat['text'][:60000]}\n\n")

KINDS = ["a WHY question", "a WHAT WOULD HAPPEN IF question", "an EXPLAIN IN YOUR OWN WORDS question",
         "a SPOT THE MISTAKE question (write a short statement with one subtle mistake that contradicts the material and ask the learner to find and correct it)"]

class Login(BaseModel):
    name: str; cls: str; email: str; phone: str

@app.post("/api/login")
def login(b: Login):
    if not re.fullmatch(r"[\w.+-]+@gmail\.com", b.email.strip(), re.I):
        raise HTTPException(400, "Please use a valid Gmail address")
    ph = re.sub(r"\D", "", b.phone)
    if not 10 <= len(ph) <= 15:
        raise HTTPException(400, "Contact number must have 10 to 15 digits")
    if not b.name.strip() or not b.cls.strip():
        raise HTTPException(400, "Name and class are required")
    e = b.email.strip().lower()
    db("INSERT INTO students(name,cls,email,phone) VALUES(?,?,?,?) ON CONFLICT(email) DO UPDATE SET name=excluded.name, cls=excluded.cls, phone=excluded.phone",
       (b.name.strip(), b.cls.strip(), e, ph))
    r = db("SELECT * FROM students WHERE email=?", (e,))[0]
    return {"id": r["id"], "name": r["name"], "cls": r["cls"]}

@app.post("/api/upload")
async def upload(file: UploadFile = File(...)):
    raw = await file.read()
    if file.filename.lower().endswith(".pdf"):
        try:
            pages = PdfReader(io.BytesIO(raw)).pages
            text = "".join(f"[Page {i+1}]\n{p.extract_text() or ''}\n\n" for i, p in enumerate(pages))
        except Exception:
            raise HTTPException(400, "Could not read this PDF")
        if len(text.strip()) < 80:
            raise HTTPException(400, "No readable text found (scanned PDF?). Paste the text instead.")
        return {"text": text}
    return {"text": raw.decode("utf-8", "ignore")}

class Mat(BaseModel):
    student_id: int; text: str; lang: str = "English"

@app.post("/api/material")
def add_material(b: Mat):
    if len(b.text.strip()) < 80:
        raise HTTPException(400, "Please add more material")
    mid = db("INSERT INTO materials(student_id,text,topics) VALUES(?,?,'[]') RETURNING id", (b.student_id, b.text.strip()[:120000]))[0]["id"]
    m = material(mid)
    r = ai(base(m, b.lang) + 'Split the material into 4-8 topics. JSON: {"topics":[{"name":"short name","summary":"one sentence"}]}')
    topics = r.get("topics", [])
    db("UPDATE materials SET topics=? WHERE id=?", (json.dumps(topics), mid))
    return {"id": mid, "topics": topics}

@app.delete("/api/material/{mid}")
def del_material(mid: int):
    db("DELETE FROM materials WHERE id=?", (mid,)); db("DELETE FROM stats WHERE material_id=?", (mid,))
    return {"deleted": True}

class Qn(BaseModel):
    material_id: int; student_id: int; weak: bool = False; qi: int = 0; lang: str = "English"

@app.post("/api/question")
def question(b: Qn):
    m = material(b.material_id); topics = json.loads(m["topics"])
    if not topics:
        raise HTTPException(400, "No topics yet")
    st = {r["topic"]: r["s"] / r["n"] for r in db("SELECT * FROM stats WHERE material_id=? AND student_id=? AND n>0", (b.material_id, b.student_id))}
    if b.weak and st:
        name = min(st, key=st.get)
    else:
        name = topics[b.qi % len(topics)]["name"]
    r = ai(base(m, b.lang) + f'Topic: {name}. Write ONE question, specifically {KINDS[b.qi % 4]}, answerable from the material. JSON: {{"question":"..."}}')
    return {"topic": name, "kind": ["Why", "What if", "Explain", "Spot the mistake"][b.qi % 4], "question": r["question"]}

class Mk(BaseModel):
    material_id: int; student_id: int; topic: str; question: str; answer: str; lang: str = "English"

@app.post("/api/mark")
def mark(b: Mk):
    m = material(b.material_id)
    r = ai(base(m, b.lang) + f'Question: {b.question}\nStudent answer: {b.answer}\nMark using ONLY the material; never call something wrong using facts not in the material. '
           'JSON: {"score":0-10,"right":"what was right","missing":"what was missing","quote":"short exact quote from the material","page":"page number from [Page N] markers or empty"}')
    sc = max(0, min(10, float(r.get("score", 0))))
    db("INSERT INTO stats(student_id,material_id,topic,n,s) VALUES(?,?,?,1,?) ON CONFLICT(student_id,material_id,topic) DO UPDATE SET n=n+1, s=s+?",
       (b.student_id, b.material_id, b.topic, sc, sc))
    r["score"] = sc
    return r

@app.get("/api/weak")
def weak(material_id: int, student_id: int):
    m = material(material_id); got = {r["topic"]: r for r in db("SELECT * FROM stats WHERE material_id=? AND student_id=?", (material_id, student_id))}
    return [{"topic": t["name"], "n": got[t["name"]]["n"] if t["name"] in got else 0,
             "avg": round(got[t["name"]]["s"] / got[t["name"]]["n"], 1) if t["name"] in got else None} for t in json.loads(m["topics"])]

class Ask(BaseModel):
    material_id: int; question: str; lang: str = "English"

@app.post("/api/ask")
def ask(b: Ask):
    m = material(b.material_id)
    return ai(base(m, b.lang) + f'Student asks: {b.question}\nIf the material does not cover it, set covered=false and say honestly that this isn\'t covered in the material. '
              'JSON: {"covered":true|false,"answer":"...","quote":"exact short quote or empty","page":"page number or empty"}')

class Chat(BaseModel):
    student_id: int; material_id: int | None = None; history: list[dict]; lang: str = "English"

@app.post("/api/chat")
def chat(b: Chat):
    mat = ""
    if b.material_id:
        try: mat = material(b.material_id)["text"][:20000]
        except HTTPException: pass
    convo = "\n".join(f"{h['role']}: {h['content']}" for h in b.history[-12:])
    t = ai(f"You are a patient doubt-solving tutor. Reply in {b.lang}, step by step. If the student's material below is relevant, refer to it; otherwise say the answer is from general knowledge.\n\nMATERIAL:\n{mat}\n\nCONVERSATION:\n{convo}\n\ntutor:", as_json=False)
    db("INSERT INTO doubts VALUES(?,?)", (b.student_id, datetime.datetime.utcnow().isoformat()))
    return {"reply": t}

class Att(BaseModel):
    student_id: int; method: str = "manual"; image: str | None = None

def att_status(sid):
    days = sorted(r["day"] for r in db("SELECT day FROM attendance WHERE student_id=?", (sid,)))
    d, n = datetime.date.today(), 0
    while d.isoformat() in days:
        n += 1; d -= datetime.timedelta(days=1)
    return {"days": days, "streak": n, "today": datetime.date.today().isoformat() in days}

@app.get("/api/attendance")
def att_get(student_id: int):
    return att_status(student_id)

@app.post("/api/attendance")
def att_mark(b: Att):
    method = "manual"
    if b.method == "face":
        if not b.image:
            raise HTTPException(400, "No image received")
        r = ai('Is one real human face clearly visible in this photo (not a printed photo or screen)? JSON: {"face":true|false}',
               image_b64=b.image.split(",")[-1])
        if not r.get("face"):
            raise HTTPException(400, "No clear face found. Look at the camera and try again.")
        method = "face_scan"
    db("INSERT OR IGNORE INTO attendance VALUES(?,?,?)", (b.student_id, datetime.date.today().isoformat(), method))
    return att_status(b.student_id)

def roster():
    out = []
    for s in db("SELECT * FROM students"):
        a = db("SELECT COUNT(*) c FROM attendance WHERE student_id=?", (s["id"],))[0]["c"]
        st = db("SELECT COALESCE(SUM(n),0) n, COALESCE(SUM(s),0) s FROM stats WHERE student_id=?", (s["id"],))[0]
        d = db("SELECT COUNT(*) c FROM doubts WHERE student_id=?", (s["id"],))[0]["c"]
        out.append({"name": s["name"], "cls": s["cls"], "email": s["email"], "phone": s["phone"], "days_present": a,
                    "answers": st["n"], "avg_score": round(st["s"] / st["n"], 1) if st["n"] else None, "doubts": d})
    return out

@app.get("/api/teacher/students")
def teacher(x_teacher_key: str = Header("")):
    if x_teacher_key != TEACHER_KEY:
        raise HTTPException(401, "Wrong teacher key")
    return roster()

@app.get("/api/teacher/export.csv")
def export(key: str = Query("")):
    if key != TEACHER_KEY:
        raise HTTPException(401, "Wrong teacher key")
    rows = roster(); f = io.StringIO()
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys()) if rows else ["name"]); w.writeheader(); w.writerows(rows)
    return Response(f.getvalue(), media_type="text/csv", headers={"Content-Disposition": "attachment; filename=students.csv"})

@app.get("/")
def health():
    return {"ok": True, "app": "StudyAnchor AI"}
