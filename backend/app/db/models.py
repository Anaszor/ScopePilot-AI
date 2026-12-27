"""SQLAlchemy 2.0 async ORM models for ScopePilot AI."""

from datetime import datetime
from typing import Any
from uuid import uuid4

from sqlalchemy import JSON, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def _uuid_str() -> str:
    return str(uuid4())


class Base(DeclarativeBase):
    """Declarative base class for all ScopePilot ORM entities."""


class Session(Base):
    """Client advisory session storing discovery state and chat history."""

    __tablename__ = "sessions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    owner_id: Mapped[str] = mapped_column(String(128), index=True, default="guest:anonymous")
    title: Mapped[str] = mapped_column(String(255), default="New Advisory Session")
    status: Mapped[str] = mapped_column(String(50), default="discovering")
    discovery_context: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    messages: Mapped[list["Message"]] = relationship(
        back_populates="session",
        cascade="all, delete-orphan",
        order_by="Message.created_at",
    )
    proposals: Mapped[list["Proposal"]] = relationship(
        back_populates="session",
        cascade="all, delete-orphan",
        order_by="Proposal.created_at",
    )


class Message(Base):
    """Individual user or assistant turn within an advisory session."""

    __tablename__ = "messages"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    session_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("sessions.id", ondelete="CASCADE"), index=True
    )
    role: Mapped[str] = mapped_column(String(32))
    content: Mapped[str] = mapped_column(Text)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    session: Mapped["Session"] = relationship(back_populates="messages")


class Proposal(Base):
    """Persisted executive advisory report and feasibility study."""

    __tablename__ = "proposals"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    owner_id: Mapped[str] = mapped_column(String(128), index=True, default="guest:anonymous")
    session_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("sessions.id", ondelete="CASCADE"), index=True
    )
    project_title: Mapped[str] = mapped_column(String(255))
    domain: Mapped[str] = mapped_column(String(100), index=True)
    complexity: Mapped[str] = mapped_column(String(32), index=True)
    verdict: Mapped[str] = mapped_column(String(32))
    overall_score: Mapped[float] = mapped_column(Float)
    recommended_capex_usd: Mapped[float] = mapped_column(Float)
    roi_percent: Mapped[float] = mapped_column(Float)
    payback_months: Mapped[float | None] = mapped_column(Float, nullable=True)
    report_json: Mapped[dict[str, Any]] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    session: Mapped["Session"] = relationship(back_populates="proposals")


class RoleRateCard(Base):
    """Regional engineering and consulting hourly rate cards used for deterministic budgeting."""

    __tablename__ = "role_rate_cards"
    __table_args__ = (UniqueConstraint("region", "role", name="uq_region_role"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    region: Mapped[str] = mapped_column(String(64), index=True)
    role: Mapped[str] = mapped_column(String(100), index=True)
    hourly_rate_usd: Mapped[float] = mapped_column(Float)
    seniority: Mapped[str] = mapped_column(String(32), default="Senior")
    currency: Mapped[str] = mapped_column(String(8), default="USD")


class CloudTier(Base):
    """Deterministic cloud infrastructure pricing tiers."""

    __tablename__ = "cloud_tiers"
    __table_args__ = (UniqueConstraint("tier_key", "provider", name="uq_tier_provider"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tier_key: Mapped[str] = mapped_column(String(32), index=True)
    tier_name: Mapped[str] = mapped_column(String(128))
    provider: Mapped[str] = mapped_column(String(64), default="OCI / Multi-Cloud")
    max_monthly_users: Mapped[int] = mapped_column(Integer)
    compute_monthly_usd: Mapped[float] = mapped_column(Float)
    database_monthly_usd: Mapped[float] = mapped_column(Float)
    storage_network_monthly_usd: Mapped[float] = mapped_column(Float)
    observability_security_monthly_usd: Mapped[float] = mapped_column(Float)
    sizing_notes: Mapped[str] = mapped_column(Text)
