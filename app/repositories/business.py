from typing import Any

from app.db import get_db


DEFAULT_PROMPTS = {
    "initial": "Hi {first_name}, saw your call. Need help booking?",
    "qualify_1": "What service do you need and when?",
    "qualify_2": "Any preferences or details we should know?",
    "qualify_3": "Best email to send confirmation?",
    "confirm": "Thanks! Booking now and will confirm shortly.",
    "review": "Thanks for choosing us! Could you review us? {link}",
}


def get_business_by_number(phone_number: str) -> dict[str, Any] | None:
    query = """
        SELECT id, name, timezone, status, config
        FROM businesses
        WHERE twilio_number = %s AND status = 'active'
        LIMIT 1
    """
    with get_db() as connection:
        with connection.cursor() as cursor:
            cursor.execute(query, (phone_number,))
            row = cursor.fetchone()
            if not row:
                return None
            return {
                "id": row[0],
                "name": row[1],
                "timezone": row[2],
                "status": row[3],
                "config": row[4] or {},
            }


def get_business_config(business_id: str) -> dict[str, Any]:
    query = "SELECT config FROM businesses WHERE id = %s"
    with get_db() as connection:
        with connection.cursor() as cursor:
            cursor.execute(query, (business_id,))
            row = cursor.fetchone()
            config = row[0] if row else {}
    prompts = DEFAULT_PROMPTS | config.get("prompts", {})
    return {**config, "prompts": prompts}
