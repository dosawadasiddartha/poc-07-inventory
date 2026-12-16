"""Offline tests for MCP inventory tools and the Gemini chat session."""

from types import SimpleNamespace

import httpx
import pytest

from mcp_server import chat_interface, mcp_app


@pytest.mark.parametrize(
    ("function", "arguments", "method", "expected_path"),
    [
        (mcp_app.update_stock, {"product_id": 3, "movement_type": "sale", "quantity": -2}, "PATCH", "/api/v1/products/3/stock"),
        (mcp_app.create_purchase_order, {"supplier_id": 2, "order_date": "2026-03-01", "items": []}, "POST", "/api/v1/orders"),
        (mcp_app.get_low_stock_products, {}, "GET", "/api/v1/stock/low-alerts"),
        (mcp_app.get_supplier_catalog, {"supplier_id": 2}, "GET", "/api/v1/suppliers/2/catalog"),
        (mcp_app.get_purchase_orders, {}, "GET", "/api/v1/orders"),
        (mcp_app.get_inventory_dashboard, {}, "GET", "/api/v1/dashboard"),
    ],
)
def test_mcp_tools_call_inventory_api(monkeypatch, function, arguments, method, expected_path):
    calls = []

    def fake_request(actual_method, url, json, timeout):
        calls.append((actual_method, url, json))
        return SimpleNamespace(raise_for_status=lambda: None, json=lambda: {"ok": True})

    monkeypatch.setattr(mcp_app.httpx, "request", fake_request)
    result = function(**arguments)
    assert result == {"ok": True}
    actual_method, url, _ = calls[0]
    assert actual_method == method
    assert url.endswith(expected_path)


@pytest.mark.parametrize(
    "function,arguments",
    [
        (mcp_app.update_stock, {"product_id": 3, "movement_type": "sale", "quantity": -2}),
        (mcp_app.create_purchase_order, {"supplier_id": 2, "order_date": "2026-03-01", "items": []}),
        (mcp_app.get_low_stock_products, {}),
        (mcp_app.get_supplier_catalog, {"supplier_id": 2}),
        (mcp_app.get_purchase_orders, {}),
        (mcp_app.get_inventory_dashboard, {}),
    ],
)
def test_mcp_tools_return_connection_errors(monkeypatch, function, arguments):
    def fail(method, url, json, timeout):
        raise httpx.ConnectError("offline", request=httpx.Request(method, url))

    monkeypatch.setattr(mcp_app.httpx, "request", fail)
    result = function(**arguments)
    assert set(result) == {"error"}
    assert "Could not connect" in result["error"]


def test_mcp_tools_report_http_errors(monkeypatch):
    response = httpx.Response(503, request=httpx.Request("GET", "http://inventory"))

    def fail(method, url, json, timeout):
        raise httpx.HTTPStatusError("unavailable", request=response.request, response=response)

    monkeypatch.setattr(mcp_app.httpx, "request", fail)
    assert "HTTP 503" in mcp_app.get_inventory_dashboard()["error"]


def test_purchase_order_status_query_is_encoded(monkeypatch):
    urls = []
    monkeypatch.setattr(
        mcp_app.httpx,
        "request",
        lambda method, url, json, timeout: (
            urls.append(url)
            or SimpleNamespace(raise_for_status=lambda: None, json=lambda: [])
        ),
    )
    mcp_app.get_purchase_orders(status="awaiting approval")
    assert urls[0].endswith("/api/v1/orders?status=awaiting+approval")


def test_chat_session_adds_messages_and_converts_history():
    session = chat_interface.ChatSession()
    session.add_message("human", "What is low stock?")
    session.add_message("assistant", "I will check current alerts.")
    history = session.get_history_for_llm()
    assert [message.type for message in history] == ["human", "ai"]
    assert [message.content for message in history] == [
        "What is low stock?",
        "I will check current alerts.",
    ]


def test_chat_session_starts_with_empty_history():
    assert chat_interface.ChatSession().get_history_for_llm() == []


@pytest.mark.parametrize(
    ("role", "content", "message"),
    [
        ("system", "text", "role must"),
        ("human", "", "content must"),
        ("assistant", "  ", "content must"),
    ],
)
def test_chat_session_rejects_invalid_messages(role, content, message):
    with pytest.raises(ValueError, match=message):
        chat_interface.ChatSession().add_message(role, content)


def test_mcp_server_exposes_all_six_tool_functions():
    functions = (
        mcp_app.update_stock,
        mcp_app.create_purchase_order,
        mcp_app.get_low_stock_products,
        mcp_app.get_supplier_catalog,
        mcp_app.get_purchase_orders,
        mcp_app.get_inventory_dashboard,
    )
    assert len(functions) == 6
    assert all(callable(function) for function in functions)


def test_chat_executor_requires_google_api_key(monkeypatch):
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    with pytest.raises(RuntimeError, match="GOOGLE_API_KEY"):
        chat_interface.build_chat_executor()


def test_chat_tools_are_registered_as_langchain_tools():
    assert [tool.name for tool in chat_interface._langchain_tools()] == [
        "update_stock",
        "create_purchase_order",
        "get_low_stock_products",
        "get_supplier_catalog",
        "get_purchase_orders",
        "get_inventory_dashboard",
    ]


def test_chat_reply_requires_an_assistant_message():
    with pytest.raises(RuntimeError, match="without returning"):
        chat_interface._assistant_reply({"messages": []})


def test_chat_reply_uses_last_assistant_message():
    from langchain_core.messages import AIMessage, HumanMessage

    result = {"messages": [AIMessage(content="Earlier"), HumanMessage(content="Tool"), AIMessage(content="Final")]}
    assert chat_interface._assistant_reply(result) == "Final"


def test_chat_executor_invokes_with_message_history():
    calls = []

    class Executor:
        def invoke(self, inputs):
            calls.append(inputs)
            return {"messages": []}

    history = chat_interface.ChatSession()
    history.add_message("human", "Show the dashboard")
    chat_interface._invoke_chat_executor(Executor(), history.get_history_for_llm())
    assert len(calls[0]["messages"]) == 1
