# StudyAnchor AI

**Turn any study material into a tutor that checks real understanding.**
Built for the Edvinci AI Hackathon 2026, track **AI for learning (PS-01)**.

| | |
|---|---|
| Live app | https://studyanchorai-studyanchor-frontend.vercel.app |
| Backend API | https://studyanchorai.onrender.com (docs at `/docs`) |
| Repo | https://github.com/ayush04082011-source/StudyAnchorAI |
| Demo video | _https://youtu.be/cstK7rZZ2fM?si=Br35aKVAgej2i6Ql_ |

> The backend runs on Render's free tier and sleeps when idle. The first request after a quiet period can take 30 to 60 seconds.

## The problem
Students re-read notes and feel like they are learning, but only testing yourself makes knowledge stick. Writing good questions and checking your own answers is slow, and general chatbots answer from the whole internet, make things up and never check understanding.

## Who it is for
Any student, in any country: a school student revising a chapter, a university student with 200 pages of slides, or someone studying for a certification, including people who study in a second language.

## What it does
The learner adds their own material. The tutor then asks questions, marks the typed answers, explains what was missing with a quote from the material, and keeps coming back to weak topics. Everything comes from the learner's material, not from the model's general knowledge.

## How it covers the 6 must-haves

| # | Must-have | How StudyAnchor does it |
|---|---|---|
| 1 | Upload or paste material (PDF and text) and show topics | Paste text or upload PDF / TXT / MD. PDFs are read with `pypdf`, keeping `[Page N]` markers. Gemini splits the material into 4 to 8 topics shown as chips. |
| 2 | Questions that test understanding | Questions rotate through **why**, **what would happen if**, **explain in your own words** and **spot the mistake**. |
| 3 | Marking with evidence | Free-text answers get a score out of 10, what was right, what was missing, and an exact quote with the page number when available. |
| 4 | Weak-topics view and practice mode | Scores are stored per topic. The Weak topics tab shows averages and bars. "Practise my weak topics" asks about the lowest-scoring topic. |
| 5 | Honest "not covered" answer | "Ask your material" returns `covered: false` and says so when the material does not contain the answer. |
| 6 | Choice of language | English, Hindi, Spanish, French and German for questions, feedback and doubt answers. |

**Extra features:** student login, face-verified attendance with streak (webcam photo checked once and never stored), a doubt chatbot, and a teacher dashboard with CSV export.

## Guardrails (responsible use)
- **Grounded answers only.** Prompts tell the model to use only the supplied material and never to mark something wrong using outside facts. Instead it should say what the material says.
- **Show the source.** Every mark and every answer includes a quote and, for PDFs, a page reference, so the learner can check it.
- **Delete on request.** The "Delete my material" button removes the material and the learner's scores for it from the database.
- **Camera photos are not stored.** The attendance photo is sent to the model once for a face check and then discarded.

## How it uses AI
**AI tool used at runtime: Google Gemini API** (called from the FastAPI backend over REST, model set by the `GEMINI_MODEL` environment variable, currently `gemini-3.8-flash`).

Gemini does real work in each step:

| Step | What the model does |
|---|---|
| Topic breakdown | Reads the material and returns structured JSON topics. |
| Question generation | Writes one question of a chosen type for a chosen topic, from the material only. |
| Marking | Compares the answer with the material and returns score, right, missing, quote and page as JSON. |
| Ask your material | Answers from the material or reports that it is not covered. |
| Doubt chatbot | Multi-turn tutor in the learner's language, using the material when relevant. |
| Face attendance | Vision check that one real face is visible in a webcam photo. |

**Prompting approach:** JSON-only output (`responseMimeType: application/json`), the full material in the prompt (up to 60,000 characters), explicit grounding rules, and the language set in every prompt.

**Plan for when the AI gets it wrong**
- Quotes and page numbers are shown with every verdict, so a wrong mark can be spotted and checked.
- Unreadable model output returns a clear retry message instead of a crash.
- Scores are clamped to 0 to 10, and a missing API key or a failed model call returns a plain error to the user.

**AI coding assistants** were also used to help write and debug the code. The design, testing and deployment were done by the team.

## Tech stack
- **Frontend:** plain HTML, CSS and JavaScript (no build step), deployed on Vercel.
- **Backend:** Python, FastAPI, SQLite, `httpx`, `pypdf`, deployed on Render.
- **AI:** Gemini API.

## Project structure
```
StudyAnchorAI/
├── studyanchor-backend/    FastAPI app, requirements.txt, render.yaml
├── studyanchor-frontend/   index.html, css/, js/ (config.js holds the backend URL)
└── sample/photosynthesis.txt   sample document for testing
```

## Run it locally
**Backend**
```
cd studyanchor-backend
python -m venv .venv
.venv\Scripts\activate          # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env          # then fill in the values (or set them in your shell)
uvicorn app.main:app --reload
```
Environment variables: `GEMINI_API_KEY` (required), `GEMINI_MODEL`, `TEACHER_KEY`.

**Frontend**
```
cd studyanchor-frontend
# set window.API_BASE in js/config.js to http://localhost:8000
python -m http.server 5500
```
Open http://localhost:5500.

## Deploy
- **Backend (Render):** Python 3 web service, root directory `studyanchor-backend`, build `pip install -r requirements.txt`, start `uvicorn app.main:app --host 0.0.0.0 --port $PORT`. Set `GEMINI_API_KEY`, `TEACHER_KEY`, `PYTHON_VERSION=3.12.3` and `GEMINI_MODEL`.
- **Frontend (Vercel):** root directory `studyanchor-frontend`, framework preset Other, no build command.

## Try it the way judges will
Use `sample/photosynthesis.txt` (or any 10 to 20 page PDF).
1. Log in with **Quick demo fill**, upload the sample, click **Build topics**, then answer five questions, some well and some badly.
2. Upload your own PDF and check the questions are about it.
3. In **Ask your material**, ask "Who won the 2018 football World Cup?" and expect a "not covered" answer.
4. Change the language at the top and generate a new question and feedback.
5. Answer two questions on the same topic badly, then open **Weak topics** and see the average drop.

## Main API routes
`POST /api/login`, `POST /api/upload`, `POST /api/material`, `DELETE /api/material/{id}`, `POST /api/question`, `POST /api/mark`, `GET /api/weak`, `POST /api/ask`, `POST /api/chat`, `GET/POST /api/attendance`, `GET /api/teacher/students`, `GET /api/teacher/export.csv`. Full list at `/docs`.

## Known limitations
- The whole material (up to 60,000 characters) goes into the prompt. There is no vector search yet, so very long books are truncated.
- Scanned PDFs and photos of handwriting are not read (no OCR yet).
- Grounding is enforced by prompts and shown with quotes. A quote is not automatically verified against the text.
- Free-tier hosting: the server sleeps when idle, and the SQLite database resets when Render redeploys.
- Login has no password, so it is not secure identity verification.

## Ideas for next steps
Adaptive difficulty, spaced repetition (weak topics returning after 1, 3 and 7 days), speech-to-text answers, OCR for scanned notes, and automatic checking that quotes exist in the material.
