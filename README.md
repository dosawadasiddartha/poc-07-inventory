# POC-07 Inventory Management & Procurement

The application combines the Phase 1 FastAPI inventory API, the Phase 2
inventory-manual RAG assistant, Phase 3 REST-backed LangChain tools, Phase 4
MCP server and Gemini chat interface, and Phase 5 LangGraph product-analysis
workflow.

## Setup

Run these commands from the project root in PowerShell:

```powershell
py -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

Set `GOOGLE_API_KEY` in `.env` for Gemini and `LANGCHAIN_API_KEY` to enable
LangSmith traces. If `.env` already exists, add any missing variables from
`.env.example` rather than replacing it. Preserve the existing `DATABASE_URL`
if you use a non-default database. The sample inventory API URL is
`http://127.0.0.1:8000`.

## Run the application

Start each service in its own PowerShell window:

```powershell
# FastAPI inventory API
python -m uvicorn app.main:app --reload

# MCP server (stdio transport)
python -m mcp_server.mcp_app

# Streamlit Gemini ReAct chat interface
python -m streamlit run mcp_server/chat_interface.py

# Analyze a product already present in the API
python -m multi_agent.graph --product-id 1
```

The MCP tools and multi-agent workflow use the FastAPI service, so start that
service before invoking them. Gemini credentials are required when using the
chat, the multi-agent workflow, or Phase 2 semantic retrieval.

## Tests and coverage

```powershell
python -m pytest -q
python -m pytest --cov=app --cov=rag --cov=agent --cov=mcp_server --cov=multi_agent --cov-report=term-missing
```

Offline tests mock network and model calls. Live Gemini, Chroma embedding, and
LangSmith behavior require valid credentials and network access. Traces are
assigned to `AI-Readiness-POC-07-P2`, `AI-Readiness-POC-07-P3`,
`AI-Readiness-POC-07-P4`, and `AI-Readiness-POC-07-P5` by their respective
instrumented operations.

## Submission checklist

- [x] Phase 1 FastAPI inventory API is retained.
- [x] Phase 2 RAG and Streamlit interfaces are retained.
- [x] Phase 3 provides five REST/RAG tools and its system prompt.
- [x] Phase 4 provides six MCP tools and a Gemini ReAct Streamlit chat.
- [x] Phase 5 provides the typed state, four agents, conditional routing, and
  `analyze_product(product_id)` entry point.
- [x] Environment example and dependency manifest include the later phases.
- [x] Offline tests cover the added tools, MCP operations, and graph workflow.
- [ ] Live Gemini, Chroma, and LangSmith verification with credentials.
