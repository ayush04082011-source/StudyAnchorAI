# StudyAnchor AI: Frontend (static HTML/CSS/JS)

## Before deploying
Open `js/config.js` and set your backend URL:

    window.API_BASE = "https://studyanchor-api.onrender.com";

## Run locally
    python -m http.server 5500      # open http://localhost:5500

## Deploy on Vercel
1. Push this folder to a GitHub repo.
2. Vercel -> Add New -> Project -> import the repo.
3. Framework preset: Other. No build command, no output directory.
4. Deploy. The Vercel URL is your live link.
