"""Offline tests for the Phase 3 inventory tools and policy search."""

from types import SimpleNamespace

import httpx
import pytest

from agent import tools


def test_api_get_returns_json(monkeypatch):
    monkeypatch.setattr(
        tools.httpx,
        "get",
        lambda url, timeout: SimpleNamespace(
            raise_for_status=lambda: None,
            json=lambda: {"total_products": 2},
        ),
    )
    assert tools._api_get("/api/v1/dashboard") == {"total_products": 2}


@pytest.mark.parametrize("use_builtin_error", [False, True])
def test_api_get_connection_error_has_error_shape(monkeypatch, use_builtin_error):
    def fail(url, timeout):
        if use_builtin_error:
            raise ConnectionError("offline")
        raise httpx.ConnectError("offline", request=httpx.Request("GET", url))

    monkeypatch.setattr(tools.httpx, "get", fail)
    result = tools._api_get("/api/v1/dashboard")
    assert set(result) == {"error"}
    assert "Could not connect" in result["error"]


@pytest.mark.parametrize("error_type", [httpx.ConnectError, httpx.ConnectTimeout])
def test_api_get_handles_connection_failures(monkeypatch, error_type):
    def fail(url, timeout):
        raise error_type("offline", request=httpx.Request("GET", url))

    monkeypatch.setattr(tools.httpx, "get", fail)
    assert "error" in tools._api_get("/api/v1/products")


def test_api_get_reports_http_status(monkeypatch):
    response = httpx.Response(404, request=httpx.Request("GET", "http://inventory/missing"))

    def fail(url, timeout):
        raise httpx.HTTPStatusError("not found", request=response.request, response=response)

    monkeypatch.setattr(tools.httpx, "get", fail)
    assert "HTTP 404" in tools._api_get("/missing")["error"]


@pytest.mark.parametrize(
    ("function", "arguments", "expected_path"),
    [
        (tools.get_low_stock_alerts, {}, "/api/v1/stock/low-alerts"),
        (tools.get_product_stock, {"product_id": 8}, "/api/v1/products/8"),
        (tools.get_supplier_catalog, {"supplier_id": 4}, "/api/v1/suppliers/4/catalog"),
        (tools.get_dashboard_stats, {}, "/api/v1/dashboard"),
    ],
)
def test_rest_tools_call_their_api_route(monkeypatch, function, arguments, expected_path):
    calls = []

    def fake_get(path):
        calls.append(path)
        return []

    monkeypatch.setattr(tools, "_api_get", fake_get)
    assert function.invoke(arguments) == []
    assert calls == [expected_path]


@pytest.mark.parametrize("payload", [[], [{"id": 1}], {}])
def test_api_get_preserves_json_payload_shape(monkeypatch, payload):
    monkeypatch.setattr(
        tools.httpx,
        "get",
        lambda url, timeout: SimpleNamespace(
            raise_for_status=lambda: None,
            json=lambda: payload,
        ),
    )
    assert tools._api_get("/api/v1/data") == payload


@pytest.mark.parametrize("query", ["", "  "])
def test_policy_search_rejects_empty_or_invalid_queries(query):
    assert tools.search_inventory_policy.invoke({"query": query}) == {
        "error": "A non-empty policy query is required."
    }


def test_policy_search_rejects_none_before_search():
    assert tools.search_inventory_policy.func(None) == {
        "error": "A non-empty policy query is required."
    }


def test_policy_search_returns_answer_and_sources(monkeypatch):
    source = SimpleNamespace(
        metadata={"source": "inventory_manual.md", "section": "Stock Levels"},
        page_content="Use demand and lead time.",
    )
    monkeypatch.setattr(tools, "_get_policy_chain", lambda: object())
    monkeypatch.setattr(
        "rag.rag_chain.ask_question",
        lambda query, chain: {
            "answer": "Use the documented reorder formula.",
            "source_documents": [source],
        },
    )
    assert tools.search_inventory_policy.invoke({"query": "reorder point"}) == {
        "answer": "Use the documented reorder formula.",
        "sources": [
            {
                "source": "inventory_manual.md",
                "section": "Stock Levels",
                "content": "Use demand and lead time.",
            }
        ],
    }


def test_policy_search_does_not_hide_rag_failures(monkeypatch):
    monkeypatch.setattr(tools, "_get_policy_chain", lambda: object())

    def fail(query, chain):
        raise RuntimeError("RAG index unavailable")

    monkeypatch.setattr("rag.rag_chain.ask_question", fail)
    with pytest.raises(RuntimeError, match="RAG index unavailable"):
        tools.search_inventory_policy.invoke({"query": "reorder policy"})


def test_api_get_does_not_hide_invalid_json(monkeypatch):
    def invalid_json():
        raise ValueError("invalid JSON")

    monkeypatch.setattr(
        tools.httpx,
        "get",
        lambda url, timeout: SimpleNamespace(
            raise_for_status=lambda: None,
            json=invalid_json,
        ),
    )
    with pytest.raises(ValueError, match="invalid JSON"):
        tools._api_get("/api/v1/dashboard")


def test_api_get_uses_configured_base_url(monkeypatch):
    monkeypatch.setattr(tools, "API_BASE_URL", "http://inventory.local/")
    urls = []
    monkeypatch.setattr(
        tools.httpx,
        "get",
        lambda url, timeout: (
            urls.append(url)
            or SimpleNamespace(raise_for_status=lambda: None, json=lambda: [])
        ),
    )
    tools._api_get("api/v1/products")
    assert urls == ["http://inventory.local/api/v1/products"]
