from __future__ import annotations

import base64
from dataclasses import dataclass
from typing import Any

import requests

from app.config import settings


@dataclass
class TwilioMessage:
    to_number: str
    body: str
    from_number: str | None = None


def send_sms(message: TwilioMessage) -> dict[str, Any]:
    from_number = message.from_number or settings.twilio_from_number
    auth = f"{settings.twilio_account_sid}:{settings.twilio_auth_token}".encode("utf-8")
    token = base64.b64encode(auth).decode("utf-8")
    response = requests.post(
        f"https://api.twilio.com/2010-04-01/Accounts/{settings.twilio_account_sid}/Messages.json",
        headers={"Authorization": f"Basic {token}"},
        data={"From": from_number, "To": message.to_number, "Body": message.body},
        timeout=10,
    )
    response.raise_for_status()
    return response.json()


def build_twiml_response(message: str | None = None) -> str:
    if message:
        return f"<?xml version=\"1.0\" encoding=\"UTF-8\"?><Response><Message>{message}</Message></Response>"
    return "<?xml version=\"1.0\" encoding=\"UTF-8\"?><Response></Response>"
