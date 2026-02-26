from __future__ import annotations

from fastapi import FastAPI, Form, Header, HTTPException, Request
from fastapi.responses import PlainTextResponse

from app.repositories.business import get_business_by_number, get_business_config
from app.repositories.conversations import create_lead, get_lead_by_phone, log_message, update_lead_stage
from app.services.ai import ConversationState, advance_state, extract_booking_request, next_prompt
from app.services.booking import BookingRequest, book_calendly, book_google_calendar
from app.services.reviews import ReviewRequest, send_review_request
from app.services.twilio import TwilioMessage, build_twiml_response, send_sms

app = FastAPI(title="Missed Call Recovery API")


@app.get("/healthz")
async def healthz():
    return {"status": "ok"}


@app.post("/webhooks/twilio/call-event", response_class=PlainTextResponse)
async def twilio_call_event(
    CallStatus: str = Form(...),
    From: str = Form(...),
    To: str = Form(...),
    CallSid: str = Form(...),
):
    business = get_business_by_number(To)
    if not business:
        raise HTTPException(status_code=404, detail="Business not found")

    missed_statuses = {"no-answer", "busy", "failed", "canceled"}
    if CallStatus not in missed_statuses:
        return build_twiml_response()

    config = get_business_config(business["id"])
    lead_id = create_lead(business["id"], From, CallSid)
    state = ConversationState(stage="initial", messages_sent=0)
    prompt = next_prompt(config, state)
    send_sms(TwilioMessage(to_number=From, body=prompt))
    log_message(lead_id, "outbound", prompt)
    update_lead_stage(lead_id, stage=state.stage, status="in_progress")
    return build_twiml_response()


@app.post("/webhooks/twilio/sms", response_class=PlainTextResponse)
async def twilio_sms(
    Body: str = Form(...),
    From: str = Form(...),
    To: str = Form(...),
):
    business = get_business_by_number(To)
    if not business:
        raise HTTPException(status_code=404, detail="Business not found")
    config = get_business_config(business["id"])
    lead = get_lead_by_phone(business["id"], From)
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")

    log_message(lead["id"], "inbound", Body)
    state = ConversationState(stage=lead["stage"], messages_sent=0)
    next_state = advance_state(state)
    prompt = next_prompt(config, next_state)
    send_sms(TwilioMessage(to_number=From, body=prompt))
    log_message(lead["id"], "outbound", prompt)
    update_lead_stage(lead["id"], stage=next_state.stage, status="in_progress")

    if next_state.stage == "confirm":
        booking_request = extract_booking_request(Body)
        booking = BookingRequest(
            business_id=business["id"],
            customer_name="Customer",
            customer_phone=From,
            customer_email=None,
            service=booking_request["service"],
            requested_window=booking_request["requested_window"],
        )
        provider = config.get("booking_provider", "google")
        if provider == "calendly":
            result = book_calendly(booking)
        else:
            result = book_google_calendar(booking, config.get("google_tokens", {}))
        update_lead_stage(lead["id"], stage="booked", status=result.status)

    return build_twiml_response()


@app.post("/webhooks/stripe")
async def stripe_webhook(request: Request, stripe_signature: str = Header(None)):
    if not stripe_signature:
        raise HTTPException(status_code=400, detail="Missing Stripe signature")
    payload = await request.body()
    return {"received": True, "payload_size": len(payload)}


@app.post("/api/admin/review-request")
async def request_review(business_id: str, lead_phone: str, review_link: str):
    config = get_business_config(business_id)
    review_request = ReviewRequest(
        business_name=config.get("business_name", "Your Business"),
        customer_phone=lead_phone,
        review_link=review_link,
        message_template=config["prompts"]["review"],
    )
    send_review_request(review_request)
    return {"status": "sent"}


@app.get("/api/admin/metrics")
async def admin_metrics(business_id: str):
    return {"business_id": business_id, "recovered_revenue": 0, "appointments": 0}


@app.get("/api/platform/businesses")
async def list_businesses():
    return {"businesses": []}


@app.post("/api/platform/businesses")
async def create_business(name: str, twilio_number: str, timezone: str):
    return {"id": "new-business", "name": name, "twilio_number": twilio_number, "timezone": timezone}
