from __future__ import annotations
from datetime import date, datetime
from typing import Optional

from sqlmodel import Field, SQLModel, Relationship


class Reservation(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    check_in: date
    check_out: date
    total_price: float
    created_at: datetime = Field(default_factory=datetime.utcnow, nullable=False)

    listing_id: int = Field(foreign_key="listing.id")
    listing: "Listing" = Relationship(back_populates="reservations")

    guest_id: int = Field(foreign_key="user.id")
    guest: "User" = Relationship(back_populates="reservations")
