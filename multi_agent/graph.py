"""LangGraph construction and public product-analysis entry point."""

import argparse
import os
from functools import partial
from typing import Any

from dotenv import load_dotenv
from langsmith import traceable

from multi_agent.agents import (
    demand_forecaster,
    inventory_auditor,
    reorder_agent,
    supplier_coordinator,
)
from multi_agent.state import InventoryAnalysisState

load_dotenv()

PROJECT_NAME = "AI-Readiness-POC-07-P5"


def _route_after_agent(state: InventoryAnalysisState) -> str:
    return "audit" if len(state.get("errors", [])) >= 3 else "continue"


def build_graph(*, llm: Any = None) -> Any:
    """Build a compiled inventory workflow; an injected LLM supports offline tests."""
    from langgraph.graph import END, START, StateGraph

    workflow = StateGraph(InventoryAnalysisState)
    workflow.add_node("demand_forecaster", partial(demand_forecaster, llm=llm))
    workflow.add_node("reorder_agent", reorder_agent)
    workflow.add_node("supplier_coordinator", supplier_coordinator)
    workflow.add_node("inventory_auditor", inventory_auditor)
    workflow.add_edge(START, "demand_forecaster")
    workflow.add_conditional_edges(
        "demand_forecaster",
        _route_after_agent,
        {"audit": "inventory_auditor", "continue": "reorder_agent"},
    )
    workflow.add_conditional_edges(
        "reorder_agent",
        _route_after_agent,
        {"audit": "inventory_auditor", "continue": "supplier_coordinator"},
    )
    workflow.add_edge("supplier_coordinator", "inventory_auditor")
    workflow.add_edge("inventory_auditor", END)
    return workflow.compile()


@traceable(project_name=PROJECT_NAME)
def analyze_product(product_id: int, *, llm: Any = None) -> InventoryAnalysisState:
    """Run all applicable product-analysis agents and return the audited state."""
    if product_id <= 0:
        raise ValueError("product_id must be a positive integer.")
    initial_state: InventoryAnalysisState = {
        "product_id": product_id,
        "product_data": None,
        "demand_forecast": None,
        "reorder_recommendation": None,
        "supplier_quote": None,
        "audit_report": None,
        "analysis_status": "in_progress",
        "errors": [],
        "messages": [],
    }
    return build_graph(llm=llm).invoke(initial_state)


def main() -> None:
    parser = argparse.ArgumentParser(description="Analyze inventory for a product.")
    parser.add_argument("--product-id", required=True, type=int)
    arguments = parser.parse_args()
    os.environ.setdefault("LANGCHAIN_PROJECT", PROJECT_NAME)
    result = analyze_product(arguments.product_id)
    print(result)


if __name__ == "__main__":
    main()
