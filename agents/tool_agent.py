import re
from typing import Any

from langchain.tools import StructuredTool
from langchain_core.messages import AIMessage
from langchain_core.prompts import ChatPromptTemplate
from sqlalchemy.orm import Session

from db.mysql import create_ticket as persist_ticket
from db.mysql import get_order_by_order_id
from services.history import format_chat_history
from services.llm import get_chat_model


def get_order_status(order_id: str, db: Session) -> str:
    """Return the current order status and estimated delivery for an order ID."""
    order = get_order_by_order_id(db, order_id)
    if not order:
        return "Order not found in the order registry."
    return f"{order.status} Estimated delivery: {order.estimated_delivery}."


def build_tools(db: Session):
    def get_order_status_tool(order_id: str) -> str:
        """Look up the status of an order using its order ID."""
        return get_order_status(order_id, db)

    def create_ticket(user_id: str, message: str) -> str:
        """Create a human-support ticket for a user message."""
        ticket = create_ticket_record(db, user_id=user_id, message=message)
        return f"Ticket #{ticket.id} has been created and marked as open."

    return [
        StructuredTool.from_function(get_order_status_tool, name="get_order_status"),
        StructuredTool.from_function(create_ticket),
    ]


def create_ticket_record(db: Session, user_id: str, message: str):
    return persist_ticket(db, user_id=user_id, message=message, status="open")


def _extract_order_id(message: str) -> str | None:
    match = re.search(r"(ORD-\d+)", message, re.IGNORECASE)
    return match.group(1).upper() if match else None


TOOL_PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "You are a customer support action agent. Use tools for operational actions. "
            "For order status, call get_order_status. For escalation or issue reporting, call create_ticket. "
            "Do not invent tool outputs.",
        ),
        (
            "human",
            "Conversation history:\n{history}\n\nDomain: {domain}\nUser ID: {user_id}\nLatest message:\n{message}",
        ),
    ]
)


def _fallback_action(
    message: str, user_id: str, domain: str, tools: dict[str, StructuredTool]
) -> dict[str, Any]:
    if domain == "order":
        order_id = _extract_order_id(message)
        if not order_id:
            return {
                "response": "Please share your order ID in the format ORD-1001 so I can check the status.",
                "confidence": 0.45,
                "tool_used": False,
                "rag_used": False,
            }

        status = tools["get_order_status"].invoke({"order_id": order_id})
        return {
            "response": f"Order {order_id}: {status}",
            "confidence": 0.92 if "not found" not in status.lower() else 0.55,
            "tool_used": True,
            "rag_used": False,
            "tool_name": "get_order_status",
        }

    ticket_message = tools["create_ticket"].invoke(
        {"user_id": user_id, "message": message}
    )
    return {
        "response": ticket_message,
        "confidence": 0.93,
        "tool_used": True,
        "rag_used": False,
        "tool_name": "create_ticket",
    }


def _run_llm_tool_flow(
    message: str,
    user_id: str,
    domain: str,
    history: list[dict[str, str]],
    tools: dict[str, StructuredTool],
) -> dict[str, Any]:
    history_text = format_chat_history(history)
    llm = get_chat_model().bind_tools(list(tools.values()), tool_choice="auto")
    prompt = TOOL_PROMPT.invoke(
        {
            "history": history_text,
            "domain": domain,
            "user_id": user_id,
            "message": message,
        }
    )
    llm_response = llm.invoke(prompt)

    if not isinstance(llm_response, AIMessage) or not llm_response.tool_calls:
        return _fallback_action(message, user_id, domain, tools)

    tool_call = llm_response.tool_calls[0]
    tool_name = tool_call["name"]
    tool_args = tool_call.get("args", {})
    tool_result = tools[tool_name].invoke(tool_args)

    if tool_name == "get_order_status":
        order_id = str(tool_args.get("order_id", "")).upper()
        return {
            "response": f"Order {order_id}: {tool_result}",
            "confidence": 0.92 if "not found" not in str(tool_result).lower() else 0.55,
            "tool_used": True,
            "rag_used": False,
            "tool_name": tool_name,
        }

    return {
        "response": str(tool_result),
        "confidence": 0.93,
        "tool_used": True,
        "rag_used": False,
        "tool_name": tool_name,
    }


def handle_action(
    message: str,
    user_id: str,
    domain: str,
    db: Session,
    history: list[dict[str, str]] | None = None,
) -> dict[str, Any]:
    tools = {tool.name: tool for tool in build_tools(db)}
    history = history or []

    try:
        return _run_llm_tool_flow(message, user_id, domain, history, tools)
    except Exception:
        return _fallback_action(message, user_id, domain, tools)
