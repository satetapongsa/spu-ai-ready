"""Tables. Group 1 = public university data, group 2 = knowledge base, group 3 = personal data and logs."""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Optional

from pgvector.sqlalchemy import Vector
from sqlalchemy import (JSON, Boolean, Date, DateTime, ForeignKey, Integer, LargeBinary, Numeric, SmallInteger, String,
                        Text, UniqueConstraint)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base
from .embedding import DIM


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


ICT = timezone(timedelta(hours=7))  # Thai time


def ict(dt: datetime) -> datetime:
    """The same moment in Thai time. The database gives UTC, where a round that opens on 15 Aug 00:00 is still 14 Aug."""
    return (dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)).astimezone(ICT)


TS = DateTime(timezone=True)


# --- 1. public university data -------------------------------------------------
class Faculty(Base):
    __tablename__ = "faculties"
    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(String(60), unique=True)
    name_th: Mapped[str] = mapped_column(String(200))
    name_en: Mapped[str] = mapped_column(String(200))
    summary: Mapped[str] = mapped_column(Text, default="")
    updated_at: Mapped[datetime] = mapped_column(TS, default=utcnow, onupdate=utcnow)
    programs: Mapped[list["Program"]] = relationship(back_populates="faculty", order_by="Program.name_th")


class Program(Base):
    __tablename__ = "programs"
    id: Mapped[int] = mapped_column(primary_key=True)
    faculty_id: Mapped[int] = mapped_column(ForeignKey("faculties.id"))
    slug: Mapped[str] = mapped_column(String(80), unique=True)
    name_th: Mapped[str] = mapped_column(String(200))
    name_en: Mapped[str] = mapped_column(String(200))
    degree: Mapped[str] = mapped_column(String(120))
    years: Mapped[int] = mapped_column(SmallInteger, default=4)
    tuition_per_term: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    summary: Mapped[str] = mapped_column(Text, default="")
    careers: Mapped[str] = mapped_column(Text, default="")
    is_open: Mapped[bool] = mapped_column(Boolean, default=True)
    updated_at: Mapped[datetime] = mapped_column(TS, default=utcnow, onupdate=utcnow)
    faculty: Mapped[Faculty] = relationship(back_populates="programs")
    skills: Mapped[list["ProgramSkill"]] = relationship(cascade="all, delete-orphan", order_by="ProgramSkill.id")


class ProgramSkill(Base):
    __tablename__ = "program_skills"
    id: Mapped[int] = mapped_column(primary_key=True)
    program_id: Mapped[int] = mapped_column(ForeignKey("programs.id", ondelete="CASCADE"))
    skill: Mapped[str] = mapped_column(String(80))
    weight: Mapped[float] = mapped_column(default=1.0)


class AdmissionRound(Base):
    __tablename__ = "admission_rounds"
    id: Mapped[int] = mapped_column(primary_key=True)
    year: Mapped[int] = mapped_column(SmallInteger)
    name: Mapped[str] = mapped_column(String(120))
    open_at: Mapped[datetime] = mapped_column(TS)
    close_at: Mapped[datetime] = mapped_column(TS)
    requirements: Mapped[str] = mapped_column(Text, default="")
    updated_at: Mapped[datetime] = mapped_column(TS, default=utcnow, onupdate=utcnow)


# --- 2. knowledge base ---------------------------------------------------------
class KbDocument(Base):
    __tablename__ = "kb_documents"
    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(300))
    url: Mapped[str] = mapped_column(String(500), unique=True)  # site path or absolute source URL
    source_type: Mapped[str] = mapped_column(String(20))  # program | page | web
    content: Mapped[str] = mapped_column(Text)
    content_hash: Mapped[str] = mapped_column(String(64))
    is_public: Mapped[bool] = mapped_column(Boolean, default=True)
    fetched_at: Mapped[datetime] = mapped_column(TS, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(TS, default=utcnow, onupdate=utcnow)
    chunks: Mapped[list["KbChunk"]] = relationship(cascade="all, delete-orphan", order_by="KbChunk.chunk_no")


class KbChunk(Base):
    __tablename__ = "kb_chunks"
    id: Mapped[int] = mapped_column(primary_key=True)
    doc_id: Mapped[int] = mapped_column(ForeignKey("kb_documents.id", ondelete="CASCADE"), index=True)
    chunk_no: Mapped[int] = mapped_column(Integer)
    text: Mapped[str] = mapped_column(Text)
    embedding = mapped_column(Vector(DIM))
    embed_model: Mapped[str] = mapped_column(String(80), default="ngram-v1")


class AeoFile(Base):
    __tablename__ = "aeo_files"
    name: Mapped[str] = mapped_column(String(60), primary_key=True)
    content: Mapped[str] = mapped_column(Text)
    content_type: Mapped[str] = mapped_column(String(60))
    built_at: Mapped[datetime] = mapped_column(TS, default=utcnow)


class AiVisit(Base):
    """GEO counters: requests from AI crawlers and visits referred by AI apps, per day, agent and page. No IP."""
    __tablename__ = "ai_visits"
    __table_args__ = (UniqueConstraint("day", "kind", "agent", "path"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    day: Mapped[date] = mapped_column(Date, index=True)
    kind: Mapped[str] = mapped_column(String(20))
    agent: Mapped[str] = mapped_column(String(40))
    path: Mapped[str] = mapped_column(String(200))
    count: Mapped[int] = mapped_column(Integer, default=0)


class AiAnswer(Base):
    """GEO: an answer an AI app gave to one of the standard questions, pasted by an admin and scored when saved."""
    __tablename__ = "ai_answers"
    id: Mapped[int] = mapped_column(primary_key=True)
    asked_on: Mapped[date] = mapped_column(Date, index=True)
    provider: Mapped[str] = mapped_column(String(20))
    model: Mapped[str] = mapped_column(String(40), default="")
    mode: Mapped[str] = mapped_column(String(10))  # no_mcp | mcp
    question_id: Mapped[str] = mapped_column(String(8), index=True)
    answer: Mapped[str] = mapped_column(Text)
    mentions_spu: Mapped[bool] = mapped_column(Boolean, default=False)
    cites_official: Mapped[bool] = mapped_column(Boolean, default=False)
    cites_ours: Mapped[bool] = mapped_column(Boolean, default=False)
    baht_checked: Mapped[int] = mapped_column(Integer, default=0)
    baht_correct: Mapped[int] = mapped_column(Integer, default=0)
    competitors: Mapped[str] = mapped_column(String(300), default="")
    created_at: Mapped[datetime] = mapped_column(TS, default=utcnow)


# --- 3. people, applications, logs ---------------------------------------------
class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True)
    password_hash: Mapped[str] = mapped_column(String(100))
    full_name: Mapped[str] = mapped_column(String(200))
    role: Mapped[str] = mapped_column(String(20), default="applicant")  # applicant | staff | executive | admin
    created_at: Mapped[datetime] = mapped_column(TS, default=utcnow)
    deleted_at: Mapped[Optional[datetime]] = mapped_column(TS, nullable=True)  # personal data erased (PDPA)
    email_verified_at: Mapped[Optional[datetime]] = mapped_column(TS, nullable=True)
    # sessions started before this moment are no longer valid (set when the password changes)
    password_changed_at: Mapped[Optional[datetime]] = mapped_column(TS, nullable=True)


class EmailToken(Base):
    """One-time link sent by email: confirm the address or set a new password. Hash only; used or expired = dead."""
    __tablename__ = "email_tokens"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    purpose: Mapped[str] = mapped_column(String(10))  # verify | reset
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    created_at: Mapped[datetime] = mapped_column(TS, default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(TS)
    used_at: Mapped[Optional[datetime]] = mapped_column(TS, nullable=True)


class Consent(Base):
    """PDPA consent history; append-only, withdrawal is a new row with accepted = false."""
    __tablename__ = "consents"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    purpose: Mapped[str] = mapped_column(String(60))
    version: Mapped[str] = mapped_column(String(20))
    accepted: Mapped[bool] = mapped_column(Boolean)
    at: Mapped[datetime] = mapped_column(TS, default=utcnow)


class AccessToken(Base):
    """Bearer token for the applicant MCP endpoint: a personal token or an OAuth access token. Hash only."""
    __tablename__ = "access_tokens"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    name: Mapped[str] = mapped_column(String(60))
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    prefix: Mapped[str] = mapped_column(String(12))
    created_at: Mapped[datetime] = mapped_column(TS, default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(TS)
    last_used_at: Mapped[Optional[datetime]] = mapped_column(TS, nullable=True)
    revoked_at: Mapped[Optional[datetime]] = mapped_column(TS, nullable=True)
    kind: Mapped[str] = mapped_column(String(10), default="personal")  # personal | oauth
    client_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    scope: Mapped[str] = mapped_column(String(100), default="applications")


class Application(Base):
    __tablename__ = "applications"
    __table_args__ = (UniqueConstraint("user_id", "program_id", "round_id", name="uq_application_once"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    program_id: Mapped[int] = mapped_column(ForeignKey("programs.id"))
    round_id: Mapped[int] = mapped_column(ForeignKey("admission_rounds.id"))
    # draft -> submitted (user confirmed) -> received (admissions system accepted it) -> under_review
    #   -> accepted | rejected | waitlisted ;  cancelled at any point before review
    status: Mapped[str] = mapped_column(String(20), default="draft", index=True)
    form: Mapped[dict] = mapped_column(JSON, default=dict)
    confirm_token_hash: Mapped[Optional[str]] = mapped_column(String(64), unique=True, nullable=True)
    confirm_expires_at: Mapped[Optional[datetime]] = mapped_column(TS, nullable=True)
    created_at: Mapped[datetime] = mapped_column(TS, default=utcnow)
    submitted_at: Mapped[Optional[datetime]] = mapped_column(TS, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(TS, default=utcnow, onupdate=utcnow)
    external_ref: Mapped[Optional[str]] = mapped_column(String(80), nullable=True, index=True)
    status_note: Mapped[str] = mapped_column(String(500), default="")
    program: Mapped[Program] = relationship()
    round: Mapped[AdmissionRound] = relationship()


class ApplicationDocument(Base):
    """Proof files for an application (slots 1-4). Kept in the database so one backup holds everything.
    Only PDF/JPEG/PNG, at most 5 MB, checked by content; the owner and admissions staff can download."""
    __tablename__ = "application_documents"
    __table_args__ = (UniqueConstraint("application_id", "kind", name="uq_application_document_kind"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    application_id: Mapped[int] = mapped_column(ForeignKey("applications.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(20))  # transcript | photo | portfolio | other
    filename: Mapped[str] = mapped_column(String(120))
    content_type: Mapped[str] = mapped_column(String(40))
    size: Mapped[int] = mapped_column(Integer)
    sha256: Mapped[str] = mapped_column(String(64))
    data: Mapped[bytes] = mapped_column(LargeBinary, deferred=True)
    uploaded_at: Mapped[datetime] = mapped_column(TS, default=utcnow)


class Assessment(Base):
    """One run of the major-fit quiz. No name or contact details; user_id only when the person was signed in.
    The public_id is the shareable handle (the result page and the AI tools use it, never the row id)."""
    __tablename__ = "assessments"
    id: Mapped[int] = mapped_column(primary_key=True)
    public_id: Mapped[str] = mapped_column(String(32), unique=True)
    user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    source: Mapped[str] = mapped_column(String(10), default="web")  # web | mcp
    answers: Mapped[dict] = mapped_column(JSON, default=dict)
    scores: Mapped[dict] = mapped_column(JSON, default=dict)
    ranking: Mapped[list] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(TS, default=utcnow, index=True)


class ToolCall(Base):
    __tablename__ = "tool_calls"
    id: Mapped[int] = mapped_column(primary_key=True)
    tool: Mapped[str] = mapped_column(String(60), index=True)
    client: Mapped[str] = mapped_column(String(120), default="")
    subject: Mapped[str] = mapped_column(String(64), default="")  # keyed hash of user id or IP, never raw
    query: Mapped[str] = mapped_column(String(300), default="")  # public search text only, no personal data
    result_count: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(20))
    latency_ms: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(TS, default=utcnow, index=True)


class AuditLog(Base):
    __tablename__ = "audit_logs"
    id: Mapped[int] = mapped_column(primary_key=True)
    actor: Mapped[str] = mapped_column(String(80))  # user:<id> | system | mcp
    action: Mapped[str] = mapped_column(String(60))
    target: Mapped[str] = mapped_column(String(120), default="")
    detail: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(TS, default=utcnow, index=True)


# --- 4. integration and OAuth --------------------------------------------------------
class OutboxEvent(Base):
    """Transactional outbox: written in the same transaction as the change, delivered later by the worker."""
    __tablename__ = "outbox_events"
    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(60))
    aggregate_id: Mapped[int] = mapped_column(Integer, index=True)
    payload: Mapped[dict] = mapped_column(JSON, default=dict)
    status: Mapped[str] = mapped_column(String(12), default="pending", index=True)  # pending | sent | failed
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    next_attempt_at: Mapped[datetime] = mapped_column(TS, default=utcnow, index=True)
    last_error: Mapped[str] = mapped_column(String(500), default="")
    created_at: Mapped[datetime] = mapped_column(TS, default=utcnow)
    sent_at: Mapped[Optional[datetime]] = mapped_column(TS, nullable=True)


class OAuthClient(Base):
    """Public OAuth client created by dynamic client registration (RFC 7591). No client secret."""
    __tablename__ = "oauth_clients"
    id: Mapped[int] = mapped_column(primary_key=True)
    client_id: Mapped[str] = mapped_column(String(64), unique=True)
    client_name: Mapped[str] = mapped_column(String(120))
    redirect_uris: Mapped[list] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(TS, default=utcnow)


class OAuthCode(Base):
    __tablename__ = "oauth_codes"
    id: Mapped[int] = mapped_column(primary_key=True)
    code_hash: Mapped[str] = mapped_column(String(64), unique=True)
    client_id: Mapped[str] = mapped_column(String(64))
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    redirect_uri: Mapped[str] = mapped_column(String(500))
    code_challenge: Mapped[str] = mapped_column(String(128))
    scope: Mapped[str] = mapped_column(String(100))
    resource: Mapped[str] = mapped_column(String(300), default="")
    expires_at: Mapped[datetime] = mapped_column(TS)
    used_at: Mapped[Optional[datetime]] = mapped_column(TS, nullable=True)


class OAuthRefreshToken(Base):
    __tablename__ = "oauth_refresh_tokens"
    id: Mapped[int] = mapped_column(primary_key=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    client_id: Mapped[str] = mapped_column(String(64))
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    scope: Mapped[str] = mapped_column(String(100))
    resource: Mapped[str] = mapped_column(String(300), default="")
    expires_at: Mapped[datetime] = mapped_column(TS)
    created_at: Mapped[datetime] = mapped_column(TS, default=utcnow)
    revoked_at: Mapped[Optional[datetime]] = mapped_column(TS, nullable=True)
