# Phase 2 — Inventory RAG Assistant

## Setup

From the project root, install the dependencies and add the keys from `.env.example` to your existing `.env` (or copy it if no `.env` exists). Preserve existing Phase 1 settings such as `DATABASE_URL`. Add your Google AI Studio key as `GOOGLE_API_KEY`. For LangSmith traces, also add `LANGCHAIN_API_KEY` and set `LANGCHAIN_TRACING_V2=true`.

```powershell
.\venv\Scripts\python.exe -m pip install -r requirements.txt
streamlit run rag\streamlit_app.py
```

The first run embeds the inventory manual and persists the `inventory_manual` Chroma collection in `chroma_db\`. The loader uses stable, replaceable chunk IDs and refreshes the collection when the manual changes. It fails explicitly if the manual yields fewer than 20 chunks or the Google API key is missing.

To re-embed the manual after changing it:

```powershell
.\venv\Scripts\python.exe -c "from rag.rag_chain import ingest_inventory_manual; _, count = ingest_inventory_manual(force=True); print(f'Indexed {count} chunks')"
```

## Validation and submission checklist

Run the offline Phase 2 checks (no API key or network required):

```powershell
.\venv\Scripts\python.exe -m pytest tests\test_phase2.py -q
```

The tests verify 20 required manual facts and the section count. Live Gemini answers, creation of a populated Chroma collection, and LangSmith traces require credentials and a network connection; the collection is created on first app run. LangSmith uses the project name `AI-Readiness-POC-07-P2`.

- [x] `rag/inventory_manual.md` contains all 15 sections.
- [x] Chroma ingestion targets the `inventory_manual` collection and enforces at least 20 chunks.
- [x] SKU format and categories are in the manual and covered by tests.
- [x] Reorder-point rules and examples are in the manual and covered by tests.
- [x] Purchase-order lifecycle is in the manual and covered by tests.
- [x] Streamlit Q&A UI and source display are implemented.
- [x] LangSmith tracing is enabled for `ask_question` when configured.
- [x] 20 offline Phase 2 test cases are provided.
- [ ] Live Chroma indexing, Gemini Q&A, and LangSmith trace verification: run with the credentials described above.
