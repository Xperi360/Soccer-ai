from datetime import timedelta
from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session, select

from app.core.deps import get_current_user, get_db
from app.models.listing import Listing
from app.models.reservation import Reservation
from app.models.user import User
from app.schemas.reservation import ReservationCreate, ReservationRead


router = APIRouter(prefix="/reservations", tags=["reservations"])


def _dates_overlap(a_start, a_end, b_start, b_end) -> bool:
    return not (a_end <= b_start or a_start >= b_end)


@router.post("/", response_model=ReservationRead, status_code=status.HTTP_201_CREATED)
def create_reservation(
    reservation_in: ReservationCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if reservation_in.check_in >= reservation_in.check_out:
        raise HTTPException(status_code=400, detail="check_in must be before check_out")

    listing = db.get(Listing, reservation_in.listing_id)
    if not listing:
        raise HTTPException(status_code=404, detail="Listing not found")
    if listing.owner_id == current_user.id:
        raise HTTPException(status_code=400, detail="Owners cannot reserve their own listing")

    # Overlap check
    existing = db.exec(select(Reservation).where(Reservation.listing_id == listing.id)).all()
    for res in existing:
        if _dates_overlap(reservation_in.check_in, reservation_in.check_out, res.check_in, res.check_out):
            raise HTTPException(status_code=400, detail="Reservation dates overlap with an existing booking")

    nights = (reservation_in.check_out - reservation_in.check_in).days
    if nights <= 0:
        raise HTTPException(status_code=400, detail="Invalid stay length")
    total_price = nights * listing.price_per_night

    reservation = Reservation(
        check_in=reservation_in.check_in,
        check_out=reservation_in.check_out,
        total_price=total_price,
        listing_id=listing.id,
        guest_id=current_user.id,
    )
    db.add(reservation)
    db.commit()
    db.refresh(reservation)
    return reservation


@router.get("/me", response_model=List[ReservationRead])
def list_my_reservations(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return db.exec(select(Reservation).where(Reservation.guest_id == current_user.id)).all()
