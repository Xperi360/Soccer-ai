from __future__ import annotations
from fastapi import APIRouter, HTTPException
from app.db import get_session
from app.models import Property
from app.schemas import ToggleUpdate, PropertyCreate, PropertyOut
from app.services import lock_toggle_if_needed

router = APIRouter()


@router.post("/properties", response_model=PropertyOut)
def create_property(payload: PropertyCreate):
    with get_session() as db:
        prop = Property(name=payload.name, location_code=payload.location_code)
        db.add(prop)
        db.flush()
        db.refresh(prop)
        return prop


@router.post("/seed", response_model=PropertyOut)
def seed_apapa():
    with get_session() as db:
        # Create a default Apapa GRA property if none exists
        prop = (
            db.query(Property)
            .filter(Property.location_code == "APAPA_GRA")
            .order_by(Property.id)
            .first()
        )
        if not prop:
            prop = Property(name="Apapa Test Block", location_code="APAPA_GRA")
            db.add(prop)
            db.flush()
            db.refresh(prop)
        return prop


@router.get("/properties/{property_id}", response_model=PropertyOut)
def get_property(property_id: int):
    with get_session() as db:
        prop = db.query(Property).get(property_id)
        if not prop:
            raise HTTPException(status_code=404, detail="Property not found")
        return prop


@router.put("/properties/{property_id}/enforce-1yr-toggle")
def update_toggle(property_id: int, payload: ToggleUpdate):
    with get_session() as db:
        prop = db.query(Property).get(property_id)
        if not prop:
            raise HTTPException(status_code=404, detail="Property not found")
        if lock_toggle_if_needed(db, prop):
            # lock to ON, non-editable
            prop.landlord_toggle_enforce_1yr_cap = True
            db.flush()
            return {"enforce_1yr_cap": True, "locked": True}
        prop.landlord_toggle_enforce_1yr_cap = bool(payload.enforce_1yr_cap)
        db.flush()
        return {"enforce_1yr_cap": prop.landlord_toggle_enforce_1yr_cap, "locked": False}


@router.get("/properties/{property_id}/enforce-1yr-toggle")
def read_toggle(property_id: int):
    with get_session() as db:
        prop = db.query(Property).get(property_id)
        if not prop:
            raise HTTPException(status_code=404, detail="Property not found")
        locked = lock_toggle_if_needed(db, prop)
        # Tooltip text per 12.3
        tooltip = "Apapa GRA properties were exempt under the 2011 regime."
        return {
            "enforce_1yr_cap": True if locked else prop.landlord_toggle_enforce_1yr_cap,
            "locked": locked,
            "tooltip": tooltip,
        }
