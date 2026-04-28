from typing import Literal

from pydantic import BaseModel, Field

from services.guardrails import detect_sentiment
from services.history import format_chat_history
from services.llm import get_chat_model


class RouteDecision(BaseModel):
    route: Literal["knowledge", "action", "escalate"]
    domain: Literal["faq", "policy", "order", "ticket", "general"]
    confidence: float = Field(ge=0.0, le=1.0)


def _heuristic_route(message: str) -> RouteDecision:
    lowered = message.lower()
    if any(term in lowered for term in ("agent", "human", "representative")):
        return RouteDecision(route="escalate", domain="ticket", confidence=0.95)
    if any(term in lowered for term in ("order", "tracking", "status")):
        return RouteDecision(route="action", domain="order", confidence=0.85)
    if any(term in lowered for term in ("refund", "return", "policy", "privacy", "cancel")):
        return RouteDecision(route="knowledge", domain="policy", confidence=0.8)
    return RouteDecision(route="knowledge", domain="faq", confidence=0.7)


def route_message(message: str, history: list[dict[str, str]] | None = None) -> dict:
    sentiment = detect_sentiment(message)
    history_text = format_chat_history(history or [])

    try:
        llm = get_chat_model()
        structured_llm = llm.with_structured_output(RouteDecision)
        decision = structured_llm.invoke(
            [
                (
                    "system",
                    "Classify customer support messages into route and domain. "
                    "Use route=knowledge for FAQ or policy questions, route=action for operational requests such as order status or ticket creation, "
                    "and route=escalate when the user explicitly asks for a human or is highly upset. "
                    "Use conversation history to resolve short follow-up requests.",
                ),
                (
                    "human",
                    f"Conversation history:\n{history_text}\n\nLatest customer message:\n{message}",
                ),
            ]
        )
    except Exception:
        decision = _heuristic_route(message)

    return {
        "route": decision.route,
        "domain": decision.domain,
        "sentiment": sentiment,
        "confidence": decision.confidence,
    }
