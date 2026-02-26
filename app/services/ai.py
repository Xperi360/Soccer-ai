from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass
class ConversationState:
    stage: str
    messages_sent: int


def next_prompt(config: dict[str, Any], state: ConversationState) -> str:
    prompts = config["prompts"]
    if state.stage == "initial":
        return prompts["initial"]
    if state.stage == "qualify_1":
        return prompts["qualify_1"]
    if state.stage == "qualify_2":
        return prompts["qualify_2"]
    if state.stage == "qualify_3":
        return prompts["qualify_3"]
    return prompts["confirm"]


def advance_state(state: ConversationState) -> ConversationState:
    order = ["initial", "qualify_1", "qualify_2", "qualify_3", "confirm"]
    try:
        index = order.index(state.stage)
    except ValueError:
        return ConversationState(stage="confirm", messages_sent=state.messages_sent)
    next_stage = order[min(index + 1, len(order) - 1)]
    return ConversationState(stage=next_stage, messages_sent=state.messages_sent + 1)


def extract_booking_request(text: str) -> dict[str, Any]:
    return {
        "raw": text,
        "requested_window": "next available",
        "service": "general",
    }
