from datetime import datetime, timezone
from typing import Any, Literal, TypedDict

from langgraph.graph import END, START, StateGraph
from sqlalchemy.orm import Session

from agents.escalation import ensure_user, escalate_to_human
from agents.rag_agent import answer_with_rag
from agents.router import route_message
from agents.tool_agent import handle_action
from services.guardrails import run_guardrails
from services.history import get_recent_chat_history
from services.observability import log_chat_event, new_trace_id


class SupportState(TypedDict, total=False):
    trace_id: str
    user_id: str
    message: str
    chat_history: list[dict[str, str]]
    route: Literal["knowledge", "action", "escalate"]
    domain: Literal["faq", "policy", "order", "ticket", "general"]
    response: str
    confidence: float
    sentiment: str
    rag_used: bool
    tool_used: bool
    escalated: bool
    guardrail_reasons: list[str]
    ticket_id: int
    tool_name: str
    source_ids: list[str]
    search_query: str
    execution_trace: list[dict[str, Any]]


def _trace_step(state: SupportState, node: str, details: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    step = {
        "node": node,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    if details:
        step["details"] = details
    return [*state.get("execution_trace", []), step]


def load_context_node(state: SupportState, db: Session) -> SupportState:
    ensure_user(db, state["user_id"])
    history = get_recent_chat_history(db, state["user_id"])
    return {
        "chat_history": history,
        "execution_trace": _trace_step(state, "load_context", {"history_count": len(history)}),
    }


def router_node(state: SupportState) -> SupportState:
    result = route_message(state["message"], state.get("chat_history", []))
    result["execution_trace"] = _trace_step(
        state,
        "router",
        {"route": result.get("route"), "domain": result.get("domain")},
    )
    return result


def knowledge_node(state: SupportState) -> SupportState:
    result = answer_with_rag(state["message"], state.get("chat_history", []))
    result["execution_trace"] = _trace_step(
        state,
        "knowledge",
        {"source_ids": result.get("source_ids", []), "search_query": result.get("search_query")},
    )
    return result


def action_node(state: SupportState, db: Session) -> SupportState:
    result = handle_action(
        state["message"],
        state["user_id"],
        state["domain"],
        db,
        state.get("chat_history", []),
    )
    result["execution_trace"] = _trace_step(
        state,
        "action",
        {"tool_name": result.get("tool_name"), "tool_used": result.get("tool_used", False)},
    )
    return result


def guardrail_node(state: SupportState) -> SupportState:
    result = run_guardrails(state)
    return {
        "guardrail_reasons": result.reasons,
        "escalated": result.escalate,
        "execution_trace": _trace_step(
            state,
            "guardrails",
            {"escalated": result.escalate, "reasons": result.reasons},
        ),
    }


def escalation_node(state: SupportState, db: Session) -> SupportState:
    result = escalate_to_human(db, state["user_id"], state["message"], state)
    result["execution_trace"] = _trace_step(
        state,
        "escalation",
        {"ticket_id": result.get("ticket_id"), "escalated": True},
    )
    return result


def _route_from_router(state: SupportState) -> str:
    return state["route"]


def _route_after_guardrails(state: SupportState) -> str:
    return "escalate" if state.get("escalated") else "end"


def build_support_graph(db: Session):
    graph = StateGraph(SupportState)

    graph.add_node("load_context", lambda state: load_context_node(state, db))
    graph.add_node("router", router_node)
    graph.add_node("knowledge", knowledge_node)
    graph.add_node("action", lambda state: action_node(state, db))
    graph.add_node("guardrails", guardrail_node)
    graph.add_node("escalation", lambda state: escalation_node(state, db))

    graph.add_edge(START, "load_context")
    graph.add_edge("load_context", "router")
    graph.add_conditional_edges(
        "router",
        _route_from_router,
        {
            "knowledge": "knowledge",
            "action": "action",
            "escalate": "escalation",
        },
    )
    graph.add_edge("knowledge", "guardrails")
    graph.add_edge("action", "guardrails")
    graph.add_conditional_edges(
        "guardrails",
        _route_after_guardrails,
        {
            "escalate": "escalation",
            "end": END,
        },
    )
    graph.add_edge("escalation", END)

    return graph.compile()


def run_support_graph(db: Session, user_id: str, message: str) -> dict[str, Any]:
    app = build_support_graph(db)
    trace_id = new_trace_id()
    result = app.invoke(
        {
            "trace_id": trace_id,
            "user_id": user_id,
            "message": message,
            "escalated": False,
            "execution_trace": [],
        }
    )
    output = {
        "trace_id": trace_id,
        "response": result["response"],
        "escalated": result.get("escalated", False),
        "confidence": result.get("confidence", 0.0),
        "route": result.get("route"),
        "domain": result.get("domain"),
        "rag_used": result.get("rag_used", False),
        "tool_used": result.get("tool_used", False),
        "guardrail_reasons": result.get("guardrail_reasons", []),
        "ticket_id": result.get("ticket_id"),
        "tool_name": result.get("tool_name"),
        "source_ids": result.get("source_ids", []),
        "search_query": result.get("search_query"),
        "execution_trace": result.get("execution_trace", []),
    }
    log_chat_event(
        "chat_processed",
        {
            "trace_id": trace_id,
            "user_id": user_id,
            "route": output.get("route"),
            "domain": output.get("domain"),
            "escalated": output.get("escalated"),
            "tool_name": output.get("tool_name"),
            "guardrail_reasons": output.get("guardrail_reasons"),
        },
    )
    return output
