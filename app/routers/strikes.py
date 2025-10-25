from __future__ import annotations
from fastapi import APIRouter, HTTPException
from app.db import get_session
from app.models import Lease, Strike, LeaseState, TenantState
from app.schemas import StrikeCreate, LeaseStateOut
from app.services import update_lease_state_on_strike, set_next_action

router = APIRouter()


@router.post("/send", response_model=LeaseStateOut)
def send_strike(payload: StrikeCreate):
    with get_session() as db:
        lease = db.query(Lease).get(payload.lease_id)
        if not lease:
            raise HTTPException(status_code=404, detail="Lease not found")
        if payload.strike_number not in (1, 2, 3):
            raise HTTPException(status_code=400, detail="strike_number must be 1, 2, or 3")
        s = Strike(lease_id=lease.id, strike_number=payload.strike_number)
        db.add(s)
        db.flush()
        state = update_lease_state_on_strike(db, lease.id, payload.strike_number)
        db.flush()
        return LeaseStateOut(lease_id=state.lease_id, state=state.state.value, next_action=state.next_action)


@router.post("/{lease_id}/action/{action}", response_model=LeaseStateOut)
def choose_next_action(lease_id: int, action: str):
    with get_session() as db:
        state = set_next_action(db, lease_id, action)
        return LeaseStateOut(lease_id=state.lease_id, state=state.state.value, next_action=state.next_action)


@router.post("/{lease_id}/enforce-next-interaction", response_model=LeaseStateOut)
def enforce_next_interaction(lease_id: int):
    """Idempotent helper to assert 17.4 is in effect and that a next_action is chosen when NON-RETAINABLE."""
    with get_session() as db:
        state = db.query(LeaseState).filter(LeaseState.lease_id == lease_id).one_or_none()
        if not state:
            state = LeaseState(lease_id=lease_id, state=TenantState.RETAINABLE)
            db.add(state)
            db.flush()
        if state.state == TenantState.NON_RETAINABLE and not state.next_action:
            raise HTTPException(status_code=409, detail="Next interaction blocked until a next action is chosen.")
        return LeaseStateOut(lease_id=state.lease_id, state=state.state.value, next_action=state.next_action)


@router.get("/{lease_id}/state", response_model=LeaseStateOut)
def read_state(lease_id: int):
    with get_session() as db:
        state = db.query(LeaseState).filter(LeaseState.lease_id == lease_id).one_or_none()
        if not state:
            state = LeaseState(lease_id=lease_id, state=TenantState.RETAINABLE)
            db.add(state)
            db.flush()
        return LeaseStateOut(lease_id=state.lease_id, state=state.state.value, next_action=state.next_action)
