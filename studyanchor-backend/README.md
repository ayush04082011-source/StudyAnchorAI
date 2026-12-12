# StudyAnchor AI: Backend (FastAPI)

## Run locally
    python -m venv .venv && .venv\Scripts\activate
    pip install -r requirements.txt
    copy .env.example .env      # then fill in the values
    uvicorn app.main:app --reload

Open http://localhost:8000/docs to try the API.

## Deploy on Render
1. Push this folder to a GitHub repo.
2. Render -> New -> Web Service -> pick the repo.
3. Build: `pip install -r requirements.txt`
4. Start: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
5. Environment: `GEMINI_API_KEY`, `TEACHER_KEY`, optional `GEMINI_MODEL`.
6. Your backend URL is shown at the top, like https://studyanchor-api.onrender.com
   Visiting it should show {"ok": true}.
