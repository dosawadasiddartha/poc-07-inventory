"""Typed state passed through the inventory analysis graph."""

from typing import Any, TypedDict


class InventoryAnalysisState(TypedDict):
    product_id: int
    product_data: dict[str, Any] | None
    demand_forecast: dict[str, Any] | None
    reorder_recommendation: dict[str, Any] | None
    supplier_quote: dict[str, Any] | None
    audit_report: dict[str, Any] | None
    analysis_status: str
    errors: list[str]
    messages: list[str]
