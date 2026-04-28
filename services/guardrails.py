from dataclasses import dataclass, field


UNCERTAINTY_PHRASES = ("maybe", "i think", "probably", "perhaps", "possibly")
NEGATIVE_TERMS = (
    "angry",
    "upset",
    "terrible",
    "worst",
    "unacceptable",
    "frustrated",
    "refund now",
    "bad service",
)


@dataclass
class GuardrailResult:
    escalate: bool
    reasons: list[str] = field(default_factory=list)


def detect_sentiment(message: str) -> str:
    lowered = message.lower()
    if any(term in lowered for term in NEGATIVE_TERMS):
        return "negative"
    return "neutral"


def run_guardrails(state: dict) -> GuardrailResult:
    reasons: list[str] = []

    confidence = float(state.get("confidence", 0.0))
    domain = state.get("domain", "")
    sentiment = state.get("sentiment", "neutral")
    response = state.get("response", "")

    if confidence < 0.6:
        reasons.append("low_confidence")

    if domain == "order" and not state.get("tool_used", False):
        reasons.append("order_without_tool")

    if domain == "policy" and not state.get("rag_used", False):
        reasons.append("policy_without_rag")

    if sentiment == "negative":
        reasons.append("negative_sentiment")

    lowered_response = response.lower()
    if any(phrase in lowered_response for phrase in UNCERTAINTY_PHRASES):
        reasons.append("uncertain_response")

    return GuardrailResult(escalate=bool(reasons), reasons=reasons)
