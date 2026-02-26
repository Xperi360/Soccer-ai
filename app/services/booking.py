from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import requests

from app.config import settings


@dataclass
class BookingRequest:
    business_id: str
    customer_name: str
    customer_phone: str
    customer_email: str | None
    service: str
    requested_window: str


@dataclass
class BookingResult:
    status: str
    provider: str
    confirmation_id: str | None
    event_link: str | None


def book_google_calendar(request: BookingRequest, google_tokens: dict[str, Any]) -> BookingResult:
    headers = {"Authorization": f"Bearer {google_tokens['access_token']}", "Content-Type": "application/json"}
    payload = {
        "summary": f"{request.service} appointment",
        "description": f"Booked via SMS for {request.customer_name}",
        "start": {"dateTime": request.requested_window, "timeZone": "UTC"},
        "end": {"dateTime": request.requested_window, "timeZone": "UTC"},
    }
    response = requests.post(
        "https://www.googleapis.com/calendar/v3/calendars/primary/events",
        headers=headers,
        json=payload,
        timeout=10,
    )
    response.raise_for_status()
    data = response.json()
    return BookingResult(
        status="confirmed",
        provider="google",
        confirmation_id=data.get("id"),
        event_link=data.get("htmlLink"),
    )


def book_calendly(request: BookingRequest) -> BookingResult:
    if not settings.calendly_api_token:
        return BookingResult(status="failed", provider="calendly", confirmation_id=None, event_link=None)
    headers = {"Authorization": f"Bearer {settings.calendly_api_token}", "Content-Type": "application/json"}
    payload = {
        "invitee": {"name": request.customer_name, "email": request.customer_email},
        "questions_and_answers": [],
    }
    response = requests.post("https://api.calendly.com/scheduled_events", headers=headers, json=payload, timeout=10)
    response.raise_for_status()
    data = response.json()
    return BookingResult(
        status="confirmed",
        provider="calendly",
        confirmation_id=data.get("resource", {}).get("uri"),
        event_link=data.get("resource", {}).get("uri"),
    )
