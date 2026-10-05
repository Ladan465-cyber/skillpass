import datetime as dt
from typing import Optional
from sqlalchemy import String, Integer, ForeignKey, Text, DateTime, Boolean
from sqlalchemy.orm import Mapped, mapped_column
from .core import Base

def now(): return dt.datetime.utcnow()
S = lambda n=255: mapped_column(String(n))
D = lambda n=255: mapped_column(String(n), default="")
FK = lambda t: mapped_column(ForeignKey(t + ".id"))
OFK = lambda t: mapped_column(ForeignKey(t + ".id"), nullable=True)

# Fixed qualification levels an educational institution can request to offer.
QUALS = ["ND", "NCE", "HND", "Diploma", "PGD", "BSc", "BEng", "BA", "BTech", "LLB", "MBBS",
         "MSc", "MEng", "MTech", "MPhil", "PhD", "Postdoctoral Fellowship", "Professorial Chair"]

class Organization(Base):  # org_type: institution | academy | company
    __tablename__ = "organizations"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = S(160); org_type: Mapped[str] = mapped_column(String(20))
    website: Mapped[str] = D(); official_email: Mapped[str] = S(); accreditation: Mapped[str] = D()
    status: Mapped[str] = mapped_column(String(20), default="pending")  # pending|approved|rejected|suspended
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=now)

class Offering(Base):  # institution: a qualification level it's approved to award. academy: a course/certificate category.
    __tablename__ = "offerings"
    id: Mapped[int] = mapped_column(primary_key=True)
    org_id: Mapped[int] = FK("organizations"); label: Mapped[str] = S(80)
    approved: Mapped[bool] = mapped_column(Boolean, default=False)

class User(Base):  # role: individual | organization | employer | admin
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(160), unique=True, index=True)
    name: Mapped[str] = S(120); password_hash: Mapped[str] = S(200); role: Mapped[str] = mapped_column(String(20), index=True)
    org_id: Mapped[Optional[int]] = OFK("organizations")
    company: Mapped[str] = D(120)   # free-text employer company name
    state: Mapped[str] = D(60)
    searchable: Mapped[bool] = mapped_column(Boolean, default=True)          # individual: appear in employer/org search
    public_slug: Mapped[str] = mapped_column(String(24), unique=True, index=True, default="")  # for shareable public links
    reset_token: Mapped[Optional[str]] = mapped_column(String(64), unique=True, nullable=True)
    reset_expires: Mapped[Optional[dt.datetime]] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=now)

class OrgRecord(Base):  # source of truth an organization uploads. kind: degree | certificate | experience
    __tablename__ = "org_records"
    id: Mapped[int] = mapped_column(primary_key=True)
    org_id: Mapped[int] = FK("organizations"); kind: Mapped[str] = mapped_column(String(20))
    ext_id: Mapped[str] = S(40)          # matric number | certificate serial | staff ID
    holder_name: Mapped[str] = S(120)
    level: Mapped[str] = D(40)           # qualification level, degree only
    title: Mapped[str] = S(160)          # programme | course title | job role
    year: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    duration: Mapped[str] = D(60)        # experience only
    status: Mapped[str] = mapped_column(String(20), default="active")  # active|revoked

class Claim(Base):  # what an individual submits. kind: degree | certificate | experience
    __tablename__ = "claims"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = FK("users"); kind: Mapped[str] = mapped_column(String(20))
    org_id: Mapped[Optional[int]] = OFK("organizations")
    ext_id: Mapped[str] = D(40); level: Mapped[str] = D(40); title: Mapped[str] = S(160)
    year: Mapped[Optional[int]] = mapped_column(Integer, nullable=True); duration: Mapped[str] = D(60)
    skill: Mapped[str] = D(80); issuer: Mapped[str] = D(160); url: Mapped[str] = D(255)
    status: Mapped[str] = mapped_column(String(20), default="unverified")  # unverified|verified|rejected
    record_id: Mapped[Optional[int]] = OFK("org_records")
    credential_code: Mapped[Optional[str]] = mapped_column(String(16), unique=True, nullable=True)
    attested_by: Mapped[str] = D(160); note: Mapped[str] = D(250)

class VerificationRequest(Base):
    __tablename__ = "verification_requests"
    id: Mapped[int] = mapped_column(primary_key=True)
    org_id: Mapped[int] = FK("organizations"); claim_id: Mapped[int] = FK("claims")
    status: Mapped[str] = mapped_column(String(20), default="pending")  # pending|approved|declined|expired
    appealed: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=now)
    expires_at: Mapped[dt.datetime] = mapped_column(DateTime, default=lambda: now() + dt.timedelta(days=30))

class Attestation(Base):  # a named person vouches for an experience claim with no organization on SkillPass
    __tablename__ = "attestations"
    id: Mapped[int] = mapped_column(primary_key=True)
    claim_id: Mapped[int] = FK("claims"); email: Mapped[str] = S(160)
    token: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    status: Mapped[str] = mapped_column(String(20), default="pending")  # pending|confirmed|declined
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=now); expires_at: Mapped[dt.datetime] = mapped_column(DateTime)

class Skill(Base):
    __tablename__ = "skills"
    id: Mapped[int] = mapped_column(primary_key=True); user_id: Mapped[int] = FK("users"); name: Mapped[str] = S(80)

class Project(Base):  # supporting evidence for a skill, not an independent credential
    __tablename__ = "projects"
    id: Mapped[int] = mapped_column(primary_key=True); user_id: Mapped[int] = FK("users")
    title: Mapped[str] = S(160); description: Mapped[str] = mapped_column(Text, default="")
    technologies: Mapped[str] = S(); skill: Mapped[str] = D(80)
    github_url: Mapped[str] = D(); demo_url: Mapped[str] = D()

class EvidenceFile(Base):
    __tablename__ = "evidence_files"
    id: Mapped[int] = mapped_column(primary_key=True); user_id: Mapped[int] = FK("users")
    label: Mapped[str] = S(120); filename: Mapped[str] = S(200); stored_name: Mapped[str] = S(80)
    content_type: Mapped[str] = S(60); size: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=now)

class AuditLog(Base):
    __tablename__ = "audit_logs"
    id: Mapped[int] = mapped_column(primary_key=True)
    actor_id: Mapped[Optional[int]] = OFK("users")
    action: Mapped[str] = S(60); detail: Mapped[str] = D()
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=now)
