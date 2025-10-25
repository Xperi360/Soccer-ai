from __future__ import annotations
from datetime import date
from typing import Optional, Literal
from pydantic import BaseModel, Field
from enum import Enum


class LawRegime(str, Enum):
    R2011_EXEMPT = "2011_EXEMPT"
    R2025_GLOBAL = "2025_GLOBAL"


class ComplianceRuleOut(BaseModel):
    id: int
    regime: LawRegime
    enacted: bool
    lock_ui_boolean: bool
    effective_from: Optional[date]

    class Config:
        from_attributes = True


class PropertyCreate(BaseModel):
    name: str
    location_code: str


class PropertyOut(BaseModel):
    id: int
    name: str
    location_code: str
    landlord_toggle_enforce_1yr_cap: bool

    class Config:
        from_attributes = True


class ToggleUpdate(BaseModel):
    enforce_1yr_cap: bool = Field(..., description="ENFORCE_1YR_CAP toggle state")


class LeaseCreate(BaseModel):
    property_id: int
    tenant_name: str
    tenant_address: str
    tenancy_type: Literal["monthly", "yearly"]
    start_date: date
    months_paid_upfront: int


class LeaseOut(BaseModel):
    id: int
    property_id: int
    tenant_id: int
    tenancy_type: str
    start_date: date
    months_paid_upfront: int
    status: str

    class Config:
        from_attributes = True


class NoticeRequest(BaseModel):
    lease_id: int
    notice_type: Literal["QUIT", "TL4_INTENTION"]
    landlord_name: str
    landlord_address: str
    tenant_name: str
    tenant_address: str
    grounds: str
    issue_date: date


class NoticeOut(BaseModel):
    id: int
    lease_id: int
    notice_type: str
    issue_date: date
    generated_pdf_path: str

    class Config:
        from_attributes = True


class StrikeCreate(BaseModel):
    lease_id: int
    strike_number: int


class LeaseStateOut(BaseModel):
    lease_id: int
    state: str
    next_action: Optional[str]

    class Config:
        from_attributes = True
