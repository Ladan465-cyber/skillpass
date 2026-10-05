# SkillPass Nigeria
*Trusted Credentials. Verified Skills. Better Opportunities.*

Evidence-based credential platform. Every qualification, certificate and experience claim is matched **by ID** against the issuing organization's own records, and shows **who vouched for it and how strongly**.

## Roles
| Portal | Who | What it does |
|---|---|---|
| Individual | Anyone | Claims degrees, certificates and experience; edits/deletes/appeals; builds skills backed by projects; controls search privacy; downloads a live PDF certificate |
| Organization | Institution, training academy or company (one merged portal, multiple staff logins) | Registers with a type and offerings; once approved, uploads records (pasted or CSV/Excel), reviews unmatched claims, searches candidates |
| Employer | Recruiters | Self-serve signup, no approval — quick single-skill search or full job-requirement matching across several skills |
| Admin | Platform | Approves organizations and individual offerings, edits organization details, manages users, audit log, workforce analytics |

## How claiming and matching works
1. Pick an organization. A green line confirms it's registered; choosing "it isn't listed" and typing a name gives live red/amber/green feedback via `/orgs/check`.
2. A degree's qualification dropdown only lists levels that institution is admin-approved to award.
3. An ID is required: matric/registration number, certificate serial, or staff ID — never matched on name alone.
4. A match verifies instantly with a QR-backed credential ID; otherwise it waits in that organization's review queue (which expires after 30 days, and a decline can be appealed once).
5. **Revocation and suspension are reflected live** everywhere a claim is shown — the individual's own dashboard, the certificate, and the public verify page — not only at the moment of verification.

## Assurance levels (used for skill scoring)
L0 self-reported · L1 link provided · L2 vouched by a named person (single-use link; emailed if SMTP is configured, otherwise shown on screen) · L3 confirmed by a company/organization · L4 issued from an institution/academy record. **High** needs 8+ points, two kinds of evidence, and at least one item at L2+. Projects are always supporting evidence, never a stand-alone credential.

## Privacy and accounts
- Individuals can hide themselves from employer/organization search while keeping their own shareable link working (`searchable` setting).
- Public links use a random slug (`/p/SLUG`), not a guessable number.
- Password reset is self-serve (`/forgot-password`); the email is sent if SMTP is configured, otherwise the reset link is returned directly (demo mode).
- Organizations can add and remove staff logins under the same account.
- Basic in-memory rate limiting on login, registration, password reset and claim creation.

## The SkillPass Certificate
A PDF generated fresh on every download (`/public/certificate/{slug}.pdf`), with a QR code (if `qrcode`+`Pillow` are installed) linking back to the public profile, listing only **verified** degrees, certificates and experience, plus skills with their evidence. Updates automatically — nothing to regenerate.

## Structure
```
backend/   FastAPI + SQLAlchemy (SQLite by default, MySQL optional) + fpdf2/qrcode/Pillow (certificate) + openpyxl (Excel upload)
  app/core.py models.py main.py seed.py export_schema.py     tests/test_api.py
  Dockerfile  render.yaml  .env.production.example
frontend/  React + Vite + Tailwind + React Router + React Query + Axios + Recharts + qrcode.react
  src/pages/  Auth, Individual, Organization, Employer, Admin, Public (verify / profile / attest / reset-password)
  vercel.json  .env.production.example
DEPLOY.md  — Vercel + Render + Aiven deployment walkthrough
```

## Setup (no database server needed)
**Backend** (terminal 1)
```
cd backend
python -m venv .venv
.venv\Scripts\activate          # Mac/Linux: source .venv/bin/activate
pip install -r requirements.txt
python -m app.seed
uvicorn app.main:app --reload    # http://localhost:8000/docs
```
**Frontend** (terminal 2): `cd frontend && npm install && npm run dev` then open http://localhost:5173

**Upgrading from an earlier version:** stop the server, delete `backend/skillpass.db`, and run `python -m app.seed` again — the tables changed again in this version.

Optional MySQL/XAMPP: `pip install -r requirements-mysql.txt`, create an empty `skillpass` database and set `DATABASE_URL=mysql+pymysql://root:@localhost:3306/skillpass` before seeding.

## Demo accounts (password `Skillpass@2026`)
habib@skillpass.ng (individual) · registrar@newgate.edu.ng (institution) · academy@abujacode.ng (academy) · hr@company.ng (company) · admin@skillpass.ng (admin). Employers self-register freely — there is no seeded employer account.

## Demo script
1. **Offering-gated degree:** as Habib, the PhD level won't even appear for Newgate until Admin approves it. Claim *MSc, Data Science, 2024* (ext ID `NGU/22/0088`) — verified with a QR.
2. **Unregistered organization:** try claiming a certificate and choose "it isn't listed" — type a made-up academy name and watch the red message appear live.
3. **Revocation visibility:** as the institution, revoke Habib's degree record — his own dashboard, not just `/verify`, now shows Revoked.
4. **Suspension cascade:** as Admin, suspend Abuja Code Academy — Habib's certificate drops to L0; reinstate it.
5. **Appeal:** add an experience at a company with a staff ID that won't match, let the company decline it, then click Appeal as Habib.
6. **Job matching:** register a fresh employer and use "Match a job requirement" with Python + SQL, both Medium — Habib should be the top match.
7. **CSV upload:** as the institution, upload a small `.csv` of graduate records instead of pasting lines.
8. **Privacy:** as Habib, turn off "Show my profile in searches" and confirm he disappears from employer search but his public link still works.
9. **Password reset:** from the sign-in page, use "Forgot password?" — the link appears on screen since no email service is configured by default.

## Tests
`cd backend && pip install -r requirements-dev.txt && pytest -q` — 46 tests on a temporary SQLite database.

## Known limits
Email sending, QR generation and Excel upload are all best-effort fallbacks: if `fpdf2`, `qrcode`/`Pillow`, or `openpyxl` aren't installed, the certificate still generates (without a QR) or Excel upload fails with a clear message — CSV upload and the plain certificate always work. Rate limiting is in-memory and per-process, fine for one instance, not for multiple workers. No real identity checks (NIN/BVN) and no direct NUC/CAC integration — these need a licensed third-party provider and are out of scope. Project-ownership verification (checking a code in a GitHub README) is not built. The talent map uses approximate positions; the demand index is illustrative. No frontend automated tests.
