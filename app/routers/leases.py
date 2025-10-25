from __future__ import annotations
from datetime import datetime
from fastapi import APIRouter, HTTPException
from app.db import get_session
from app.models import Property, Tenant, Lease
from app.schemas import LeaseCreate, LeaseOut
from app.services import validate_advance_rent, require_renewal_allowed

router = APIRouter()


@router.post("/", response_model=LeaseOut)
def create_lease(payload: LeaseCreate):
    with get_session() as db:
        prop = db.query(Property).get(payload.property_id)
        if not prop:
            raise HTTPException(status_code=404, detail="Property not found")
        validate_advance_rent(db, prop, payload.months_paid_upfront)
        tenant = Tenant(name=payload.tenant_name, address=payload.tenant_address)
        db.add(tenant)
        db.flush()
        lease = Lease(
            property_id=prop.id,
            tenant_id=tenant.id,
            tenancy_type=payload.tenancy_type,
            start_date=datetime.combine(payload.start_date, datetime.min.time()),
            months_paid_upfront=payload.months_paid_upfront,
        )
        db.add(lease)
        db.flush()
        db.refresh(lease)
        return lease


@router.post("/{lease_id}/renew", response_model=LeaseOut)
def renew_lease(lease_id: int, payload: LeaseCreate):
    with get_session() as db:
        old = db.query(Lease).get(lease_id)
        if not old:
            raise HTTPException(status_code=404, detail="Lease not found")
        # Enforce 17.3-17.4
        require_renewal_allowed(db, lease_id)
        prop = db.query(Property).get(payload.property_id)
        if not prop:
            raise HTTPException(status_code=404, detail="Property not found")
        validate_advance_rent(db, prop, payload.months_paid_upfront)
        tenant = db.query(Tenant).get(old.tenant_id)
        # tenant info may update
        tenant.name = payload.tenant_name
        tenant.address = payload.tenant_address
        db.flush()
        new_lease = Lease(
            property_id=prop.id,
            tenant_id=tenant.id,
            tenancy_type=payload.tenancy_type,
            start_date=datetime.combine(payload.start_date, datetime.min.time()),
            months_paid_upfront=payload.months_paid_upfront,
            renewed_from_id=old.id,
        )
        db.add(new_lease)
        db.flush()
        db.refresh(new_lease)
        return new_lease
