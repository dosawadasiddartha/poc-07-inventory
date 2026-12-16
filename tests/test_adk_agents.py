from types import SimpleNamespace

from adk_agents.ollama_llm import _text_tool_call, to_llm_response


def test_text_tool_call_recovers_json_and_function_styles():
    assert _text_tool_call('{"name": "get_inventory_dashboard", "parameters": {}}') == {
        "name": "get_inventory_dashboard",
        "args": {},
    }
    assert _text_tool_call('transfer_to_agent({"agent_name": "stock_manager"})') == {
        "name": "transfer_to_agent",
        "args": {"agent_name": "stock_manager"},
    }


def test_plain_text_is_not_a_tool_call():
    assert _text_tool_call("Stock is 5 units.") is None


def test_to_llm_response_turns_text_call_into_function_call():
    message = SimpleNamespace(content='{"name": "list_products", "parameters": {}}', tool_calls=None)
    response = to_llm_response(SimpleNamespace(message=message))
    assert response.content.parts[0].function_call.name == "list_products"
