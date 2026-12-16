"""Run the ADK agent team and record what each agent did."""

import asyncio
import json
import uuid
from dataclasses import dataclass, field
from typing import Any

from google.adk.agents import BaseAgent
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

APP_NAME = "inventory_assistant"
USER_ID = "inventory_user"


@dataclass
class AgentStep:
    """One visible action: a handoff, a tool call/result, a message or an error."""

    agent: str
    kind: str
    detail: str


@dataclass
class AgentRunResult:
    reply: str
    steps: list[AgentStep] = field(default_factory=list)

    @property
    def agents_used(self) -> list[str]:
        ordered: list[str] = []
        for step in self.steps:
            if step.agent not in ordered:
                ordered.append(step.agent)
        return ordered


def _short(value: Any, limit: int = 400) -> str:
    text = value if isinstance(value, str) else json.dumps(value, default=str)
    return text if len(text) <= limit else text[:limit] + "…"


def _steps_from_event(event: Any) -> list[AgentStep]:
    steps: list[AgentStep] = []
    if event.error_message:
        steps.append(AgentStep(event.author, "error", event.error_message))
    for call in event.get_function_calls():
        if call.name == "transfer_to_agent":
            steps.append(AgentStep(event.author, "handoff", f"→ {(call.args or {}).get('agent_name')}"))
        else:
            steps.append(AgentStep(event.author, "tool_call", f"{call.name}({_short(call.args or {})})"))
    for response in event.get_function_responses():
        if response.name != "transfer_to_agent":
            steps.append(AgentStep(event.author, "tool_result", f"{response.name} → {_short(response.response)}"))
    return steps


def _final_text(event: Any) -> str:
    parts = event.content.parts if event.content and event.content.parts else []
    return "".join(part.text for part in parts if part.text and not part.thought).strip()


READ_ONLY_TOOLS = {
    "list_products",
    "get_product",
    "get_low_stock_products",
    "get_inventory_dashboard",
    "get_supplier_catalog",
    "list_purchase_orders",
    "list_suppliers",
}
_NOISY_KEYS = {"created_at", "last_updated", "quantity_reserved", "supplier", "unit_of_measure"}


def _flatten(row: dict[str, Any]) -> dict[str, Any]:
    flat: dict[str, Any] = {}
    for key, value in row.items():
        if isinstance(value, dict):
            for inner_key, inner in value.items():
                if inner_key not in _NOISY_KEYS and inner_key not in ("id", "product_id"):
                    flat[inner_key] = inner
        elif isinstance(value, list):
            flat[key] = f"{len(value)} item(s)"
        elif key not in _NOISY_KEYS:
            flat[key] = value
    return flat


def to_markdown_table(data: Any) -> str:
    """Render a tool result (list of rows or a single record) as a markdown table."""
    if isinstance(data, dict) and isinstance(data.get("result"), list):
        data = data["result"]
    if isinstance(data, dict) and "error" in data:
        return f"⚠️ {data['error']}"
    if isinstance(data, list):
        rows = [_flatten(row) for row in data if isinstance(row, dict)]
        if not rows:
            return "No records found."
        columns = list(dict.fromkeys(key for row in rows for key in row))
        header = "| " + " | ".join(columns) + " |"
        divider = "|" + "---|" * len(columns)
        body = [
            "| " + " | ".join("" if row.get(c) is None else str(row.get(c)) for c in columns) + " |"
            for row in rows
        ]
        return "\n".join([header, divider, *body])
    if isinstance(data, dict):
        record = _flatten(data)
        lines = ["| Field | Value |", "|---|---|"]
        lines += [f"| {key.replace('_', ' ').title()} | {value} |" for key, value in record.items()]
        return "\n".join(lines)
    return str(data)


def _direct_table(event: Any) -> str:
    for response in event.get_function_responses():
        if response.name in READ_ONLY_TOOLS:
            return to_markdown_table(response.response)
    return ""


class InventoryAgentRunner:
    """Keep one conversation (session) with the agent team across turns."""

    def __init__(self, root_agent: BaseAgent, router: Any = None) -> None:
        self._session_service = InMemorySessionService()
        self._router = router
        self._runners = {
            agent.name: Runner(
                app_name=APP_NAME, agent=agent, session_service=self._session_service
            )
            for agent in [root_agent, *root_agent.sub_agents]
        }
        self._root_name = root_agent.name
        self._session_id = uuid.uuid4().hex

    async def ask_async(self, prompt: str) -> AgentRunResult:
        if not prompt.strip():
            raise ValueError("prompt must not be empty")
        if not await self._session_service.get_session(
            app_name=APP_NAME, user_id=USER_ID, session_id=self._session_id
        ):
            await self._session_service.create_session(
                app_name=APP_NAME, user_id=USER_ID, session_id=self._session_id
            )

        target = (self._router(prompt) if self._router else None) or self._root_name
        result = AgentRunResult(reply="")
        if target != self._root_name:
            result.steps.append(AgentStep(self._root_name, "handoff", f"→ {target} (fast route)"))
        message = types.Content(role="user", parts=[types.Part(text=prompt)])
        async for event in self._runners[target].run_async(
            user_id=USER_ID, session_id=self._session_id, new_message=message
        ):
            result.steps.extend(_steps_from_event(event))
            if event.is_final_response() and _final_text(event):
                result.reply = _final_text(event)
            if target != self._root_name and not result.reply:
                table = _direct_table(event)
                if table:
                    # Read-only lookup: show the data as a table instead of paying for a model summary.
                    result.reply = table
                    break
        if not result.reply:
            errors = [step.detail for step in result.steps if step.kind == "error"]
            raise RuntimeError(errors[-1] if errors else "The agents finished without an answer.")
        return result

    def ask(self, prompt: str) -> AgentRunResult:
        return asyncio.run(self.ask_async(prompt))
