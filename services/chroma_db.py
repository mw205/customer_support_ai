from functools import lru_cache

from langchain.schema import Document
from langchain_chroma import Chroma

from config import get_settings
from data.seed_documents import SEED_DOCUMENTS
from services.llm import get_embeddings


def _to_document(item: dict) -> Document:
    content = f"Q: {item['question']}\nA: {item['answer']}"
    return Document(page_content=content, metadata={"id": item["id"], "type": item["type"]})


@lru_cache(maxsize=1)
def get_vectorstore() -> Chroma:
    settings = get_settings()
    return Chroma(
        collection_name=settings.chroma_collection,
        persist_directory=settings.chroma_dir,
        embedding_function=get_embeddings(),
    )


def seed_knowledge_base() -> None:
    vectorstore = get_vectorstore()
    existing = vectorstore.get(include=["metadatas"])
    existing_ids = {metadata["id"] for metadata in existing.get("metadatas", []) if metadata and "id" in metadata}
    desired_ids = {item["id"] for item in SEED_DOCUMENTS}
    stale_ids = sorted(existing_ids - desired_ids)

    if stale_ids:
        vectorstore.delete(ids=stale_ids)

    documents = [_to_document(item) for item in SEED_DOCUMENTS if item["id"] not in existing_ids]
    if documents:
        vectorstore.add_documents(documents)


def get_retriever(search_k: int = 3):
    return get_vectorstore().as_retriever(search_kwargs={"k": search_k})
