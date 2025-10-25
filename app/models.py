from __future__ import annotations
from datetime import datetime
from typing import Optional
from sqlalchemy import (
    Column,
    Integer,
    String,
    DateTime,
    Boolean,
    ForeignKey,
    Enum,
    UniqueConstraint,
    Text,
)
from sqlalchemy.orm import relationship, Mapped, mapped_column
from app.db import Base
import enum


class LawRegime(str, enum.Enum):
    R2011_EXEMPT = "2011_EXEMPT"
    R2025_GLOBAL = "2025_GLOBAL"


class ComplianceRule(Base):
    __tablename__ = "compliance_rules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    regime: Mapped[LawRegime] = mapped_column(Enum(LawRegime), nullable=False)
    enacted: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    lock_ui_boolean: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    effective_from: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)


class Property(Base):
    __tablename__ = "properties"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    location_code: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    landlord_toggle_enforce_1yr_cap: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class Tenant(Base):
    __tablename__ = "tenants"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    address: Mapped[str] = mapped_column(String(255), nullable=False)


class Lease(Base):
    __tablename__ = "leases"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    property_id: Mapped[int] = mapped_column(ForeignKey("properties.id"), nullable=False)
    tenant_id: Mapped[int] = mapped_column(ForeignKey("tenants.id"), nullable=False)
    tenancy_type: Mapped[str] = mapped_column(String(32), nullable=False)  # monthly|yearly
    start_date: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    months_paid_upfront: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    renewed_from_id: Mapped[Optional[int]] = mapped_column(ForeignKey("leases.id"), nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="ACTIVE", nullable=False)  # ACTIVE|TERMINATED


class NoticeType(str, enum.Enum):
    QUIT = "QUIT"
    TL4_INTENTION = "TL4_INTENTION"


class Notice(Base):
    __tablename__ = "notices"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    lease_id: Mapped[int] = mapped_column(ForeignKey("leases.id"), nullable=False)
    notice_type: Mapped[NoticeType] = mapped_column(Enum(NoticeType), nullable=False)
    issue_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    required_fields_valid: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    generated_pdf_path: Mapped[str] = mapped_column(String(512), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    supersedes_notice_id: Mapped[Optional[int]] = mapped_column(ForeignKey("notices.id"), nullable=True)


class Evidence(Base):
    __tablename__ = "evidence"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    notice_id: Mapped[int] = mapped_column(ForeignKey("notices.id"), nullable=False)
    file_path: Mapped[str] = mapped_column(String(512), nullable=False)
    uploaded_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)


class Strike(Base):
    __tablename__ = "strikes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    lease_id: Mapped[int] = mapped_column(ForeignKey("leases.id"), nullable=False)
    strike_number: Mapped[int] = mapped_column(Integer, nullable=False)  # 1,2,3
    sent_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    __table_args__ = (UniqueConstraint("lease_id", "strike_number", name="uq_lease_strike"),)


class TenantState(str, enum.Enum):
    RETAINABLE = "RETAINABLE"
    NON_RETAINABLE = "NON_RETAINABLE"


class LeaseState(Base):
    __tablename__ = "lease_states"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    lease_id: Mapped[int] = mapped_column(ForeignKey("leases.id"), nullable=False)
    state: Mapped[TenantState] = mapped_column(Enum(TenantState), default=TenantState.RETAINABLE, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    next_action: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)  # BEGIN_LEGAL_REMOVAL|PRICE_OUT_RENEWAL


class ImmutableDocument(Base):
    __tablename__ = "immutable_documents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    notice_id: Mapped[int] = mapped_column(ForeignKey("notices.id"), nullable=False)
    path: Mapped[str] = mapped_column(String(512), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    # Store a log of any superseding docs
    superseded_by: Mapped[Optional[int]] = mapped_column(ForeignKey("immutable_documents.id"), nullable=True)
