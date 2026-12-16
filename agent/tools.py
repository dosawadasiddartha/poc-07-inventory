"""REST-backed tools and inventory-policy search for the Phase 3 agent."""

import os
from functools import lru_cache
from typing import Any
import httpx
from dotenv import load_dotenv
from langchain_core.tools import tool
from langsmith import traceable

load_dotenv()

PROJECT_NAME = "AI-Readiness-POC-07-P3"
API_BASE_URL = os.getenv("INVENTORY_API_URL", "http://127.0.0.1:8000").rstrip("/")


def _api_get(path: str) -> Any:
    """Fetch JSON from the inventory API, returning network failures as tool data."""
    url = f"{API_BASE_URL.rstrip('/')}/{path.lstrip('/')}"
    try:
        response = httpx.get(url, timeout=10.0)
        response.raise_for_status()
    except (httpx.RequestError, ConnectionError) as error:
        return {"error": f"Could not connect to the inventory API at {url}: {error}"}
    except httpx.HTTPStatusError as error:
        return {
            "error": (
                f"Inventory API returned HTTP {error.response.status_code} "
                f"for {url}: {error.response.text}"
            )
        }
    return response.json()


@tool
@traceable(project_name=PROJECT_NAME)
def get_low_stock_alerts() -> Any:
    """Get products with unresolved low-stock or out-of-stock alerts."""
    return _api_get("/api/v1/stock/low-alerts")


@tool
@traceable(project_name=PROJECT_NAME)
def get_product_stock(product_id: int) -> Any:
    """Get a product's details and current stock level by product ID."""
    return _api_get(f"/api/v1/products/{product_id}")


@tool
@traceable(project_name=PROJECT_NAME)
def get_supplier_catalog(supplier_id: int) -> Any:
    """Get the product catalog associated with a supplier ID."""
    return _api_get(f"/api/v1/suppliers/{supplier_id}/catalog")


@tool
@traceable(project_name=PROJECT_NAME)
def get_dashboard_stats() -> Any:
    """Get inventory, low-stock, purchase-order, and stock-value dashboard totals."""
    return _api_get("/api/v1/dashboard")


@lru_cache(maxsize=1)
def _get_policy_chain() -> Any:
    from rag.rag_chain import build_rag_chain

    return build_rag_chain()


@tool
@traceable(project_name=PROJECT_NAME)
def search_inventory_policy(query: str) -> Any:
    """Search the inventory operations manual for relevant policies and procedures."""
    if not isinstance(query, str) or not query.strip():
        return {"error": "A non-empty policy query is required."}

    from rag.rag_chain import ask_question

    result = ask_question(query, _get_policy_chain())
    return {
        "answer": result["answer"],
        "sources": [
            {
                "source": document.metadata.get("source", "inventory_manual.md"),
                "section": document.metadata.get("section", "Inventory manual"),
                "content": document.page_content,
            }
            for document in result["source_documents"]
        ],
    }


INVENTORY_TOOLS = [
    get_low_stock_alerts,
    get_product_stock,
    get_supplier_catalog,
    get_dashboard_stats,
    search_inventory_policy,
]
