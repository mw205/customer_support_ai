from typing import Any

from sqlalchemy.orm import Session

from config import get_settings
from db.models import Ticket, User
from db.mysql import create_ticket, get_or_create_user
from services.history import get_recent_chat_history
from services.n8n_webhook import send_escalation_webhook


def ensure_user(db: Session, user_id: str) -> User:
    return get_or_create_user(db, user_id)


def create_escalation_ticket(db: Session, user_id: str, message: str) -> Ticket:
    return create_ticket(db, user_id=user_id, message=message, status="escalated")


def recent_chat_history(
    db: Session, user_id: str, limit: int = 5
) -> list[dict[str, Any]]:
    return get_recent_chat_history(db, user_id, limit=limit)


def escalate_to_human(
    db: Session, user_id: str, message: str, state: dict[str, Any]
) -> dict[str, Any]:
    settings = get_settings()
    user = ensure_user(db, user_id)
    ticket = create_escalation_ticket(db, user_id=user_id, message=message)
    history = recent_chat_history(db, user_id)
    history.append(
        {
            "message": message,
            "response": state.get("response", ""),
            "timestamp": "pending",
        }
    )

    payload = {
        "ticket_id": ticket.id,
        "user_email": user.email or settings.default_support_email,
        "message": message,
        "chat_history": history,
        "guardrail_reasons": state.get("guardrail_reasons", []),
    }

    webhook_error = None
    try:
        send_escalation_webhook(payload)
    except Exception as exc:
        webhook_error = str(exc)

    response = f"I've escalated this to human support and created ticket #{ticket.id}."
    if webhook_error:
        response += " Email delivery could not be confirmed, but the ticket is stored in the system."

    return {
        "response": response,
        "confidence": 1.0,
        "escalated": True,
        "ticket_id": ticket.id,
        "tool_used": True,
        "rag_used": state.get("rag_used", False),
    }
