from __future__ import annotations
from datetime import datetime
from typing import Optional

from sqlmodel import Field, SQLModel, Relationship


class Listing(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    title: str
    description: Optional[str] = None
    price_per_night: float
    address: Optional[str] = None
    city: Optional[str] = None
    country: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow, nullable=False)

    owner_id: int = Field(foreign_key="user.id")
    owner: "User" = Relationship(back_populates="listings")

    reservations: list["Reservation"] = Relationship(back_populates="listing")
