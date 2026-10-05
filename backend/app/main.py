import os, csv, io, pathlib, secrets, datetime as dt
from typing import Optional
from fastapi import FastAPI, Depends, HTTPException, UploadFile, File, Form, Response, Request
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel
from sqlalchemy import select, func
from .core import (Base, engine, get_db, hash_pw, check_pw, make_token, require, current_user,
                   new_slug, send_email, rate_limited, PUBLIC_BASE_URL, SECRET)
from .models import (Organization, Offering, User, OrgRecord, Claim, VerificationRequest, Attestation,
                     Skill, Project, EvidenceFile, AuditLog, QUALS, now)

app = FastAPI(title="SkillPass Nigeria API", version="4.0")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173", PUBLIC_BASE_URL],
                      allow_origin_regex=r"https://.*\.onrender\.com", allow_methods=["*"], allow_headers=["*"])

@app.on_event("startup")
def init():
    Base.metadata.create_all(engine)
    if os.getenv("ENV") == "production" and SECRET == "dev-only-change-me":
        raise RuntimeError("Refusing to start in production with the default JWT_SECRET. Set a real JWT_SECRET.")

def out(o, *cols): return {c: getattr(o, c) for c in cols}
def log(db, u, action, detail=""):
    db.add(AuditLog(actor_id=u.id if u else None, action=action, detail=detail)); db.commit()
def count(db, model, *where): return db.scalar(select(func.count()).select_from(model).where(*where)) or 0
def code(): return secrets.token_hex(5).upper()
def unique_slug(db):
    while True:
        s = new_slug()
        if not db.scalar(select(User).where(User.public_slug == s)): return s
FREE_MAIL = {"gmail.com", "yahoo.com", "hotmail.com", "outlook.com", "icloud.com"}

def client_ip(req: Request): return req.client.host if req and req.client else "unknown"
def guard_rate(req: Request, bucket: str, limit: int, window: int):
    if rate_limited(f"{bucket}:{client_ip(req)}", limit, window):
        raise HTTPException(429, "Too many attempts. Please wait a bit and try again.")

# ---------- auth ----------
class Reg(BaseModel):
    name: str; email: str; password: str; role: str = "individual"; state: str = ""; company: str = ""
    org_name: str = ""; org_type: str = ""; website: str = ""; accreditation: str = ""; offerings: list[str] = []

def user_out(u): return out(u, "id", "name", "email", "role", "org_id", "state", "company", "searchable", "public_slug")

@app.get("/meta/qualifications", tags=["public"])
def qualifications(): return QUALS

@app.post("/auth/register", status_code=201, tags=["auth"])
def register(b: Reg, request: Request, db=Depends(get_db)):
    guard_rate(request, "register", 10, 3600)
    if b.role not in ("individual", "organization", "employer"): raise HTTPException(400, "Invalid role")
    if len(b.password) < 8: raise HTTPException(400, "Password must be at least 8 characters")
    email = b.email.lower().strip()
    if db.scalar(select(User).where(User.email == email)): raise HTTPException(409, "Email already registered")
    org_id = None
    if b.role == "organization":
        if b.org_type not in ("institution", "academy", "company"): raise HTTPException(400, "Choose the organization type")
        o = Organization(name=b.org_name or b.name, org_type=b.org_type, website=b.website, official_email=email, accreditation=b.accreditation)
        db.add(o); db.flush(); org_id = o.id
        if b.org_type in ("institution", "academy"):
            labels = [x.strip() for x in b.offerings if x.strip()]
            if b.org_type == "institution":
                bad = [x for x in labels if x not in QUALS]
                if bad: raise HTTPException(400, f"Unknown qualification level(s): {', '.join(bad)}")
            db.add_all([Offering(org_id=o.id, label=l) for l in dict.fromkeys(labels)])
    u = User(name=b.name, email=email, password_hash=hash_pw(b.password), role=b.role, state=b.state, company=b.company, org_id=org_id, public_slug=unique_slug(db))
    db.add(u); db.commit(); log(db, u, "register", b.role)
    return {"id": u.id}

@app.post("/auth/login", tags=["auth"])
def login(request: Request, f: OAuth2PasswordRequestForm = Depends(), db=Depends(get_db)):
    guard_rate(request, "login", 20, 600)
    u = db.scalar(select(User).where(User.email == f.username.lower().strip()))
    if not u or not check_pw(f.password, u.password_hash): raise HTTPException(401, "Incorrect email or password")
    log(db, u, "login")
    return {"access_token": make_token(u.id, u.role), "user": user_out(u)}

@app.get("/auth/me", tags=["auth"])
def me(u=Depends(current_user)): return user_out(u)

class Forgot(BaseModel): email: str
class Reset(BaseModel): token: str; password: str

@app.post("/auth/forgot-password", tags=["auth"])
def forgot(b: Forgot, request: Request, db=Depends(get_db)):
    guard_rate(request, "forgot", 5, 3600)
    u = db.scalar(select(User).where(User.email == b.email.lower().strip()))
    if not u: return {"sent": True}  # don't reveal whether the email exists
    u.reset_token, u.reset_expires = secrets.token_urlsafe(24), now() + dt.timedelta(hours=1)
    db.commit()
    link = f"{PUBLIC_BASE_URL}/reset-password/{u.reset_token}"
    sent = send_email(u.email, "Reset your SkillPass password", f"Reset your password: {link}\nThis link expires in 1 hour.")
    log(db, u, "forgot_password", "")
    return {"sent": True, "demo_link": None if sent else link}  # demo_link only present when email sending isn't configured

@app.post("/auth/reset-password", tags=["auth"])
def reset(b: Reset, db=Depends(get_db)):
    if len(b.password) < 8: raise HTTPException(400, "Password must be at least 8 characters")
    u = db.scalar(select(User).where(User.reset_token == b.token))
    if not u or not u.reset_expires or u.reset_expires < now(): raise HTTPException(400, "This reset link is invalid or has expired")
    u.password_hash, u.reset_token, u.reset_expires = hash_pw(b.password), None, None
    db.commit(); log(db, u, "reset_password", ""); return {"ok": True}

class SettingsIn(BaseModel): searchable: Optional[bool] = None

@app.patch("/me/settings", tags=["individual"])
def update_settings(b: SettingsIn, u=Depends(require("individual")), db=Depends(get_db)):
    if b.searchable is not None: u.searchable = b.searchable
    db.commit(); return user_out(u)

# ---------- organizations: public lookup ----------
def org_out(db, o, offerings=False):
    d = out(o, "id", "name", "org_type", "website", "status")
    if offerings: d["offerings"] = [x.label for x in db.scalars(select(Offering).where(Offering.org_id == o.id, Offering.approved == True))]
    return d

@app.get("/orgs", tags=["public"])
def orgs(org_type: str = "", db=Depends(get_db)):
    q = select(Organization).where(Organization.status == "approved")
    if org_type: q = q.where(Organization.org_type == org_type)
    return [org_out(db, o, offerings=True) for o in db.scalars(q)]

@app.get("/orgs/check", tags=["public"])
def check_org(name: str, org_type: str = "", db=Depends(get_db)):
    """Used while an individual types an organization name that isn't in the approved dropdown,
    so they get immediate red/green feedback instead of a silent guess."""
    name = name.strip()
    if not name: return {"status": "empty"}
    q = select(Organization).where(func.lower(Organization.name) == name.lower())
    if org_type: q = q.where(Organization.org_type == org_type)
    o = db.scalar(q)
    if not o: return {"status": "not_found"}
    if o.status == "approved": return {"status": "approved", "id": o.id}
    return {"status": o.status}  # pending | rejected | suspended

# ---------- assurance levels & scoring ----------
PTS = {0: 1, 1: 2, 2: 3, 3: 4, 4: 5}

def org_approved(db, oid):
    o = db.get(Organization, oid) if oid else None
    return bool(o and o.status == "approved")

def claim_level(db, c):
    if c.kind == "certificate": return 4 if (c.status == "verified" and c.record_id and org_approved(db, c.org_id)) else (1 if c.url else 0)
    if c.kind == "experience": return 3 if (c.status == "verified" and c.record_id and org_approved(db, c.org_id)) else (2 if (c.status == "verified" and c.attested_by) else 0)
    return 0

def org_name(db, oid):
    o = db.get(Organization, oid) if oid else None
    return o.name if o else ""

def live_status(db, c):
    """Status as currently true: a revoked underlying record overrides what was stored at verification time,
    so revocation is visible everywhere a claim is shown, not just on the public /verify page."""
    if c.record_id:
        r = db.get(OrgRecord, c.record_id)
        if r and r.status == "revoked": return "revoked"
    return c.status

def claim_out(db, c):
    st = live_status(db, c); lv = claim_level(db, c) if st != "revoked" else 0
    by = org_name(db, c.org_id) if lv in (3, 4) else (c.attested_by if lv == 2 else "")
    appeal_eligible = st == "rejected" and db.scalar(select(VerificationRequest).where(VerificationRequest.claim_id == c.id, VerificationRequest.status == "declined", VerificationRequest.appealed == False)) is not None
    return {**out(c, "id", "kind", "ext_id", "level", "title", "year", "duration", "skill", "issuer", "url", "credential_code", "note"),
            "status": st, "organization": org_name(db, c.org_id), "assurance": lv, "vouched_by": by, "can_appeal": appeal_eligible}

def evidence(db, uid, skill):
    s = skill.lower(); by = {}
    for c in db.scalars(select(Claim).where(Claim.user_id == uid, Claim.kind.in_(("certificate", "experience")), func.lower(Claim.skill) == s)):
        lv = claim_level(db, c) if live_status(db, c) != "revoked" else 0
        by.setdefault(c.kind, []).append(lv)
    for p in db.scalars(select(Project).where(Project.user_id == uid, func.lower(Project.skill) == s)):
        by.setdefault("project", []).append(1 if (p.github_url or p.demo_url) else 0)
    score = sum(PTS[l] for ls in by.values() for l in sorted(ls, reverse=True)[:2])
    top = max((l for ls in by.values() for l in ls), default=0)
    level = "High" if score >= 8 and len(by) >= 2 and top >= 2 else "Medium" if score >= 4 else "Low"
    return {"skill": skill, "certificates": len(by.get("certificate", [])), "experience": len(by.get("experience", [])),
            "projects": len(by.get("project", [])), "score": score, "level": level, "top_assurance": top}

def profile(db, uid):
    u = db.get(User, uid)
    claims = list(db.scalars(select(Claim).where(Claim.user_id == uid)))
    by_kind = lambda k: [claim_out(db, c) for c in claims if c.kind == k]
    skills = list(db.scalars(select(Skill).where(Skill.user_id == uid)))
    projects = [{**out(p, "id", "title", "description", "technologies", "skill", "github_url", "demo_url")} for p in db.scalars(select(Project).where(Project.user_id == uid))]
    skill_rows = [{**evidence(db, uid, s.name), "id": s.id} for s in skills]
    return {"user": out(u, "id", "name", "state", "public_slug"), "degrees": by_kind("degree"), "certifications": by_kind("certificate"),
            "experience": by_kind("experience"), "skills": skill_rows, "projects": projects}

def resolve_individual(db, ref: str):
    u = db.scalar(select(User).where(User.public_slug == ref, User.role == "individual"))
    if not u and ref.isdigit(): u = db.scalar(select(User).where(User.id == int(ref), User.role == "individual"))
    if not u: raise HTTPException(404, "Profile not found")
    return u

# ---------- individual: claims ----------
IND = Depends(require("individual"))

class ClaimIn(BaseModel):
    kind: str; org_id: Optional[int] = None; ext_id: str = ""; level: str = ""; title: str
    year: Optional[int] = None; duration: str = ""; skill: str = ""; issuer: str = ""; url: str = ""

def find_org(db, oid, kinds=None):
    o = db.get(Organization, oid)
    if not o or o.status != "approved": raise HTTPException(400, "That organization is not verified on SkillPass")
    if kinds and o.org_type not in kinds: raise HTTPException(400, "That organization does not offer this")
    return o

def match(db, org, kind, u, ext_id, title, year):
    return db.scalar(select(OrgRecord).where(OrgRecord.org_id == org.id, OrgRecord.kind == kind, OrgRecord.status == "active",
                     func.lower(OrgRecord.ext_id) == ext_id.strip().lower(), func.lower(OrgRecord.holder_name) == u.name.strip().lower()))

@app.get("/me/profile", tags=["individual"])
def my_profile(u=IND, db=Depends(get_db)): return profile(db, u.id)

@app.post("/me/claims", status_code=201, tags=["individual"])
def add_claim(b: ClaimIn, request: Request, u=IND, db=Depends(get_db)):
    guard_rate(request, "claim", 40, 3600)
    if b.kind not in ("degree", "certificate", "experience"): raise HTTPException(400, "Invalid claim kind")
    c = Claim(user_id=u.id, kind=b.kind, title=b.title.strip(), year=b.year, duration=b.duration, skill=b.skill.strip(), issuer=b.issuer.strip(), url=b.url, ext_id=b.ext_id.strip())
    rec = None
    if b.kind == "degree":
        if b.org_id:
            org = find_org(db, b.org_id, ("institution",))
            if not b.ext_id: raise HTTPException(400, "Enter your matric / registration number")
            if not b.level: raise HTTPException(400, "Choose a qualification level")
            if not db.scalar(select(Offering).where(Offering.org_id == org.id, Offering.label == b.level, Offering.approved == True)):
                raise HTTPException(400, f"{org.name} is not approved on SkillPass to award {b.level}")
            c.org_id, c.level = org.id, b.level
            rec = match(db, org, "degree", u, b.ext_id, b.title, b.year)
        else:
            if not b.issuer: raise HTTPException(400, "Enter your institution's name, or choose one on SkillPass")
            c.level = b.level  # self-reported: institution isn't on SkillPass, so nothing to match against

    elif b.kind == "certificate":
        if b.org_id:
            org = find_org(db, b.org_id)
            if not b.ext_id: raise HTTPException(400, "Enter the certificate ID / serial number")
            c.org_id, c.issuer = org.id, org.name
            rec = match(db, org, "certificate", u, b.ext_id, b.title, b.year)
        elif not b.issuer: raise HTTPException(400, "Enter the issuer name")

    else:  # experience
        if b.org_id:
            org = find_org(db, b.org_id)
            if not b.ext_id: raise HTTPException(400, "Enter your staff ID")
            c.org_id, c.issuer = org.id, org.name
            rec = match(db, org, "experience", u, b.ext_id, b.title, b.year)
        elif not b.issuer: raise HTTPException(400, "Enter the organization name, or pick one on SkillPass")

    if rec:
        c.status, c.record_id = "verified", rec.id
        if b.kind in ("degree", "certificate"): c.credential_code = code()
        if b.kind == "experience" and rec.duration: c.duration = rec.duration
    db.add(c); db.flush()
    if b.org_id and not rec: db.add(VerificationRequest(org_id=b.org_id, claim_id=c.id))
    db.commit(); log(db, u, "add_claim", f"{b.kind}: {'matched' if rec else ('self-reported' if not b.org_id else 'pending review')}")
    return claim_out(db, c)

@app.delete("/me/claims/{cid}", tags=["individual"])
def delete_claim(cid: int, u=IND, db=Depends(get_db)):
    c = db.get(Claim, cid)
    if not c or c.user_id != u.id: raise HTTPException(404, "Claim not found")
    db.query(VerificationRequest).filter(VerificationRequest.claim_id == cid).delete()
    db.query(Attestation).filter(Attestation.claim_id == cid).delete()
    db.delete(c); db.commit(); log(db, u, "delete_claim", str(cid)); return {"ok": True}

@app.post("/me/claims/{cid}/appeal", tags=["individual"])
def appeal_claim(cid: int, u=IND, db=Depends(get_db)):
    c = db.get(Claim, cid)
    if not c or c.user_id != u.id: raise HTTPException(404, "Claim not found")
    vr = db.scalar(select(VerificationRequest).where(VerificationRequest.claim_id == cid, VerificationRequest.status == "declined", VerificationRequest.appealed == False))
    if not vr: raise HTTPException(400, "This claim has no declined review to appeal")
    vr.status, vr.appealed, vr.expires_at, c.status = "pending", True, now() + dt.timedelta(days=30), "unverified"
    db.commit(); log(db, u, "appeal_claim", str(cid)); return {"ok": True}

@app.post("/me/claims/{cid}/attest", tags=["individual"])
def request_attestation(cid: int, email: str, u=IND, db=Depends(get_db)):
    c = db.get(Claim, cid)
    if not c or c.user_id != u.id or c.kind != "experience" or c.org_id: raise HTTPException(400, "Only an independent experience claim can be vouched for by a person")
    em = email.lower().strip()
    if "@" not in em or em == u.email: raise HTTPException(400, "Enter someone else's email address")
    a = Attestation(claim_id=c.id, email=em, token=secrets.token_urlsafe(16), expires_at=now() + dt.timedelta(days=7))
    db.add(a); db.commit()
    link = f"{PUBLIC_BASE_URL}/attest/{a.token}"
    sent = send_email(em, f"{u.name} asked you to vouch for their experience on SkillPass", f"{u.name} listed \"{c.title}\" at {c.issuer} ({c.duration}) and named you as a reference.\n\nConfirm or decline: {link}\nThis link expires in 7 days.")
    log(db, u, "request_attestation", c.kind)
    return {"token": a.token, "link": f"/attest/{a.token}", "sent": sent}

class SkillIn(BaseModel): name: str
class ProjIn(BaseModel): title: str; description: str = ""; technologies: str; skill: str = ""; github_url: str = ""; demo_url: str = ""

@app.post("/me/skills", tags=["individual"])
def add_skill(b: SkillIn, u=IND, db=Depends(get_db)):
    name = b.name.strip()
    if not name: raise HTTPException(400, "Skill name is required")
    ex = db.scalar(select(Skill).where(Skill.user_id == u.id, func.lower(Skill.name) == name.lower()))
    if ex: return {"id": ex.id}
    s = Skill(user_id=u.id, name=name); db.add(s); db.commit(); return {"id": s.id}

@app.delete("/me/skills/{sid}", tags=["individual"])
def delete_skill(sid: int, u=IND, db=Depends(get_db)):
    s = db.get(Skill, sid)
    if not s or s.user_id != u.id: raise HTTPException(404)
    db.delete(s); db.commit(); return {"ok": True}

@app.post("/me/projects", tags=["individual"])
def add_project(b: ProjIn, u=IND, db=Depends(get_db)):
    p = Project(user_id=u.id, **b.model_dump()); db.add(p); db.commit(); return {"id": p.id}

@app.delete("/me/projects/{pid}", tags=["individual"])
def delete_project(pid: int, u=IND, db=Depends(get_db)):
    p = db.get(Project, pid)
    if not p or p.user_id != u.id: raise HTTPException(404)
    db.delete(p); db.commit(); return {"ok": True}

# ---------- evidence files ----------
UPLOAD_DIR = pathlib.Path(os.getenv("UPLOAD_DIR", "uploads")); UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
ALLOWED = {".pdf": ("application/pdf", b"%PDF"), ".png": ("image/png", b"\x89PNG"), ".jpg": ("image/jpeg", b"\xff\xd8"), ".jpeg": ("image/jpeg", b"\xff\xd8")}
MAX_BYTES = 5 * 1024 * 1024
FILE_COLS = ("id", "label", "filename", "content_type", "size")
def files_of(db, uid): return [out(f, *FILE_COLS) for f in db.scalars(select(EvidenceFile).where(EvidenceFile.user_id == uid).order_by(EvidenceFile.id.desc()))]

@app.post("/me/files", status_code=201, tags=["individual"])
async def upload_file(label: str = Form(...), file: UploadFile = File(...), u=IND, db=Depends(get_db)):
    ext = pathlib.Path(file.filename or "").suffix.lower()
    if ext not in ALLOWED: raise HTTPException(400, "Only PDF, PNG or JPG files are allowed")
    data = await file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES: raise HTTPException(413, "File is larger than 5 MB")
    ctype, magic = ALLOWED[ext]
    if not data.startswith(magic): raise HTTPException(400, "File content does not match its type")
    stored = secrets.token_hex(16) + ext; (UPLOAD_DIR / stored).write_bytes(data)
    f = EvidenceFile(user_id=u.id, label=label[:120], filename=(file.filename or "file")[:200], stored_name=stored, content_type=ctype, size=len(data))
    db.add(f); db.commit(); log(db, u, "upload_file", f.filename); return out(f, *FILE_COLS)

@app.get("/me/files", tags=["individual"])
def my_files(u=IND, db=Depends(get_db)): return files_of(db, u.id)

@app.delete("/me/files/{fid}", tags=["individual"])
def delete_file(fid: int, u=IND, db=Depends(get_db)):
    f = db.get(EvidenceFile, fid)
    if not f or f.user_id != u.id: raise HTTPException(404)
    (UPLOAD_DIR / f.stored_name).unlink(missing_ok=True); db.delete(f); db.commit(); return {"ok": True}

@app.get("/files/{fid}", tags=["individual"])
def download(fid: int, u=Depends(require("individual", "employer", "organization", "admin")), db=Depends(get_db)):
    f = db.get(EvidenceFile, fid)
    if not f: raise HTTPException(404, "File not found")
    if u.role == "individual" and f.user_id != u.id: raise HTTPException(403, "Not your file")
    return FileResponse(UPLOAD_DIR / f.stored_name, media_type=f.content_type, filename=f.filename)

# ---------- public ----------
@app.get("/verify/{c}", tags=["public"])
def verify(c: str, db=Depends(get_db)):
    claim = db.scalar(select(Claim).where(Claim.credential_code == c.strip().upper()))
    if not claim: raise HTTPException(404, "No credential matches this code")
    return {"kind": "Degree" if claim.kind == "degree" else "Certificate", "status": live_status(db, claim), "holder": db.get(User, claim.user_id).name,
            "title": claim.title, "level": claim.level, "year": claim.year, "issuer": org_name(db, claim.org_id) or claim.issuer}

@app.get("/public/profile/{ref}", tags=["public"])
def public_profile(ref: str, db=Depends(get_db)):
    # A direct link (slug or id) always works, even if the person opted out of employer/organization
    # search — "searchable" controls discoverability, not whether a link they chose to share works.
    u = resolve_individual(db, ref)
    return profile(db, u.id)

def get_attestation(db, token):
    a = db.scalar(select(Attestation).where(Attestation.token == token))
    if not a: raise HTTPException(404, "This link is not valid")
    return a, db.get(Claim, a.claim_id)

@app.get("/attest/{token}", tags=["public"])
def attest_view(token: str, db=Depends(get_db)):
    a, c = get_attestation(db, token)
    st = "expired" if a.status == "pending" and a.expires_at < now() else a.status
    return {"status": st, "claimant": db.get(User, c.user_id).name, "summary": f"{c.title} at {c.issuer} ({c.duration})"}

class Vouch(BaseModel): name: str = ""

@app.post("/attest/{token}/{decision}", tags=["public"])
def attest_decide(token: str, decision: str, b: Vouch = Vouch(), db=Depends(get_db)):
    a, c = get_attestation(db, token)
    if decision not in ("confirm", "decline"): raise HTTPException(404)
    if a.status != "pending": raise HTTPException(409, "This request has already been answered")
    if a.expires_at < now(): raise HTTPException(410, "This link has expired")
    if decision == "confirm":
        if not b.name.strip(): raise HTTPException(400, "Please enter your full name")
        a.status, c.status, c.attested_by = "confirmed", "verified", f"{b.name.strip()[:80]} ({a.email})"
    else: a.status, c.status = "declined", "rejected"
    db.commit(); log(db, None, "attestation_" + decision, str(c.id)); return {"status": a.status}

# Brand palette (mirrors the web UI's green/white Nigerian-inspired theme)
BRAND = (0, 135, 81); BRAND_DARK = (0, 98, 65); INK = (31, 41, 55); MUTED = (107, 122, 114)
LVL_COLOR = {"High": (0, 135, 81), "Medium": (180, 130, 0), "Low": (120, 130, 125)}
PAGE_W = 210.0  # A4 portrait, mm

def _header_band(pdf, u, qr_path):
    pdf.set_fill_color(*BRAND); pdf.rect(0, 0, PAGE_W, 38, "F")
    pdf.set_fill_color(255, 255, 255); pdf.ellipse(12, 8, 20, 20, "F")
    pdf.set_text_color(*BRAND); pdf.set_font("Helvetica", "B", 13)
    pdf.set_xy(12, 14.5); pdf.cell(20, 8, "SP", align="C")
    pdf.set_text_color(255, 255, 255); pdf.set_font("Helvetica", "B", 20)
    pdf.set_xy(38, 9); pdf.cell(0, 10, "SkillPass Nigeria")
    pdf.set_font("Helvetica", "", 10)
    pdf.set_xy(38, 20); pdf.cell(0, 6, "Trusted Credentials. Verified Skills. Better Opportunities.")
    if qr_path:
        pdf.set_fill_color(255, 255, 255); pdf.rect(168, 6, 26, 26, "F")
        try: pdf.image(str(qr_path), x=169.5, y=7.5, w=23)
        except Exception: pass

def _title_block(pdf, u):
    pdf.set_xy(0, 46); pdf.set_text_color(*BRAND_DARK); pdf.set_font("Helvetica", "B", 17)
    pdf.cell(PAGE_W, 9, "CERTIFICATE OF VERIFIED RECORD", align="C"); pdf.ln(9)
    pdf.set_text_color(*MUTED); pdf.set_font("Helvetica", "I", 11)
    pdf.cell(PAGE_W, 7, "This certifies that the record below has been checked against issuing organizations on SkillPass for", align="C"); pdf.ln(9)
    pdf.set_text_color(*INK); pdf.set_font("Helvetica", "B", 24)
    pdf.cell(PAGE_W, 11, u.name, align="C"); pdf.ln(12)
    cx = PAGE_W / 2; pdf.set_draw_color(*BRAND); pdf.set_line_width(0.6); pdf.line(cx - 35, pdf.get_y(), cx + 35, pdf.get_y())
    pdf.ln(6)

def _stat_boxes(pdf, stats):
    n = len(stats); gap = 6; margin = 15; box_w = (PAGE_W - 2 * margin - gap * (n - 1)) / n
    y = pdf.get_y()
    for i, (value, label) in enumerate(stats):
        x = margin + i * (box_w + gap)
        pdf.set_fill_color(232, 245, 233); pdf.set_draw_color(*BRAND); pdf.set_line_width(0.2)
        pdf.rect(x, y, box_w, 20, "FD")
        pdf.set_xy(x, y + 3); pdf.set_text_color(*BRAND); pdf.set_font("Helvetica", "B", 15)
        pdf.cell(box_w, 8, str(value), align="C")
        pdf.set_xy(x, y + 12); pdf.set_text_color(*MUTED); pdf.set_font("Helvetica", "", 8)
        pdf.cell(box_w, 6, label, align="C")
    pdf.set_xy(margin, y + 26)

def _section(pdf, title):
    pdf.ln(3); pdf.set_x(pdf.l_margin)
    pdf.set_fill_color(*BRAND); pdf.rect(pdf.l_margin, pdf.get_y(), 2.2, 6.5, "F")
    pdf.set_xy(pdf.l_margin + 5, pdf.get_y()); pdf.set_text_color(*BRAND_DARK); pdf.set_font("Helvetica", "B", 12.5)
    pdf.cell(0, 6.5, title); pdf.ln(9)
    pdf.set_text_color(*INK); pdf.set_font("Helvetica", "", 10.5)

def _bullet_line(pdf, title, subtitle):
    x0, y0 = pdf.l_margin + 3, pdf.get_y()
    pdf.set_fill_color(*BRAND); pdf.rect(x0, y0 + 1.6, 2, 2, "F")
    pdf.set_xy(x0 + 5, y0); pdf.set_text_color(*INK); pdf.set_font("Helvetica", "B", 10.5)
    avail = PAGE_W - pdf.r_margin - (x0 + 5)
    pdf.multi_cell(avail, 5.6, title)
    if subtitle:
        pdf.set_x(x0 + 5); pdf.set_text_color(*MUTED); pdf.set_font("Helvetica", "", 9)
        pdf.multi_cell(avail, 5, subtitle)
    pdf.ln(1)

def _empty_line(pdf, text):
    pdf.set_x(pdf.l_margin + 3); pdf.set_text_color(*MUTED); pdf.set_font("Helvetica", "I", 10)
    pdf.cell(0, 6, text); pdf.ln(7)

def _skill_row(pdf, s):
    x0, y0 = pdf.l_margin + 3, pdf.get_y()
    pdf.set_text_color(*INK); pdf.set_font("Helvetica", "B", 10.5)
    pdf.set_xy(x0, y0); pdf.cell(80, 6, s["skill"])
    col = LVL_COLOR.get(s["level"], (120, 120, 120))
    badge_w = 26
    pdf.set_fill_color(*col); pdf.rect(PAGE_W - pdf.r_margin - badge_w, y0, badge_w, 6, "F")
    pdf.set_text_color(255, 255, 255); pdf.set_font("Helvetica", "B", 9)
    pdf.set_xy(PAGE_W - pdf.r_margin - badge_w, y0); pdf.cell(badge_w, 6, s["level"], align="C")
    pdf.set_xy(x0, y0 + 6.5); pdf.set_text_color(*MUTED); pdf.set_font("Helvetica", "", 8.5)
    pdf.cell(0, 5, f"{s['certificates']} certificate(s)  |  {s['experience']} experience item(s)  |  {s['projects']} supporting project(s)")
    pdf.ln(9)

def _footer(pdf, u):
    y = 282
    pdf.set_draw_color(*BRAND); pdf.set_line_width(0.3); pdf.line(pdf.l_margin, y, PAGE_W - pdf.r_margin, y)
    pdf.set_xy(pdf.l_margin, y + 2); pdf.set_text_color(*MUTED); pdf.set_font("Helvetica", "", 8)
    pdf.cell(0, 5, f"Generated {now().strftime('%d %b %Y')} - reflects only items SkillPass has verified at time of generation.")
    pdf.set_xy(pdf.l_margin, y + 6)
    pdf.cell(0, 5, f"Verify online: {PUBLIC_BASE_URL}/p/{u.public_slug}")

def build_pdf(db, u):
    from fpdf import FPDF
    p = profile(db, u.id)
    try:
        import qrcode
        qr_img = qrcode.make(f"{PUBLIC_BASE_URL}/p/{u.public_slug}")
        qr_path = UPLOAD_DIR / f"_qr_{u.id}.png"; qr_img.save(qr_path)
    except Exception:
        qr_path = None  # qrcode/Pillow not installed or failed: PDF still generates, just without the QR image

    deg = [d for d in p["degrees"] if d["status"] == "verified"]
    cert = [c for c in p["certifications"] if c["status"] == "verified"]
    exp = [e for e in p["experience"] if e["status"] == "verified"]
    high = [s for s in p["skills"] if s["level"] == "High"]

    pdf = FPDF(); pdf.set_auto_page_break(True, margin=28); pdf.add_page()
    _header_band(pdf, u, qr_path)
    _title_block(pdf, u)
    _stat_boxes(pdf, [(len(deg), "Verified degrees"), (len(cert), "Verified certificates"), (len(exp), "Verified experience"), (len(high), "High-evidence skills")])

    _section(pdf, "VERIFIED EDUCATION")
    if deg:
        for d in deg: _bullet_line(pdf, f"{d['level']} {d['title']}", f"{d['organization']} - {d['year']}  |  Credential ID {d['credential_code']}")
    else: _empty_line(pdf, "No verified degrees yet.")

    _section(pdf, "VERIFIED CERTIFICATES")
    if cert:
        for c in cert: _bullet_line(pdf, c["title"] or c["issuer"], f"{c['organization']}{' - ' + str(c['year']) if c['year'] else ''}  |  Credential ID {c['credential_code']}")
    else: _empty_line(pdf, "No verified certificates yet.")

    _section(pdf, "VERIFIED EXPERIENCE")
    if exp:
        for e in exp: _bullet_line(pdf, f"{e['title']}, {e['organization'] or e['issuer']}", f"{e['duration']}  |  Confirmed by {e['vouched_by']}")
    else: _empty_line(pdf, "No verified experience yet.")

    _section(pdf, "SKILLS AND EVIDENCE")
    if p["skills"]:
        for s in sorted(p["skills"], key=lambda s: -s["score"]): _skill_row(pdf, s)
    else: _empty_line(pdf, "No skills recorded yet.")

    _footer(pdf, u)
    data = pdf.output()
    if qr_path: qr_path.unlink(missing_ok=True)
    return data.encode("latin1") if isinstance(data, str) else bytes(data)

@app.get("/public/certificate/{ref}.pdf", tags=["public"])
def certificate_pdf(ref: str, db=Depends(get_db)):
    u = resolve_individual(db, ref)
    try:
        data = build_pdf(db, u)
    except ImportError:
        raise HTTPException(501, "PDF generation is unavailable: install fpdf2 (pip install fpdf2)")
    except Exception as e:
        import traceback; traceback.print_exc()
        raise HTTPException(500, f"Certificate generation failed: {e}")
    return Response(content=data, media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="skillpass-{u.public_slug}.pdf"'})

# ---------- organization portal ----------
ORGU = Depends(require("organization"))

def my_org(db, u, must_approve=True):
    o = db.get(Organization, u.org_id)
    if must_approve and o.status != "approved": raise HTTPException(403, "Awaiting approval by the SkillPass administrator")
    return o

@app.get("/org/me", tags=["organization"])
def org_overview(u=ORGU, db=Depends(get_db)):
    o = db.get(Organization, u.org_id)
    offerings = [out(x, "id", "label", "approved") for x in db.scalars(select(Offering).where(Offering.org_id == o.id))]
    recs = list(db.scalars(select(OrgRecord).where(OrgRecord.org_id == o.id))); by = {}
    for r in recs: by[r.year or 0] = by.get(r.year or 0, 0) + 1
    return {"organization": org_out(db, o), "offerings": offerings, "records": len(recs),
            "issued": count(db, Claim, Claim.org_id == o.id, Claim.status == "verified"),
            "pending": count(db, VerificationRequest, VerificationRequest.org_id == o.id, VerificationRequest.status == "pending"),
            "by_year": sorted([{"year": k, "count": v} for k, v in by.items() if k], key=lambda x: x["year"])}

class OfferingIn(BaseModel): label: str

@app.post("/org/offerings", status_code=201, tags=["organization"])
def request_offering(b: OfferingIn, u=ORGU, db=Depends(get_db)):
    o = db.get(Organization, u.org_id)
    if o.org_type not in ("institution", "academy"): raise HTTPException(400, "Only institutions and academies have offerings")
    label = b.label.strip()
    if o.org_type == "institution" and label not in QUALS: raise HTTPException(400, "Choose a qualification level from the list")
    if not label: raise HTTPException(400, "Enter a label")
    if db.scalar(select(Offering).where(Offering.org_id == o.id, Offering.label == label)): raise HTTPException(409, "Already requested")
    x = Offering(org_id=o.id, label=label); db.add(x); db.commit(); log(db, u, "request_offering", label); return out(x, "id", "label", "approved")

class RecIn(BaseModel): ext_id: str; holder_name: str; level: str = ""; title: str; year: Optional[int] = None; duration: str = ""

def check_offering(db, o, kind, rows):
    if kind == "degree":
        if o.org_type != "institution": raise HTTPException(400, "Only educational institutions can issue degree records")
        approved = {x.label for x in db.scalars(select(Offering).where(Offering.org_id == o.id, Offering.approved == True))}
        bad = sorted({r["level"] for r in rows if r["level"] not in approved})
        if bad: raise HTTPException(400, f"Not approved to award: {', '.join(bad)}")

@app.get("/org/records", tags=["organization"])
def org_records(kind: str = "", u=ORGU, db=Depends(get_db)):
    o = db.get(Organization, u.org_id); q = select(OrgRecord).where(OrgRecord.org_id == o.id)
    if kind: q = q.where(OrgRecord.kind == kind)
    return [out(r, "id", "kind", "ext_id", "holder_name", "level", "title", "year", "duration", "status") for r in db.scalars(q.order_by(OrgRecord.id).limit(300))]

@app.post("/org/records", tags=["organization"])
def org_upload(kind: str, rows: list[RecIn], u=ORGU, db=Depends(get_db)):
    o = my_org(db, u)
    if kind not in ("degree", "certificate", "experience"): raise HTTPException(400, "Invalid record kind")
    check_offering(db, o, kind, [r.model_dump() for r in rows])
    db.add_all([OrgRecord(org_id=o.id, kind=kind, **r.model_dump()) for r in rows]); db.commit()
    log(db, u, "upload_records", f"{kind}: {len(rows)} rows"); return {"added": len(rows)}

COLS = {"degree": ["ext_id", "holder_name", "level", "title", "year"], "certificate": ["ext_id", "holder_name", "title", "year"], "experience": ["ext_id", "holder_name", "title", "duration"]}

@app.post("/org/records/upload", tags=["organization"])
async def org_upload_file(kind: str, file: UploadFile = File(...), u=ORGU, db=Depends(get_db)):
    """Accepts a real CSV or Excel (.xlsx) file, header row required, columns matching COLS[kind]."""
    o = my_org(db, u)
    if kind not in COLS: raise HTTPException(400, "Invalid record kind")
    ext = pathlib.Path(file.filename or "").suffix.lower(); raw = await file.read()
    if len(raw) > 2 * 1024 * 1024: raise HTTPException(413, "File is larger than 2 MB")
    rows = []
    if ext == ".csv":
        reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig", errors="replace")))
        rows = [{k: (row.get(k) or "").strip() for k in COLS[kind]} for row in reader]
    elif ext in (".xlsx", ".xlsm"):
        try: from openpyxl import load_workbook
        except ImportError: raise HTTPException(501, "Excel upload is unavailable: install openpyxl (pip install openpyxl)")
        wb = load_workbook(io.BytesIO(raw), read_only=True); ws = wb.active
        hdr = [str(c.value or "").strip().lower() for c in next(ws.iter_rows(min_row=1, max_row=1))]
        for r in ws.iter_rows(min_row=2):
            d = {hdr[i]: (r[i].value if i < len(r) else None) for i in range(len(hdr))}
            rows.append({k: str(d.get(k) or "").strip() for k in COLS[kind]})
    else: raise HTTPException(400, "Upload a .csv or .xlsx file")
    rows = [r for r in rows if r.get("ext_id") and r.get("holder_name")]
    if not rows: raise HTTPException(400, "No usable rows found — check the column headers: " + ", ".join(COLS[kind]))
    for r in rows:
        if "year" in r and r["year"]:
            try: r["year"] = int(float(r["year"]))
            except ValueError: r["year"] = None
        elif "year" in r: r["year"] = None
    check_offering(db, o, kind, rows)
    db.add_all([OrgRecord(org_id=o.id, kind=kind, **r) for r in rows]); db.commit()
    log(db, u, "upload_records_file", f"{kind}: {len(rows)} rows from {file.filename}"); return {"added": len(rows)}

@app.post("/org/records/{rid}/revoke", tags=["organization"])
def org_revoke(rid: int, u=ORGU, db=Depends(get_db)):
    r = db.get(OrgRecord, rid)
    if not r or r.org_id != u.org_id: raise HTTPException(404)
    r.status = "revoked" if r.status == "active" else "active"; db.commit(); log(db, u, "toggle_record", str(rid)); return {"status": r.status}

@app.get("/org/requests", tags=["organization"])
def org_requests(u=ORGU, db=Depends(get_db)):
    rows = []
    for q in db.scalars(select(VerificationRequest).where(VerificationRequest.org_id == u.org_id, VerificationRequest.status == "pending")):
        if q.expires_at < now():
            q.status = "expired"; continue
        c = db.get(Claim, q.claim_id)
        rows.append({"id": q.id, "kind": c.kind, "student": db.get(User, c.user_id).name, "ext_id": c.ext_id, "title": c.title, "level": c.level, "year": c.year, "duration": c.duration, "appealed": q.appealed})
    db.commit()
    return rows

class OrgDecision(BaseModel): duration: str = ""; note: str = ""

@app.post("/org/requests/{qid}/{decision}", tags=["organization"])
def org_decide(qid: int, decision: str, b: OrgDecision = OrgDecision(), u=ORGU, db=Depends(get_db)):
    q = db.get(VerificationRequest, qid)
    if not q or q.org_id != u.org_id or q.status != "pending" or decision not in ("approve", "decline"): raise HTTPException(404)
    c = db.get(Claim, q.claim_id)
    if db.get(User, c.user_id).email == u.email: raise HTTPException(400, "You cannot approve your own claim")
    if decision == "approve":
        q.status, c.status = "approved", "verified"
        if c.kind in ("degree", "certificate"): c.credential_code = code()
        if c.kind == "experience" and b.duration.strip(): c.duration = b.duration.strip()
    else: q.status, c.status = "declined", "rejected"
    c.note = b.note[:250]; db.commit(); log(db, u, "claim_" + decision, str(qid)); return {"ok": True}

# ---------- organization staff ----------
class StaffIn(BaseModel): name: str; email: str; password: str

@app.get("/org/staff", tags=["organization"])
def org_staff(u=ORGU, db=Depends(get_db)):
    return [out(x, "id", "name", "email") for x in db.scalars(select(User).where(User.org_id == u.org_id))]

@app.post("/org/staff", status_code=201, tags=["organization"])
def add_staff(b: StaffIn, u=ORGU, db=Depends(get_db)):
    my_org(db, u)
    email = b.email.lower().strip()
    if len(b.password) < 8: raise HTTPException(400, "Password must be at least 8 characters")
    if db.scalar(select(User).where(User.email == email)): raise HTTPException(409, "Email already registered")
    s = User(name=b.name, email=email, password_hash=hash_pw(b.password), role="organization", org_id=u.org_id, public_slug=unique_slug(db))
    db.add(s); db.commit(); log(db, u, "add_staff", email); return out(s, "id", "name", "email")

@app.delete("/org/staff/{sid}", tags=["organization"])
def remove_staff(sid: int, u=ORGU, db=Depends(get_db)):
    s = db.get(User, sid)
    if not s or s.org_id != u.org_id: raise HTTPException(404)
    if s.id == u.id: raise HTTPException(400, "You cannot remove your own access")
    db.delete(s); db.commit(); return {"ok": True}

@app.get("/org/candidates", tags=["organization"])
def candidates(q: str = "", u=ORGU, db=Depends(get_db)):
    my_org(db, u); res = []
    for x in db.scalars(select(User).where(User.role == "individual", User.searchable == True)):
        p = profile(db, x.id)
        if q and not any(q.lower() in s["skill"].lower() for s in p["skills"]): continue
        res.append({"id": x.id, "name": x.name, "state": x.state, "skills": sorted(p["skills"], key=lambda s: -s["score"])[:4],
                    "verified_degrees": sum(1 for d in p["degrees"] if d["status"] == "verified")})
    return sorted(res, key=lambda c: -sum(s["score"] for s in c["skills"]))[:30]

@app.get("/org/candidates/{uid}", tags=["organization"])
def candidate(uid: int, u=ORGU, db=Depends(get_db)):
    my_org(db, u); return {**public_profile(str(uid), db), "files": files_of(db, uid)}

# ---------- employer (self-serve, no approval) ----------
EMP = Depends(require("employer"))

def rank_by_skills(db, individuals, wanted):
    res = []
    for x in individuals:
        p = profile(db, x.id); by_skill = {s["skill"].lower(): s for s in p["skills"]}
        hits, total_score = [], 0
        for w in wanted:
            s = by_skill.get(w["name"].strip().lower())
            lvl_order = {"Low": 1, "Medium": 2, "High": 3}
            if s and lvl_order.get(s["level"], 0) >= lvl_order.get(w.get("min_level", "Low"), 1):
                hits.append(w["name"]); total_score += s["score"]
        if wanted and not hits: continue
        res.append({"id": x.id, "name": x.name, "state": x.state, "matched": hits, "match_count": len(hits), "required": len(wanted),
                    "skills": sorted(p["skills"], key=lambda s: -s["score"])[:4], "verified_degrees": sum(1 for d in p["degrees"] if d["status"] == "verified"), "score": total_score})
    return sorted(res, key=lambda c: (-c.get("match_count", 0), -c["score"]))[:30]

@app.get("/employer/candidates", tags=["employer"])
def emp_candidates(q: str = "", u=EMP, db=Depends(get_db)):
    pool = list(db.scalars(select(User).where(User.role == "individual", User.searchable == True)))
    res = rank_by_skills(db, pool, [{"name": q, "min_level": "Low"}] if q else [])
    log(db, u, "employer_search", q)
    return res if q else sorted(res or [{"id": x.id, "name": x.name, "state": x.state, "skills": [], "verified_degrees": 0} for x in pool], key=lambda c: -len(c.get("skills", [])))[:30]

class SkillReq(BaseModel): name: str; min_level: str = "Low"
class MatchIn(BaseModel): skills: list[SkillReq]

@app.post("/employer/match", tags=["employer"])
def emp_match(b: MatchIn, u=EMP, db=Depends(get_db)):
    pool = list(db.scalars(select(User).where(User.role == "individual", User.searchable == True)))
    res = rank_by_skills(db, pool, [s.model_dump() for s in b.skills])
    log(db, u, "employer_match", ", ".join(s.name for s in b.skills)); return res

@app.get("/employer/candidates/{uid}", tags=["employer"])
def emp_candidate(uid: int, u=EMP, db=Depends(get_db)):
    log(db, u, "employer_view", str(uid)); return public_profile(str(uid), db)

# ---------- admin (includes former government analytics) ----------
ADM = Depends(require("admin"))
def flag(i):
    d = i.official_email.split("@")[-1].lower()
    return "free-mail address" if d in FREE_MAIL else ("email domain differs from website" if i.website and d not in i.website.lower() else "")

@app.get("/admin/stats", tags=["admin"])
def stats(u=ADM, db=Depends(get_db)):
    return {"users": count(db, User), "organizations": count(db, Organization), "pending": count(db, Organization, Organization.status == "pending"),
            "credentials": count(db, Claim, Claim.status == "verified", Claim.kind.in_(("degree", "certificate")))}

@app.get("/admin/organizations", tags=["admin"])
def admin_orgs(u=ADM, db=Depends(get_db)):
    res = []
    for i in db.scalars(select(Organization).order_by(Organization.id.desc())):
        offerings = [out(x, "id", "label", "approved") for x in db.scalars(select(Offering).where(Offering.org_id == i.id))]
        res.append({**out(i, "id", "name", "org_type", "website", "official_email", "accreditation", "status"), "flag": flag(i), "offerings": offerings})
    return res

@app.post("/admin/organizations/{oid}/{decision}", tags=["admin"])
def admin_decide(oid: int, decision: str, u=ADM, db=Depends(get_db)):
    o = db.get(Organization, oid); st = {"approve": "approved", "reject": "rejected", "suspend": "suspended"}.get(decision)
    if not o or not st: raise HTTPException(404)
    o.status = st; db.commit(); log(db, u, "org_" + decision, o.name); return {"status": o.status}

class OrgEdit(BaseModel): name: Optional[str] = None; website: Optional[str] = None; accreditation: Optional[str] = None; official_email: Optional[str] = None

@app.patch("/admin/organizations/{oid}", tags=["admin"])
def admin_edit_org(oid: int, b: OrgEdit, u=ADM, db=Depends(get_db)):
    o = db.get(Organization, oid)
    if not o: raise HTTPException(404)
    for k, v in b.model_dump(exclude_none=True).items(): setattr(o, k, v)
    db.commit(); log(db, u, "edit_org", o.name); return org_out(db, o)

@app.post("/admin/offerings/{oid}/{decision}", tags=["admin"])
def admin_offering(oid: int, decision: str, u=ADM, db=Depends(get_db)):
    x = db.get(Offering, oid)
    if not x or decision not in ("approve", "revoke"): raise HTTPException(404)
    x.approved = decision == "approve"; db.commit(); log(db, u, "offering_" + decision, x.label); return {"approved": x.approved}

@app.get("/admin/users", tags=["admin"])
def admin_users(u=ADM, db=Depends(get_db)):
    return [out(x, "id", "name", "email", "role", "state") for x in db.scalars(select(User).order_by(User.id.desc()).limit(100))]

@app.get("/admin/audit", tags=["admin"])
def admin_audit(u=ADM, db=Depends(get_db)):
    return [{**out(a, "id", "action", "detail"), "at": a.created_at.isoformat(), "actor": a.actor_id} for a in db.scalars(select(AuditLog).order_by(AuditLog.id.desc()).limit(50))]

DEMAND = [{"industry": n, "index": v} for n, v in [("Fintech", 92), ("Telecoms", 81), ("Health tech", 74), ("Agritech", 63), ("Logistics", 58)]]  # illustrative

@app.get("/admin/analytics", tags=["admin"])
def analytics(u=ADM, db=Depends(get_db)):
    rows = lambda s: [list(r) for r in db.execute(s)]
    sk = rows(select(Skill.name, func.count()).group_by(Skill.name).order_by(func.count().desc()))
    rg = rows(select(User.state, func.count()).where(User.role == "individual").group_by(User.state).order_by(func.count().desc()))
    tr = rows(select(Claim.year, func.count()).where(Claim.kind == "degree", Claim.status == "verified").group_by(Claim.year).order_by(Claim.year))
    return {"skills": [{"name": a, "count": b} for a, b in sk], "regions": [{"name": a or "Unspecified", "count": b} for a, b in rg],
            "education_trend": [{"year": a, "count": b} for a, b in tr if a], "demand": DEMAND,
            "totals": {"people": count(db, User, User.role == "individual"), "verified_credentials": count(db, Claim, Claim.status == "verified", Claim.kind.in_(("degree", "certificate"))),
                       "organizations": count(db, Organization, Organization.status == "approved")}}