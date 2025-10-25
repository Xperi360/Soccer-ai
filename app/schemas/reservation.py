from datetime import date, datetime

from sqlmodel import SQLModel


class ReservationBase(SQLModel):
    check_in: date
    check_out: date


class ReservationCreate(ReservationBase):
    listing_id: int


class ReservationRead(ReservationBase):
    id: int
    total_price: float
    created_at: datetime
    listing_id: int
    guest_id: int
