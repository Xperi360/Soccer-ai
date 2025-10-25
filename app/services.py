from __future__ import annotations
from datetime import datetime, timedelta, date
from typing import Optional, Tuple
from hashlib import sha256
import os
from fastapi import HTTPException
from sqlalchemy.orm import Session
from app.models import (
    ComplianceRule,
    LawRegime,
    Property,
    Tenant,
    Lease,
    Notice,
    NoticeType,
    Evidence,
    Strike,
    LeaseState,
    TenantState,
    ImmutableDocument,
)

APAPA_GRA = "APAPA_GRA"


def resolve_active_regime(db: Session) -> LawRegime:
    # 2025_GLOBAL if there is an enacted and lock flag true
    rule_2025 = (
        db.query(ComplianceRule)
        .filter(
            ComplianceRule.regime == LawRegime.R2025_GLOBAL,
            ComplianceRule.enacted.is_(True),
            ComplianceRule.lock_ui_boolean.is_(True),
        )
        .order_by(ComplianceRule.effective_from.desc().nullslast())
        .first()
    )
    if rule_2025:
        return LawRegime.R2025_GLOBAL
    return LawRegime.R2011_EXEMPT


def is_location_exempt_2011(property: Property) -> bool:
    return property.location_code == APAPA_GRA


def should_lock_toggle(db: Session) -> bool:
    rule_2025 = (
        db.query(ComplianceRule)
        .filter(
            ComplianceRule.regime == LawRegime.R2025_GLOBAL,
            ComplianceRule.enacted.is_(True),
            ComplianceRule.lock_ui_boolean.is_(True),
        )
        .first()
    )
    return bool(rule_2025)


def validate_advance_rent(db: Session, property: Property, months_paid_upfront: int) -> None:
    active_regime = resolve_active_regime(db)
    enforce_toggle = property.landlord_toggle_enforce_1yr_cap

    # 12.1-12.6, 14.1-14.2: apply logic
    if active_regime == LawRegime.R2025_GLOBAL:
        if months_paid_upfront > 12:
            raise HTTPException(status_code=400, detail="Advance rent exceeds 1 year under 2025 regime")
        return

    # 2011 regime
    if enforce_toggle:
        if months_paid_upfront > 12:
            raise HTTPException(status_code=400, detail="Advance rent exceeds 1 year due to toggle enforcement")
        return

    # toggle off, can allow >1 year only if location exempt
    if not is_location_exempt_2011(property):
        if months_paid_upfront > 12:
            raise HTTPException(status_code=400, detail="Advance rent exceeds 1 year outside exempt location")


def compute_quit_notice_months(tenancy_type: str) -> int:
    if tenancy_type == "monthly":
        return 1
    if tenancy_type == "yearly":
        return 6
    raise HTTPException(status_code=400, detail="Unknown tenancy type for notice computation")


def compute_notice_schedule(tenancy_type: str, issue_date: date) -> Tuple[date, date]:
    months = compute_quit_notice_months(tenancy_type)
    # Quit notice ends after months
    quit_end = add_months(issue_date, months)
    # TL4 intention is after quit period lapses (next day)
    tl4_date = quit_end + timedelta(days=1)
    return quit_end, tl4_date


def add_months(d: date, months: int) -> date:
    # Simple month addition without external deps
    year = d.year + (d.month - 1 + months) // 12
    month = (d.month - 1 + months) % 12 + 1
    day = min(d.day, [31, 29 if year % 4 == 0 and (year % 100 != 0 or year % 400 == 0) else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][month - 1])
    return date(year, month, day)


def ensure_notice_required_fields(
    landlord_name: str,
    landlord_address: str,
    tenant_name: str,
    tenant_address: str,
    grounds: str,
) -> None:
    missing = []
    if not landlord_name:
        missing.append("landlord_name")
    if not landlord_address:
        missing.append("landlord_address")
    if not tenant_name:
        missing.append("tenant_name")
    if not tenant_address:
        missing.append("tenant_address")
    if not grounds:
        missing.append("grounds")
    if missing:
        raise HTTPException(status_code=400, detail=f"Missing required fields: {', '.join(missing)}")


def write_immutable_pdf(bytes_content: bytes, storage_dir: str, basename: str) -> str:
    os.makedirs(storage_dir, exist_ok=True)
    digest = sha256(bytes_content).hexdigest()
    filename = f"{basename}-{digest[:8]}.pdf"
    path = os.path.join(storage_dir, filename)
    if os.path.exists(path):
        return path
    with open(path, "wb") as f:
        f.write(bytes_content)
    # Make file read-only (immutable-ish at FS level)
    os.chmod(path, 0o444)
    return path


def generate_notice_pdf_content(payload: dict) -> bytes:
    # Minimal placeholder; in real life render a proper PDF
    lines = [f"{k}: {v}" for k, v in sorted(payload.items())]
    return ("\n".join(lines)).encode("utf-8")


def lock_toggle_if_needed(db: Session, property: Property) -> bool:
    # Returns whether toggle should be locked (non-editable)
    return should_lock_toggle(db)


def update_lease_state_on_strike(db: Session, lease_id: int, strike_number: int) -> LeaseState:
    state = db.query(LeaseState).filter(LeaseState.lease_id == lease_id).one_or_none()
    if not state:
        state = LeaseState(lease_id=lease_id, state=TenantState.RETAINABLE, next_action=None)
        db.add(state)
        db.flush()

    if strike_number == 3:
        state.state = TenantState.NON_RETAINABLE
        state.updated_at = datetime.utcnow()
        # After Strike 3 present exactly two choices and enforce next interaction
        state.next_action = None  # Will be set to one of two choices via endpoints
    return state


def set_next_action(db: Session, lease_id: int, action: str) -> LeaseState:
    if action not in ("BEGIN_LEGAL_REMOVAL", "PRICE_OUT_RENEWAL"):
        raise HTTPException(status_code=400, detail="Invalid next action")
    state = db.query(LeaseState).filter(LeaseState.lease_id == lease_id).one_or_none()
    if not state or state.state != TenantState.NON_RETAINABLE:
        raise HTTPException(status_code=400, detail="Next action allowed only when NON-RETAINABLE")
    state.next_action = action
    state.updated_at = datetime.utcnow()
    return state


def get_lease_state(db: Session, lease_id: int) -> LeaseState:
    state = db.query(LeaseState).filter(LeaseState.lease_id == lease_id).one_or_none()
    if not state:
        state = LeaseState(lease_id=lease_id, state=TenantState.RETAINABLE, next_action=None)
        db.add(state)
        db.flush()
    return state


def require_renewal_allowed(db: Session, lease_id: int) -> None:
    """Enforce 17.3-17.4: if NON-RETAINABLE, only allow renewal when next_action=PRICE_OUT_RENEWAL."""
    state = get_lease_state(db, lease_id)
    if state.state == TenantState.NON_RETAINABLE and state.next_action != "PRICE_OUT_RENEWAL":
        raise HTTPException(
            status_code=400,
            detail="Renewal blocked: tenant NON-RETAINABLE; choose PRICE_OUT_RENEWAL or begin legal removal.",
        )
