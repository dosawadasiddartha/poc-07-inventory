"""The ADK agent team: a coordinator plus three specialists sharing one database."""

from typing import Any
import re

from google.adk.agents import LlmAgent

from adk_agents import tools
from adk_agents.ollama_llm import OllamaLlm
from agent.llm_provider import (
    GEMINI_MODEL,
    configured_ollama_model,
    configured_ollama_url,
)

COORDINATOR = "inventory_coordinator"
STOCK_MANAGER = "stock_manager"
PROCUREMENT = "procurement_agent"
ANALYST = "inventory_analyst"

AGENT_ROLES = {
    COORDINATOR: "Reads the request, splits it into tasks and hands each to a specialist.",
    STOCK_MANAGER: "Records receipts, sales and adjustments; changes stock in the database.",
    PROCUREMENT: "Suppliers, purchase orders and new products/suppliers; writes to the database.",
    ANALYST: "Read-only: dashboard totals, low-stock alerts, product lookups and policy search.",
}

_RULES = (
    "Use your tools for every fact; never invent products, quantities, IDs or prices. "
    "If a tool returns an error, report it plainly. Only say a change was made when a tool "
    "result confirms it. When your part is finished and the user's request also needs another "
    "specialist, transfer to that agent; otherwise reply with a short final answer "
    "(at most 5 short lines, no filler)."
)


_PROCUREMENT_RE = re.compile(
    r"purchase order|\bpos?\b|supplier|catalog|\border(s|ed|ing)?\b|reorder|restock|receive"
    r"|\bnew (product|item)|\b(create|register|add) (a |an )?(product|item)\b",
    re.I,
)
_STOCK_RE = re.compile(r"\b(add|remove|receipt|sold|sale|sell|adjust\w*|deduct|decrease|increase)\b", re.I)
_ANALYST_RE = re.compile(
    r"dashboard|\blow(est)?\b|out[- ]of[- ]stock|summary|policy|report|alert|worst|"
    r"how many|available",
    re.I,
)


_CREATE_RE = re.compile(
    r"\b(new|create|register)\b.{0,25}\b(product|item|supplier|vendor)\b"
    r"|\badd (a |an )?(new )?(product|item|supplier|vendor)\b",
    re.I,
)


def route_request(prompt: str) -> str | None:
    """Pick one specialist for a single-topic request, or None to use the coordinator."""
    if _CREATE_RE.search(prompt) and not re.search(r"purchase order|\bpo\b", prompt, re.I):
        return PROCUREMENT
    hits = [
        name
        for name, pattern in (
            (PROCUREMENT, _PROCUREMENT_RE),
            (STOCK_MANAGER, _STOCK_RE),
            (ANALYST, _ANALYST_RE),
        )
        if pattern.search(prompt)
    ]
    if len(hits) == 1:
        return hits[0]
    if not hits and re.search(r"products?|inventory|stock", prompt, re.I):
        return ANALYST
    return None


def build_model(
    provider: str = "Gemini",
    *,
    ollama_model: str | None = None,
    ollama_base_url: str | None = None,
) -> Any:
    """Return the model object/name an ADK agent needs for the chosen provider."""
    if provider == "Ollama":
        return OllamaLlm(
            model=f"ollama/{ollama_model or configured_ollama_model()}",
            base_url=ollama_base_url or configured_ollama_url(),
        )
    if provider != "Gemini":
        raise ValueError("provider must be 'Gemini' or 'Ollama'")
    return GEMINI_MODEL


def build_inventory_team(model: Any) -> LlmAgent:
    """Create the coordinator agent with its specialist sub-agents."""
    stock_manager = LlmAgent(
        name=STOCK_MANAGER,
        model=model,
        description="Changes stock levels: receipts, sales and adjustments for a product.",
        instruction=(
            "You are the stock manager. You can look up products and record stock movements "
            "(receipt adds, sale removes, adjustment corrects). " + _RULES
        ),
        tools=[tools.get_product, tools.list_products, tools.record_stock_movement],
    )
    procurement_agent = LlmAgent(
        name=PROCUREMENT,
        model=model,
        description="Handles suppliers, purchase orders and creating new products or suppliers.",
        instruction=(
            "You are the procurement agent. Look up supplier catalogs and products, create "
            "purchase orders (use the product's cost_price as unit_cost and its supplier_id), "
            "list orders and receive them. You also create new products and new suppliers; "
            "if a required value (name, category, prices) is missing, ask the user for it "
            "instead of guessing. " + _RULES
        ),
        tools=[
            tools.get_product,
            tools.get_supplier_catalog,
            tools.create_purchase_order,
            tools.list_purchase_orders,
            tools.receive_purchase_order,
            tools.create_product,
            tools.create_supplier,
            tools.list_suppliers,
        ],
    )
    analyst = LlmAgent(
        name=ANALYST,
        model=model,
        description="Read-only reporting: dashboard totals, low-stock alerts, product info, policies.",
        instruction=(
            "You are the inventory analyst. You only read data and never change it. Summarize "
            "dashboard totals, low-stock products and policy answers. " + _RULES
        ),
        tools=[
            tools.get_inventory_dashboard,
            tools.get_low_stock_products,
            tools.list_products,
            tools.get_product,
            tools.search_inventory_policy,
        ],
    )
    return LlmAgent(
        name=COORDINATOR,
        model=model,
        description="Routes inventory requests to the right specialist agents.",
        instruction=(
            "You are the inventory coordinator. Do not call data tools yourself. Break the "
            "user's request into tasks and transfer to the right specialist: "
            f"{STOCK_MANAGER} for stock changes, {PROCUREMENT} for suppliers and purchase "
            f"orders, {ANALYST} for reports, alerts and policy questions. For a request that "
            "needs several steps (for example find low stock, then order it), start with the "
            "first specialist; each specialist hands over to the next."
        ),
        sub_agents=[stock_manager, procurement_agent, analyst],
    )
