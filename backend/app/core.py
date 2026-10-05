import os, hmac, hashlib, secrets, pathlib, datetime as dt
import jwt
from dotenv import load_dotenv
from fastapi import Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, DeclarativeBase

# Load backend/.env before reading any environment variables
load_dotenv(pathlib.Path(__file__).resolve().parent.parent / ".env")

# MySQL only: no SQLite fallback
DB_URL = os.getenv("DATABASE_URL")
if not DB_URL:
    raise RuntimeError("DATABASE_URL is not set. Add it to backend/.env")
SECRET = os.getenv("JWT_SECRET", "dev-only-change-me")
engine = create_engine(DB_URL, pool_pre_ping=True, pool_recycle=280,
                       connect_args={"ssl": {"ca": os.getenv("DB_SSL_CA")}} if os.getenv("DB_SSL_CA") else {})
SessionLocal = sessionmaker(bind=engine, autoflush=False)

class Base(DeclarativeBase): pass

def get_db():
    db = SessionLocal()
    try: yield db
    finally: db.close()

def hash_pw(p, salt=None):
    salt = salt or secrets.token_hex(8)
    return salt + "$" + hashlib.pbkdf2_hmac("sha256", p.encode(), salt.encode(), 100_000).hex()

def check_pw(p, h): return hmac.compare_digest(hash_pw(p, h.split("$")[0]), h)

def make_token(uid, role):
    return jwt.encode({"sub": str(uid), "role": role, "exp": dt.datetime.utcnow() + dt.timedelta(hours=12)}, SECRET, "HS256")

def new_slug():
    return secrets.token_urlsafe(9).replace("_", "").replace("-", "")[:12]

# ---------- email (best-effort; falls back to "show the link" demo mode when unconfigured) ----------
SMTP_HOST = os.getenv("SMTP_HOST", ""); SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER = os.getenv("SMTP_USER", ""); SMTP_PASS = os.getenv("SMTP_PASS", "")
MAIL_FROM = os.getenv("MAIL_FROM", "SkillPass Nigeria <no-reply@skillpass.ng>")
PUBLIC_BASE_URL = os.getenv("PUBLIC_BASE_URL", "http://localhost:5173")
EMAIL_CONFIGURED = bool(SMTP_HOST and SMTP_USER and SMTP_PASS)

def send_email(to: str, subject: str, body: str) -> bool:
    """Returns True if actually sent. If SMTP isn't configured, the caller should fall back to
    returning the link in the API response (demo mode) instead of silently losing it."""
    if not EMAIL_CONFIGURED: return False
    try:
        import smtplib
        from email.mime.text import MIMEText
        msg = MIMEText(body); msg["Subject"] = subject; msg["From"] = MAIL_FROM; msg["To"] = to
        with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=10) as s:
            s.starttls(); s.login(SMTP_USER, SMTP_PASS); s.send_message(msg)
        return True
    except Exception:
        return False  # never let a mail failure break the request; caller falls back to demo mode

# ---------- minimal in-memory rate limiter (per process; fine for a single-instance demo, not for a
# multi-worker production deployment, where a shared store such as Redis would be needed) ----------
_hits: dict[str, list[float]] = {}
def rate_limited(key: str, limit: int, window_seconds: int) -> bool:
    if os.getenv("DISABLE_RATE_LIMIT") == "1": return False  # the automated test suite disables this globally and re-enables it only for its own rate-limit test
    t = dt.datetime.utcnow().timestamp()
    hits = [h for h in _hits.get(key, []) if h > t - window_seconds]
    hits.append(t); _hits[key] = hits
    return len(hits) > limit

oauth = OAuth2PasswordBearer(tokenUrl="auth/login")

def current_user(token=Depends(oauth), db=Depends(get_db)):
    from .models import User
    try: uid = int(jwt.decode(token, SECRET, ["HS256"])["sub"])
    except Exception: raise HTTPException(401, "Invalid or expired token")
    u = db.get(User, uid)
    if not u: raise HTTPException(401, "Unknown user")
    return u

def require(*roles):
    def dep(u=Depends(current_user)):
        if u.role not in roles: raise HTTPException(403, "Not allowed for your role")
        return u
    return dep
