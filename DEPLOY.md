# Deploying SkillPass Nigeria (free tier: Vercel + Render + Aiven)

This mirrors the FinGuard Bank setup: frontend on Vercel, backend on Render, MySQL on Aiven, code on GitHub.
None of these steps have been run or tested here — follow them on your own machine/accounts and tell me
what errors come up.

## 1. Push the code to GitHub
Create a repo, push this whole `skillpass` folder (backend and frontend) to it.

## 2. Database: Aiven MySQL (free tier)
1. Create a free MySQL service on Aiven.
2. Copy its connection URL and convert it to this form:
   `mysql+pymysql://USER:PASSWORD@HOST:PORT/DBNAME`
3. Create the database if Aiven didn't make one, then from your machine:
   ```
   cd backend
   pip install -r requirements.txt -r requirements-mysql.txt
   set DATABASE_URL=mysql+pymysql://USER:PASSWORD@HOST:PORT/DBNAME
   python -m app.seed
   ```

## 3. Backend: Render
1. New Web Service → connect the GitHub repo → root directory `backend`.
2. Build command: `pip install -r requirements.txt -r requirements-mysql.txt`
3. Start command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
4. Environment variables (see `backend/.env.production.example`): `DATABASE_URL`, `JWT_SECRET` (generate a long random string), `PUBLIC_BASE_URL` (set after step 4, once you know the Vercel URL), `ENV=production`.
5. A `render.yaml` blueprint is included if you'd rather import it directly.
6. Once deployed, open `https://your-backend.onrender.com/docs` to confirm it's live.

## 4. Frontend: Vercel
1. New Project → import the repo → root directory `frontend`.
2. Framework preset: Vite. Build command `npm run build`, output directory `dist`.
3. Environment variable: `VITE_API_URL=https://your-backend.onrender.com`.
4. Deploy, then copy the resulting URL back into Render's `PUBLIC_BASE_URL`.

## 5. Email (optional)
Leave `SMTP_*` unset to keep demo mode (links shown on screen). To send real emails, use something like a Gmail account with an [app password](https://support.google.com/accounts/answer/185833), or any SMTP provider's free tier, and set `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASS`, `MAIL_FROM`.

## 6. Known gaps in this deployment path
- **Uploaded files and the SQLite fallback don't persist on Render's free tier** (its filesystem resets on redeploy) — this is exactly why step 2 uses a real hosted MySQL instead of the local SQLite default. Evidence-file uploads (`UPLOAD_DIR`) have the same problem: they will be lost on redeploy unless you attach a persistent disk or move them to object storage (e.g. S3-compatible storage) — not built here.
- **Rate limiting is per-process and in-memory** (see `core.py`) — fine for a single Render instance, not correct if you scale to multiple instances/workers.
- The admin account, demo organizations, etc. only exist if you ran `python -m app.seed` against the production database.
