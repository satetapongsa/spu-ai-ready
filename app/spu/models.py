"""Tables. Group 1 = public university data, group 2 = knowledge base, group 3 = personal data and logs."""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from typing import Optional

from pgvector.sqlalchemy import Vector
from sqlalchemy import (JSON, Boolean, DateTime, ForeignKey, Integer, Numeric, SmallInteger, String, Text,
                        UniqueConstraint)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base
from .embedding import DIM


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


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


class AeoFile(Base):
    __tablename__ = "aeo_files"
    name: Mapped[str] = mapped_column(String(60), primary_key=True)
    content: Mapped[str] = mapped_column(Text)
    content_type: Mapped[str] = mapped_column(String(60))
    built_at: Mapped[datetime] = mapped_column(TS, default=utcnow)


# --- 3. people, applications, logs ---------------------------------------------
class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True)
    password_hash: Mapped[str] = mapped_column(String(100))
    full_name: Mapped[str] = mapped_column(String(200))
    role: Mapped[str] = mapped_column(String(20), default="applicant")  # applicant | admin
    created_at: Mapped[datetime] = mapped_column(TS, default=utcnow)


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
    """Personal connector token for MCP tools that need sign-in. Only the SHA-256 hash is stored."""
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


class Application(Base):
    __tablename__ = "applications"
    __table_args__ = (UniqueConstraint("user_id", "program_id", "round_id", name="uq_application_once"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    program_id: Mapped[int] = mapped_column(ForeignKey("programs.id"))
    round_id: Mapped[int] = mapped_column(ForeignKey("admission_rounds.id"))
    status: Mapped[str] = mapped_column(String(20), default="draft")  # draft | submitted | cancelled
    form: Mapped[dict] = mapped_column(JSON, default=dict)
    confirm_token_hash: Mapped[Optional[str]] = mapped_column(String(64), unique=True, nullable=True)
    confirm_expires_at: Mapped[Optional[datetime]] = mapped_column(TS, nullable=True)
    created_at: Mapped[datetime] = mapped_column(TS, default=utcnow)
    submitted_at: Mapped[Optional[datetime]] = mapped_column(TS, nullable=True)
    program: Mapped[Program] = relationship()
    round: Mapped[AdmissionRound] = relationship()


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
