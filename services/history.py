from sqlalchemy import select
from sqlalchemy.orm import Session

from db.models import ChatLog


def get_recent_chat_history(db: Session, user_id: str, limit: int = 6) -> list[dict[str, str]]:
    stmt = (
        select(ChatLog)
        .where(ChatLog.user_id == user_id)
        .order_by(ChatLog.timestamp.desc())
        .limit(limit)
    )
    rows = db.scalars(stmt).all()
    return [
        {"message": row.message, "response": row.response, "timestamp": row.timestamp.isoformat()}
        for row in reversed(rows)
    ]


def format_chat_history(history: list[dict[str, str]]) -> str:
    if not history:
        return "No prior conversation."

    lines: list[str] = []
    for item in history:
        lines.append(f"User: {item['message']}")
        lines.append(f"Assistant: {item['response']}")
    return "\n".join(lines)
