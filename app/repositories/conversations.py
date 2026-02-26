from __future__ import annotations

from typing import Any

from app.db import get_db


def create_lead(business_id: str, phone_number: str, call_sid: str) -> str:
    query = """
        INSERT INTO leads (business_id, phone_number, call_sid, status)
        VALUES (%s, %s, %s, 'new')
        RETURNING id
    """
    with get_db() as connection:
        with connection.cursor() as cursor:
            cursor.execute(query, (business_id, phone_number, call_sid))
            return str(cursor.fetchone()[0])


def log_message(lead_id: str, direction: str, body: str) -> None:
    query = """
        INSERT INTO messages (lead_id, direction, body)
        VALUES (%s, %s, %s)
    """
    with get_db() as connection:
        with connection.cursor() as cursor:
            cursor.execute(query, (lead_id, direction, body))


def update_lead_stage(lead_id: str, stage: str, status: str) -> None:
    query = """
        UPDATE leads
        SET stage = %s, status = %s, updated_at = now()
        WHERE id = %s
    """
    with get_db() as connection:
        with connection.cursor() as cursor:
            cursor.execute(query, (stage, status, lead_id))


def get_lead_by_phone(business_id: str, phone_number: str) -> dict[str, Any] | None:
    query = """
        SELECT id, stage, status
        FROM leads
        WHERE business_id = %s AND phone_number = %s
        ORDER BY created_at DESC
        LIMIT 1
    """
    with get_db() as connection:
        with connection.cursor() as cursor:
            cursor.execute(query, (business_id, phone_number))
            row = cursor.fetchone()
            if not row:
                return None
            return {"id": str(row[0]), "stage": row[1], "status": row[2]}
