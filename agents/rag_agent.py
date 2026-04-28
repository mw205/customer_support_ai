from langchain_core.prompts import ChatPromptTemplate
from pydantic import BaseModel, Field

from services.chroma_db import get_retriever
from services.history import format_chat_history
from services.llm import get_chat_model


class GroundedAnswer(BaseModel):
    answer: str
    confidence: float = Field(ge=0.0, le=1.0)


class SearchQuery(BaseModel):
    search_query: str


QUERY_PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "Rewrite the latest customer support message into a concise semantic search query. "
            "Preserve policy terms, order details, and the original language.",
        ),
        ("human", "Conversation history:\n{history}\n\nLatest message:\n{message}"),
    ]
)


ANSWER_PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "You are a customer support knowledge assistant. Answer only from the provided context. "
            "Support English only. Avoid speculation and keep confidence low when context is weak.",
        ),
        (
            "human",
            "Conversation history:\n{history}\n\nCustomer message:\n{message}\n\nContext:\n{context}",
        ),
    ]
)


def _rewrite_query(message: str, history_text: str) -> str:
    try:
        llm = get_chat_model()
        query_chain = QUERY_PROMPT | llm.with_structured_output(SearchQuery)
        result = query_chain.invoke({"history": history_text, "message": message})
        return result.search_query
    except Exception:
        return message


def answer_with_rag(message: str, history: list[dict[str, str]] | None = None) -> dict:
    history_text = format_chat_history(history or [])
    search_query = _rewrite_query(message, history_text)
    documents = get_retriever().invoke(search_query)
    context = "\n\n".join(doc.page_content for doc in documents)
    source_types = [doc.metadata.get("type", "faq") for doc in documents]
    source_ids = [doc.metadata.get("id", "unknown") for doc in documents]
    fallback_answer = documents[0].page_content.split("A:", maxsplit=1)[-1].strip() if documents else ""

    try:
        llm = get_chat_model()
        answer_chain = ANSWER_PROMPT | llm.with_structured_output(GroundedAnswer)
        result = answer_chain.invoke({"history": history_text, "message": message, "context": context})
        answer = result.answer
        confidence = result.confidence
    except Exception:
        answer = fallback_answer or "I could not find a grounded answer in the knowledge base."
        confidence = 0.72 if fallback_answer else 0.35

    if source_ids:
        answer = f"{answer}\n\nSources: {', '.join(source_ids)}"

    return {
        "response": answer,
        "confidence": confidence,
        "rag_used": True,
        "tool_used": False,
        "sources": source_types,
        "source_ids": source_ids,
        "search_query": search_query,
    }
