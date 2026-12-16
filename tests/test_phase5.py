"""Offline tests for the multi-agent inventory analysis workflow."""

import json
from types import SimpleNamespace

import pytest

from multi_agent import agents
from multi_agent.graph import _route_after_agent, analyze_product
from multi_agent.state import InventoryAnalysisState


def _state(**overrides):
    state = {
        "product_id": 7,
        "product_data": {
            "id": 7,
            "supplier_id": 4,
            "reorder_quantity": 20,
            "cost_price": 5.0,
            "stock_level": {"quantity_available": 10},
            "supplier": {"lead_time_days": 5},
        },
        "demand_forecast": {
            "average_daily_demand": 3,
            "safety_stock_days": 2,
            "assumptions": "estimate",
        },
        "reorder_recommendation": None,
        "supplier_quote": None,
        "audit_report": None,
        "analysis_status": "in_progress",
        "errors": [],
        "messages": [],
    }
    state.update(overrides)
    return state


class FakeLLM:
    def __init__(self, content=None, error=None):
        self.content = content or json.dumps(
            {
                "average_daily_demand": 3,
                "safety_stock_days": 2,
                "assumptions": "Estimate; no sales history supplied.",
            }
        )
        self.error = error

    def invoke(self, prompt):
        if self.error:
            raise self.error
        assert "Product data:" in prompt
        return SimpleNamespace(content=self.content)


def test_demand_forecaster_fetches_product_and_uses_injected_model(monkeypatch):
    product = _state()["product_data"]
    monkeypatch.setattr(agents, "_api_get", lambda path: product)
    result = agents.demand_forecaster(_state(product_data=None), llm=FakeLLM())
    assert result["product_data"] == product
    assert result["demand_forecast"]["average_daily_demand"] == 3.0
    assert "not historical sales" in result["messages"][-1]


def test_demand_forecaster_reports_api_errors(monkeypatch):
    monkeypatch.setattr(agents, "_api_get", lambda path: {"error": "API offline"})
    result = agents.demand_forecaster(_state(), llm=FakeLLM())
    assert result["errors"] == ["API offline"]
    assert result["product_data"] is None


def test_demand_forecaster_rejects_malformed_json(monkeypatch):
    monkeypatch.setattr(agents, "_api_get", lambda path: _state()["product_data"])
    result = agents.demand_forecaster(_state(), llm=FakeLLM("not JSON"))
    assert "could not be validated" in result["errors"][0]
    assert "demand_forecast" not in result


@pytest.mark.parametrize(
    "average_daily_demand",
    [-1, "Infinity"],
)
def test_demand_forecaster_rejects_invalid_estimates(monkeypatch, average_daily_demand):
    monkeypatch.setattr(agents, "_api_get", lambda path: _state()["product_data"])
    invalid = json.dumps(
        {
            "average_daily_demand": average_daily_demand,
            "safety_stock_days": 2,
            "assumptions": "invalid",
        }
    )
    result = agents.demand_forecaster(_state(), llm=FakeLLM(invalid))
    assert "invalid demand" in result["errors"][0]


def test_demand_forecaster_reports_model_failures(monkeypatch):
    monkeypatch.setattr(agents, "_api_get", lambda path: _state()["product_data"])
    result = agents.demand_forecaster(
        _state(), llm=FakeLLM(error=RuntimeError("model unavailable"))
    )
    assert "model unavailable" in result["errors"][0]


def test_reorder_agent_applies_lead_time_and_safety_stock_formula():
    state = _state()
    state["product_data"]["reorder_quantity"] = 0
    state["product_data"]["stock_level"]["quantity_available"] = 7
    state["demand_forecast"]["average_daily_demand"] = 1.05
    result = agents.reorder_agent(state)
    recommendation = result["reorder_recommendation"]
    assert recommendation["reorder_point"] == 7.35
    assert recommendation["quantity_available"] == 7
    assert recommendation["recommended_order_quantity"] == 1
    assert recommendation["requires_reorder"] is True


def test_reorder_agent_recommends_no_order_when_stock_is_sufficient():
    state = _state()
    state["product_data"]["stock_level"]["quantity_available"] = 100
    result = agents.reorder_agent(state)
    assert result["reorder_recommendation"]["recommended_order_quantity"] == 0
    assert result["reorder_recommendation"]["requires_reorder"] is False


def test_reorder_agent_records_missing_inputs():
    result = agents.reorder_agent(_state(demand_forecast=None))
    assert "forecast is missing" in result["errors"][0]


def test_reorder_agent_reports_invalid_numeric_inputs():
    state = _state()
    state["demand_forecast"]["average_daily_demand"] = "unknown"
    result = agents.reorder_agent(state)
    assert "Reorder inputs are invalid" in result["errors"][0]


def test_supplier_coordinator_returns_current_catalog_cost(monkeypatch):
    monkeypatch.setattr(
        agents,
        "_api_get",
        lambda path: [{"id": 7, "cost_price": 6.25}] if path.endswith("/catalog") else None,
    )
    result = agents.supplier_coordinator(_state())
    assert result["supplier_quote"] == {
        "supplier_id": 4,
        "product_id": 7,
        "quoted_unit_cost": 6.25,
        "currency": "INR",
        "source": "inventory supplier catalog",
    }


def test_supplier_coordinator_reports_unassigned_supplier():
    state = _state()
    state["product_data"]["supplier_id"] = None
    result = agents.supplier_coordinator(state)
    assert "no assigned supplier" in result["errors"][0]


def test_supplier_coordinator_reports_catalog_api_error(monkeypatch):
    monkeypatch.setattr(agents, "_api_get", lambda path: {"error": "catalog unavailable"})
    result = agents.supplier_coordinator(_state())
    assert result["errors"] == ["catalog unavailable"]
    assert "supplier_quote" not in result


def test_supplier_coordinator_requires_product_in_catalog(monkeypatch):
    monkeypatch.setattr(agents, "_api_get", lambda path: [{"id": 99, "cost_price": 10}])
    result = agents.supplier_coordinator(_state())
    assert "not found in supplier" in result["errors"][0]


def test_inventory_auditor_completes_and_reports_success():
    state = _state(
        reorder_recommendation={"recommended_order_quantity": 20},
        supplier_quote={"quoted_unit_cost": 5.0},
    )
    result = agents.inventory_auditor(state)
    assert result["analysis_status"] == "complete"
    assert result["audit_report"]["error_count"] == 0
    assert result["audit_report"]["requires_human_review"] is False


def test_inventory_auditor_preserves_errors_and_requires_review():
    result = agents.inventory_auditor(_state(errors=["supplier unavailable"]))
    assert result["analysis_status"] == "complete"
    assert result["audit_report"]["errors"] == ["supplier unavailable"]
    assert result["audit_report"]["requires_human_review"] is True


@pytest.mark.parametrize("error_count", [0, 1, 2])
def test_graph_continues_before_three_errors(error_count):
    state = _state(errors=["error"] * error_count)
    assert _route_after_agent(state) == "continue"


@pytest.mark.parametrize("error_count", [3, 4, 5])
def test_graph_routes_to_auditor_at_three_or_more_errors(error_count):
    state = _state(errors=["error"] * error_count)
    assert _route_after_agent(state) == "audit"


def test_analyze_product_runs_all_agents_to_complete(monkeypatch):
    product = _state()["product_data"]

    def fake_get(path):
        if path.endswith("/catalog"):
            return [{"id": 7, "cost_price": 5.0}]
        return product

    monkeypatch.setattr(agents, "_api_get", fake_get)
    result = analyze_product(7, llm=FakeLLM())
    assert result["analysis_status"] == "complete"
    assert result["demand_forecast"]["average_daily_demand"] == 3.0
    assert result["reorder_recommendation"]["requires_reorder"] is True
    assert result["supplier_quote"]["quoted_unit_cost"] == 5.0
    assert set(InventoryAnalysisState.__annotations__) == {
        "product_id",
        "product_data",
        "demand_forecast",
        "reorder_recommendation",
        "supplier_quote",
        "audit_report",
        "analysis_status",
        "errors",
        "messages",
    }


def test_analyze_product_audits_multiple_errors(monkeypatch):
    monkeypatch.setattr(agents, "_api_get", lambda path: {"error": "API offline"})
    result = analyze_product(7, llm=FakeLLM())
    assert result["analysis_status"] == "complete"
    assert len(result["errors"]) >= 3
    assert result["audit_report"]["requires_human_review"] is True


def test_analyze_product_rejects_nonpositive_product_ids():
    with pytest.raises(ValueError, match="positive integer"):
        analyze_product(0, llm=FakeLLM())


