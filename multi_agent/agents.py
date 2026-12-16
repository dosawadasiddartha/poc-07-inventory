"""Inventory analysis nodes used by the LangGraph workflow."""

import json
import math
import os
from typing import Any

from dotenv import load_dotenv

from agent.tools import _api_get

load_dotenv()

CHAT_MODEL = "gemini-3.5-flash-lite"


def _append_error(state: dict[str, Any], error: str) -> list[str]:
    return [*state.get("errors", []), error]


def _get_llm(llm: Any = None) -> Any:
    if llm is not None:
        return llm
    if not os.getenv("GOOGLE_API_KEY"):
        raise RuntimeError("GOOGLE_API_KEY is required for demand forecasting.")
    from langchain_google_genai import ChatGoogleGenerativeAI

    return ChatGoogleGenerativeAI(model=CHAT_MODEL, temperature=0, transport="rest")


def demand_forecaster(
    state: dict[str, Any],
    *,
    llm: Any = None,
) -> dict[str, Any]:
    """Load product data and ask Gemini for a clearly labeled demand estimate."""
    product_id = state["product_id"]
    product = _api_get(f"/api/v1/products/{product_id}")
    if isinstance(product, dict) and product.get("error"):
        return {
            "product_data": None,
            "errors": _append_error(state, product["error"]),
            "messages": [
                *state.get("messages", []),
                f"Could not load product {product_id}; forecasting was skipped.",
            ],
        }

    try:
        model = _get_llm(llm)
        response = model.invoke(
            "Estimate average daily demand for this inventory product using the "
            "available data. Since no sales history is provided, clearly treat "
            "the estimate as uncertain and use the reorder_quantity only as "
            "context, not as observed sales. Return only a JSON object with "
            'numeric fields "average_daily_demand" and "safety_stock_days", '
            'plus a string field "assumptions". Product data: '
            + json.dumps(product, default=str)
        )
        content = getattr(response, "text", None)
        if not isinstance(content, str):
            content = getattr(response, "content", response)
        content = str(content).strip().removeprefix("```json").removeprefix("```").removesuffix("```")
        forecast = json.loads(content.strip())
        average_daily_demand = float(forecast["average_daily_demand"])
        safety_stock_days = float(forecast["safety_stock_days"])
        if (
            not math.isfinite(average_daily_demand)
            or not math.isfinite(safety_stock_days)
            or average_daily_demand < 0
            or safety_stock_days < 0
        ):
            raise ValueError("Gemini returned invalid demand or safety stock values.")
        forecast["average_daily_demand"] = average_daily_demand
        forecast["safety_stock_days"] = safety_stock_days
    except (ValueError, KeyError, TypeError, json.JSONDecodeError) as error:
        return {
            "product_data": product,
            "errors": _append_error(state, f"Demand forecast could not be validated: {error}"),
            "messages": [
                *state.get("messages", []),
                "Gemini returned an invalid demand forecast; no estimate was applied.",
            ],
        }
    except Exception as error:
        return {
            "product_data": product,
            "errors": _append_error(state, f"Demand forecasting failed: {error}"),
            "messages": [
                *state.get("messages", []),
                "Demand forecasting failed; downstream checks will use available data only.",
            ],
        }

    return {
        "product_data": product,
        "demand_forecast": forecast,
        "messages": [
            *state.get("messages", []),
            "Demand forecast generated from product data; the demand estimate is not historical sales.",
        ],
    }


def reorder_agent(state: dict[str, Any]) -> dict[str, Any]:
    """Calculate a policy-based reorder point and suggested order quantity."""
    product = state.get("product_data")
    forecast = state.get("demand_forecast")
    if not product or not forecast:
        error = "Reorder recommendation skipped because product data or forecast is missing."
        return {
            "errors": _append_error(state, error),
            "messages": [*state.get("messages", []), error],
        }

    stock = product.get("stock_level") or {}
    supplier = product.get("supplier") or {}
    try:
        daily_demand = float(forecast["average_daily_demand"])
        lead_time_days = float(supplier.get("lead_time_days", 7))
        safety_stock_days = float(forecast["safety_stock_days"])
        quantity_available = float(stock.get("quantity_available", 0))
        reorder_quantity = int(product.get("reorder_quantity", 0))
        if (
            not all(
                math.isfinite(value)
                for value in (daily_demand, lead_time_days, safety_stock_days, quantity_available)
            )
            or min(daily_demand, lead_time_days, safety_stock_days, quantity_available) < 0
            or reorder_quantity < 0
        ):
            raise ValueError("Reorder inputs must be finite and non-negative.")
        reorder_point = daily_demand * (lead_time_days + safety_stock_days)
        deficit = max(0, math.ceil(reorder_point - quantity_available))
        order_quantity = max(reorder_quantity, deficit) if deficit else 0
    except (TypeError, ValueError, KeyError) as error:
        return {
            "errors": _append_error(state, f"Reorder inputs are invalid: {error}"),
            "messages": [*state.get("messages", []), "Reorder calculation failed validation."],
        }

    recommendation = {
        "reorder_point": round(reorder_point, 2),
        "quantity_available": quantity_available,
        "recommended_order_quantity": order_quantity,
        "requires_reorder": quantity_available <= reorder_point,
        "formula": "average daily demand × (supplier lead time + safety stock days)",
    }
    return {
        "reorder_recommendation": recommendation,
        "messages": [
            *state.get("messages", []),
            "Reorder recommendation calculated from the forecast and supplier lead time.",
        ],
    }


def supplier_coordinator(state: dict[str, Any]) -> dict[str, Any]:
    """Check that the assigned supplier catalog includes the analyzed product."""
    product = state.get("product_data")
    if not product or product.get("supplier_id") is None:
        error = "Supplier quote unavailable because the product has no assigned supplier."
        return {
            "errors": _append_error(state, error),
            "messages": [*state.get("messages", []), error],
        }

    supplier_id = product["supplier_id"]
    catalog = _api_get(f"/api/v1/suppliers/{supplier_id}/catalog")
    if isinstance(catalog, dict) and catalog.get("error"):
        return {
            "errors": _append_error(state, catalog["error"]),
            "messages": [
                *state.get("messages", []),
                "Supplier catalog lookup failed; no quote was recorded.",
            ],
        }
    item = next(
        (entry for entry in catalog if entry.get("id") == state["product_id"]),
        None,
    )
    if item is None:
        error = f"Product {state['product_id']} was not found in supplier {supplier_id}'s catalog."
        return {
            "errors": _append_error(state, error),
            "messages": [*state.get("messages", []), error],
        }

    quote = {
        "supplier_id": supplier_id,
        "product_id": state["product_id"],
        "quoted_unit_cost": item["cost_price"],
        "currency": "INR",
        "source": "inventory supplier catalog",
    }
    return {
        "supplier_quote": quote,
        "messages": [
            *state.get("messages", []),
            f"Supplier catalog confirmed product {state['product_id']} and its current unit cost.",
        ],
    }


def inventory_auditor(state: dict[str, Any]) -> dict[str, Any]:
    """Produce a completion report and retain any workflow errors for review."""
    checks = {
        "product_loaded": state.get("product_data") is not None,
        "demand_forecast_created": state.get("demand_forecast") is not None,
        "reorder_recommendation_created": state.get("reorder_recommendation") is not None,
        "supplier_quote_found": state.get("supplier_quote") is not None,
    }
    errors = list(state.get("errors", []))
    report = {
        "checks": checks,
        "error_count": len(errors),
        "errors": errors,
        "requires_human_review": bool(errors) or not all(checks.values()),
    }
    return {
        "audit_report": report,
        "analysis_status": "complete",
        "messages": [
            *state.get("messages", []),
            "Inventory analysis completed; review the audit report for any missing evidence.",
        ],
    }
