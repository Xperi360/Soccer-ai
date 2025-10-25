from datetime import datetime
from typing import Optional

from sqlmodel import SQLModel


class ListingBase(SQLModel):
    title: str
    description: Optional[str] = None
    price_per_night: float
    address: Optional[str] = None
    city: Optional[str] = None
    country: Optional[str] = None


class ListingCreate(ListingBase):
    pass


class ListingUpdate(SQLModel):
    title: Optional[str] = None
    description: Optional[str] = None
    price_per_night: Optional[float] = None
    address: Optional[str] = None
    city: Optional[str] = None
    country: Optional[str] = None


class ListingRead(ListingBase):
    id: int
    created_at: datetime
    owner_id: int
