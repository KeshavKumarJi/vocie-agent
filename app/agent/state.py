"""
LangGraph conversation state — TypedDict shared across all nodes.
"""
from typing import TypedDict, Optional, List


class ConversationState(TypedDict):
    # ── Conversation control ──────────────────────────────
    current_node: str            # e.g. "greeting", "collect_name"
    turn_count: int              # total turns in conversation
    node_turn_count: int         # turns spent in current node
    fallback_count: int          # consecutive misunderstandings
    is_complete: bool            # True when FAREWELL reached
    call_sid: str                # Twilio call SID

    # ── Collected lead data ───────────────────────────────
    customer_name: Optional[str]
    preferred_location: Optional[str]
    plot_size_preference: Optional[str]
    budget_raw: Optional[str]
    budget_min: Optional[int]
    budget_max: Optional[int]
    phone_number: Optional[str]

    # ── Conversation history ──────────────────────────────
    messages: List[dict]         # [{role: "user"|"assistant", content: "..."}]
    transcript: str              # Full conversation as plain text


def initial_state(call_sid: str, phone_number: str) -> ConversationState:
    return ConversationState(
        current_node="greeting",
        turn_count=0,
        node_turn_count=0,
        fallback_count=0,
        is_complete=False,
        call_sid=call_sid,
        customer_name=None,
        preferred_location=None,
        plot_size_preference=None,
        budget_raw=None,
        budget_min=None,
        budget_max=None,
        phone_number=phone_number,
        messages=[],
        transcript="",
    )
