from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from agents.graph import run_support_graph
from db.mysql import get_db, log_chat_interaction
from services.observability import log_chat_event


router = APIRouter()


class ChatRequest(BaseModel):
    user_id: str
    message: str = Field(min_length=1, max_length=4000)


class ChatResponse(BaseModel):
    response: str
    escalated: bool
    metadata: dict[str, object]


@router.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest, db: Session = Depends(get_db)) -> ChatResponse:
    log_chat_event("chat_received", {"user_id": request.user_id, "message_length": len(request.message)})
    result = run_support_graph(db=db, user_id=request.user_id, message=request.message)

    log_chat_interaction(
        db,
        user_id=request.user_id,
        message=request.message,
        response=result["response"],
        escalated=result["escalated"],
    )

    metadata = {
        "trace_id": result["trace_id"],
        "route": result.get("route"),
        "domain": result.get("domain"),
        "confidence": result.get("confidence"),
        "rag_used": result.get("rag_used"),
        "tool_used": result.get("tool_used"),
        "tool_name": result.get("tool_name"),
        "source_ids": result.get("source_ids", []),
        "search_query": result.get("search_query"),
        "guardrail_reasons": result.get("guardrail_reasons", []),
        "ticket_id": result.get("ticket_id"),
        "execution_trace": result.get("execution_trace", []),
    }

    return ChatResponse(response=result["response"], escalated=result["escalated"], metadata=metadata)
