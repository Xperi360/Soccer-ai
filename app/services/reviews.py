from __future__ import annotations

from dataclasses import dataclass

from app.services.twilio import TwilioMessage, send_sms


@dataclass
class ReviewRequest:
    business_name: str
    customer_phone: str
    review_link: str
    message_template: str


def send_review_request(request: ReviewRequest) -> None:
    body = request.message_template.format(link=request.review_link, business=request.business_name)
    send_sms(TwilioMessage(to_number=request.customer_phone, body=body))
