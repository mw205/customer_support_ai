# Customer Support AI

Production-oriented backend foundation for a customer support AI system built with FastAPI, LangGraph, LangChain, ChromaDB, MySQL, and n8n escalation hooks.

## Architecture

```text
project/
├── main.py
├── config.py
├── requirements.txt
├── data/
│   └── seed_documents.py
├── agents/
│   ├── graph.py
│   ├── router.py
│   ├── rag_agent.py
│   ├── tool_agent.py
│   └── escalation.py
├── services/
│   ├── chroma_db.py
│   ├── guardrails.py
│   ├── history.py
│   ├── llm.py
│   └── n8n_webhook.py
├── db/
│   ├── mysql.py
│   └── models.py
└── api/
    └── chat.py
```

Module responsibilities:

- `agents/` contains LangGraph nodes and orchestration.
- `services/` contains shared AI, vector, webhook, and guardrail logic.
- `db/` owns SQLAlchemy models and persistence helpers.
- `api/` exposes the FastAPI HTTP surface.
- `services/observability.py` provides trace IDs and structured backend logging.

## Run locally

1. Create and activate a virtual environment.
2. Install dependencies:

```bash
pip install -r requirements.txt
```

3. Copy `.env.example` to `.env` and fill in your values.
4. Create the MySQL database configured in `.env`.
5. Start the API:

```bash
uvicorn main:app --reload
```

6. Open `http://localhost:8000/` in the browser. The frontend is served by FastAPI.

## Notes

- `POST /chat` accepts `user_id` and `message`.
- `GET /` serves the chat frontend built with HTML, Tailwind CSS, and vanilla JavaScript.
- If a `user_id` does not exist yet, the backend creates a placeholder user email as `<user_id>@example.com`.
- The backend now seeds demo users and demo orders into MySQL on startup for local development.
- If `OPENAI_API_KEY` is missing, routing falls back to heuristics and Chroma uses local hash embeddings so the backend can still run in demo mode.
- Chroma startup seeding removes stale documents, so the local vector store stays aligned with `data/seed_documents.py`.
- `POST /chat` now returns a `metadata` object with routing, tool, retrieval, guardrail, and execution-trace details for debugging.
