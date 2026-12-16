"""Gemini ReAct chat interface and Streamlit entry point."""

import json
import os
from dataclasses import dataclass, field
from typing import Any, Literal

import httpx
import pandas as pd
from dotenv import load_dotenv
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage
from langchain_core.tools import StructuredTool
from langsmith import traceable

from agent.prompts import INVENTORY_AGENT_SYSTEM_PROMPT
from mcp_server import mcp_app

load_dotenv()

PROJECT_NAME = "AI-Readiness-POC-07-P4"
CHAT_MODEL = "gemini-3.5-flash-lite"
PROVIDERS = ("Gemini", "Ollama")
OLLAMA_DEFAULT_URL = "http://localhost:11434"
OLLAMA_DEFAULT_MODEL = "qwen2.5:7b"
DEFAULT_API_URL = "http://127.0.0.1:8000"

SAMPLE_QUESTIONS = (
    "Show me the inventory dashboard summary.",
    "Which products are low on stock?",
    "List all pending purchase orders.",
    "Show the supplier catalog.",
    "Which products should I reorder first, and why?",
    "Add 25 units of stock to product 1.",
    "Create a purchase order to restock the lowest-stock product.",
    "Find low-stock products and raise a purchase order for the worst one.",
)


@dataclass
class ChatSession:
    """Keep a validated conversation history and expose LangChain messages."""

    messages: list[dict[str, str]] = field(default_factory=list)

    def add_message(self, role: Literal["human", "assistant"], content: str) -> None:
        if role not in ("human", "assistant"):
            raise ValueError("role must be 'human' or 'assistant'")
        if not content.strip():
            raise ValueError("message content must not be empty")
        self.messages.append({"role": role, "content": content})

    def get_history_for_llm(self) -> list[BaseMessage]:
        message_types = {"human": HumanMessage, "assistant": AIMessage}
        return [
            message_types[message["role"]](content=message["content"])
            for message in self.messages
        ]


def _langchain_tools() -> list[StructuredTool]:
    functions = (
        mcp_app.update_stock,
        mcp_app.create_purchase_order,
        mcp_app.get_low_stock_products,
        mcp_app.get_supplier_catalog,
        mcp_app.get_purchase_orders,
        mcp_app.get_inventory_dashboard,
    )
    return [StructuredTool.from_function(function) for function in functions]


def list_ollama_models(base_url: str, timeout: float = 3.0) -> list[str]:
    """Return the model names installed on an Ollama server."""
    response = httpx.get(f"{base_url.rstrip('/')}/api/tags", timeout=timeout)
    response.raise_for_status()
    return [model["name"] for model in response.json().get("models", [])]


def get_service_status(ollama_url: str = OLLAMA_DEFAULT_URL) -> list[tuple[str, bool, str]]:
    """Report whether each API or service the chat relies on is configured/reachable."""
    api_url = os.getenv("INVENTORY_API_URL", DEFAULT_API_URL).rstrip("/")
    statuses = []
    try:
        httpx.get(f"{api_url}/openapi.json", timeout=3.0).raise_for_status()
        statuses.append(("Inventory API", True, api_url))
    except httpx.HTTPError as error:
        statuses.append(("Inventory API", False, f"{api_url} unreachable ({type(error).__name__})"))
    try:
        models = list_ollama_models(ollama_url)
        statuses.append(("Ollama", True, f"{len(models)} model(s) at {ollama_url}"))
    except (httpx.HTTPError, ValueError, KeyError) as error:
        statuses.append(("Ollama", False, f"{ollama_url} unreachable ({type(error).__name__})"))
    return statuses


def build_chat_executor(
    *,
    llm: Any = None,
    tools: list[Any] | None = None,
    provider: str = "Gemini",
    ollama_model: str = OLLAMA_DEFAULT_MODEL,
    ollama_base_url: str = OLLAMA_DEFAULT_URL,
) -> Any:
    """Build the LangGraph ReAct executor (Gemini or Ollama) with all MCP operations."""
    from langgraph.prebuilt import create_react_agent

    if provider not in PROVIDERS:
        raise ValueError(f"provider must be one of {PROVIDERS}")

    if llm is None and provider == "Ollama":
        from langchain_ollama import ChatOllama

        llm = ChatOllama(model=ollama_model, base_url=ollama_base_url, temperature=0)
    elif llm is None:
        from langchain_google_genai import ChatGoogleGenerativeAI

        if not os.getenv("GOOGLE_API_KEY"):
            raise RuntimeError("GOOGLE_API_KEY is required to start the inventory chat.")
        llm = ChatGoogleGenerativeAI(model=CHAT_MODEL, temperature=0, transport="rest")

    return create_react_agent(
        llm,
        tools if tools is not None else _langchain_tools(),
        prompt=INVENTORY_AGENT_SYSTEM_PROMPT,
    )


@traceable(project_name=PROJECT_NAME)
def _invoke_chat_executor(executor: Any, history: list[BaseMessage]) -> dict[str, Any]:
    return executor.invoke({"messages": history})


def _assistant_reply(result: dict[str, Any]) -> str:
    messages = result.get("messages", [])
    for message in reversed(messages):
        if isinstance(message, AIMessage) and message.text:
            return message.text
    raise RuntimeError("The chat agent completed without returning an assistant message.")


_STEP_ICONS = {"handoff": "🔀", "tool_call": "🛠️", "tool_result": "📦", "error": "⚠️"}
_AGENT_COLORS = {
    "inventory_coordinator": "🔵",
    "stock_manager": "🟢",
    "procurement_agent": "🟡",
    "inventory_analyst": "🟣",
}


def _format_json_as_table(data: Any) -> None:
    """Display JSON data as formatted table or list in Streamlit."""
    import streamlit as st

    if isinstance(data, dict):
        if "result" in data and isinstance(data["result"], list):
            data = data["result"]
        elif "error" in data:
            st.error(data["error"])
            return
        elif len(data) == 1 and isinstance(list(data.values())[0], (list, dict)):
            data = list(data.values())[0]
        else:
            st.json(data)
            return

    if isinstance(data, list):
        if not data:
            st.info("No results found.")
            return
        if isinstance(data[0], dict):
            try:
                df = pd.DataFrame(data)
                st.dataframe(df, use_container_width=True)
            except Exception:
                st.json(data)
        else:
            st.markdown("- " + "\n- ".join(str(item) for item in data))
    else:
        st.json(data)


def _render_trace(st: Any, trace: dict[str, Any] | None) -> None:
    if not trace or not trace["steps"]:
        return
    with st.expander(f"🤖 Agent activity ({', '.join(trace['agents'])})"):
        for agent, kind, detail in trace["steps"]:
            icon = _STEP_ICONS.get(kind, "•")
            color = _AGENT_COLORS.get(agent, "⚪")
            st.markdown(f"{color} {icon} **{agent}** · {kind}")
            if kind == "tool_result":
                try:
                    result_data = json.loads(detail)
                    _format_json_as_table(result_data)
                except (json.JSONDecodeError, ValueError):
                    st.code(detail[:600])
            else:
                st.code(detail[:600], language="json")


def _get_adk_runner(st: Any, provider: str, ollama_model: str, ollama_url: str) -> Any:
    """Build (and cache per provider/model) the ADK multi-agent runner."""
    from adk_agents.agents import build_inventory_team, build_model, route_request
    from adk_agents.runner import InventoryAgentRunner

    key = (provider, ollama_model, ollama_url)
    if st.session_state.get("adk_runner_key") != key:
        model = build_model(provider, ollama_model=ollama_model, ollama_base_url=ollama_url)
        st.session_state.adk_runner = InventoryAgentRunner(
            build_inventory_team(model), router=route_request
        )
        st.session_state.adk_runner_key = key
    return st.session_state.adk_runner


def _render_dashboard(st: Any) -> None:
    try:
        data = httpx.get(f"{os.getenv('INVENTORY_API_URL', DEFAULT_API_URL)}/api/v1/dashboard", timeout=3).json()
    except (httpx.HTTPError, ValueError):
        st.caption("Dashboard unavailable (is the API running?)")
        return
    st.metric("Products", data["total_products"])
    st.metric("Low stock", data["low_stock_count"])
    st.metric("Open POs", data["open_po_count"])
    st.metric("Stock value", f"${data['total_stock_value']:,.2f}")


def main() -> None:
    import streamlit as st

    st.set_page_config(page_title="Inventory Management System", page_icon="📦")
    st.title("Inventory Management System")
    st.caption("Ask about stock, suppliers, purchase orders, and inventory policy.")

    if "inventory_chat_session" not in st.session_state:
        st.session_state.inventory_chat_session = ChatSession()
    session: ChatSession = st.session_state.inventory_chat_session

    with st.sidebar:
        st.header("⚙️ Ollama Model")
        provider = "Ollama"
        ollama_url = st.text_input("Ollama URL", value=OLLAMA_DEFAULT_URL)
        try:
            installed = list_ollama_models(ollama_url)
        except (httpx.HTTPError, ValueError, KeyError):
            installed = []
        if installed:
            ollama_model = st.selectbox("Ollama model", installed)
        else:
            ollama_model = st.text_input("Ollama model", value=OLLAMA_DEFAULT_MODEL)
            st.caption("No models found. Run `ollama pull qwen2.5:7b` (or another tool-calling model).")

        st.header("🔌 APIs & services")
        for label, ok, detail in get_service_status(ollama_url):
            st.markdown(f"{'🟢' if ok else '🔴'} **{label}** — {detail}")

        st.header("💡 Sample questions")
        for index, question in enumerate(SAMPLE_QUESTIONS):
            if st.button(question, key=f"sample_{index}", use_container_width=True):
                st.session_state.pending_prompt = question

        st.header("🤖 Agent team")
        from adk_agents.agents import AGENT_ROLES

        for name, role in AGENT_ROLES.items():
            st.markdown(f"**{name}** — {role}")

        st.header("📊 Live database")
        _render_dashboard(st)

        if st.button("🗑️ Clear chat", use_container_width=True):
            session.messages.clear()
            st.session_state.pop("adk_runner_key", None)
            st.rerun()

    for message in session.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])
            _render_trace(st, message.get("trace"))

    prompt = st.chat_input("Ask an inventory question") or st.session_state.pop(
        "pending_prompt", None
    )
    if prompt:
        session.add_message("human", prompt)
        with st.chat_message("human"):
            st.markdown(prompt)
        
        status_placeholder = st.empty()
        agent_placeholder = st.empty()
        
        try:
            runner = _get_adk_runner(st, provider, ollama_model, ollama_url)
            
            status_placeholder.info("⏳ Starting agent coordinator...")
            agent_placeholder.markdown("**Current Agent:** 🔵 inventory_coordinator")
            
            result = runner.ask(prompt)
            
            status_placeholder.success("✅ Agents completed successfully!")
            agent_placeholder.empty()
        except Exception as error:
            session.messages.pop()
            status_placeholder.empty()
            agent_placeholder.empty()
            st.error(f"The inventory assistant could not complete the request: {error}")
        else:
            trace = {
                "agents": result.agents_used,
                "steps": [(s.agent, s.kind, s.detail) for s in result.steps],
            }
            session.add_message("assistant", result.reply)
            session.messages[-1]["trace"] = trace
            with st.chat_message("assistant"):
                st.markdown(result.reply)
                _render_trace(st, trace)
            st.rerun()


if __name__ == "__main__":
    os.environ.setdefault("LANGCHAIN_PROJECT", PROJECT_NAME)
    main()
