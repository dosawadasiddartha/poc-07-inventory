"""Inventory tools given to the ADK agents; every change goes through the REST API."""

from datetime import date
from typing import Any
from urllib.parse import urlencode

from mcp_server.mcp_app import _api_request

MOVEMENT_TYPES = ("receipt", "sale", "adjustment")


def _as_dict(data: Any) -> dict[str, Any]:
    return data if isinstance(data, dict) else {"result": data}


def list_products(category: str | None = None) -> dict[str, Any]:
    """List all products with their stock levels, optionally filtered by category."""
    path = "/api/v1/products"
    if category:
        path = f"{path}?{urlencode({'category': category})}"
    return _as_dict(_api_request("GET", path))


def get_product(product_id: int) -> dict[str, Any]:
    """Get one product's details, supplier and current stock level by product ID."""
    return _as_dict(_api_request("GET", f"/api/v1/products/{product_id}"))


def get_low_stock_products() -> dict[str, Any]:
    """List products that currently have an unresolved low-stock or out-of-stock alert."""
    return _as_dict(_api_request("GET", "/api/v1/stock/low-alerts"))


def get_inventory_dashboard() -> dict[str, Any]:
    """Get totals: product count, low-stock count, open purchase orders and stock value."""
    return _as_dict(_api_request("GET", "/api/v1/dashboard"))


def record_stock_movement(
    product_id: int, movement_type: str, quantity: int, notes: str | None = None
) -> dict[str, Any]:
    """Change a product's stock in the database.

    movement_type is 'receipt' (stock added), 'sale' (stock removed) or 'adjustment'
    (signed correction). quantity is the number of units; for 'sale' it is removed.
    """
    if movement_type not in MOVEMENT_TYPES:
        return {"error": f"movement_type must be one of {MOVEMENT_TYPES}."}
    if quantity == 0 or (movement_type != "adjustment" and quantity < 0):
        return {"error": "quantity must be a positive number of units."}
    signed = -abs(quantity) if movement_type == "sale" else quantity
    return _as_dict(
        _api_request(
            "PATCH",
            f"/api/v1/products/{product_id}/stock",
            payload={
                "movement_type": movement_type,
                "quantity": signed,
                "reference_number": "adk-agent",
                "notes": notes or None,
            },
        )
    )


def get_supplier_catalog(supplier_id: int) -> dict[str, Any]:
    """List the products that a supplier provides, including their cost prices."""
    return _as_dict(_api_request("GET", f"/api/v1/suppliers/{supplier_id}/catalog"))


def create_purchase_order(
    supplier_id: int, product_id: int, quantity: int, unit_cost: float
) -> dict[str, Any]:
    """Create a draft purchase order in the database for one product from a supplier."""
    if quantity <= 0 or unit_cost < 0:
        return {"error": "quantity must be positive and unit_cost must not be negative."}
    return _as_dict(
        _api_request(
            "POST",
            "/api/v1/orders",
            payload={
                "supplier_id": supplier_id,
                "order_date": date.today().isoformat(),
                "expected_delivery": None,
                "items": [
                    {
                        "product_id": product_id,
                        "quantity_ordered": quantity,
                        "unit_cost": unit_cost,
                    }
                ],
            },
        )
    )


def list_purchase_orders(status: str | None = None) -> dict[str, Any]:
    """List purchase orders, optionally filtered by status (draft, sent, received...)."""
    path = "/api/v1/orders"
    if status:
        path = f"{path}?{urlencode({'status': status})}"
    return _as_dict(_api_request("GET", path))


def receive_purchase_order(po_id: int) -> dict[str, Any]:
    """Mark a purchase order as received, which adds its quantities to product stock."""
    return _as_dict(_api_request("PATCH", f"/api/v1/orders/{po_id}/receive"))


CATEGORIES = ("grocery", "electronics", "clothing", "household", "personal_care")


def list_suppliers() -> dict[str, Any]:
    """List all suppliers with their IDs, codes and lead times."""
    return _as_dict(_api_request("GET", "/api/v1/suppliers"))


def create_supplier(
    name: str,
    supplier_code: str,
    contact_email: str | None = None,
    payment_terms_days: int = 30,
    lead_time_days: int = 7,
) -> dict[str, Any]:
    """Create a new supplier in the database. supplier_code must be unique (e.g. SUP-010)."""
    if not name.strip() or not supplier_code.strip():
        return {"error": "name and supplier_code are required."}
    return _as_dict(
        _api_request(
            "POST",
            "/api/v1/suppliers",
            payload={
                "name": name,
                "supplier_code": supplier_code,
                "contact_email": contact_email,
                "payment_terms_days": payment_terms_days,
                "lead_time_days": lead_time_days,
            },
        )
    )


def create_product(
    name: str,
    category: str,
    unit_price: float,
    cost_price: float,
    unit_of_measure: str = "pieces",
    reorder_point: int = 10,
    reorder_quantity: int = 50,
    supplier_id: int | None = None,
) -> dict[str, Any]:
    """Create a new product in the database (starts with 0 stock).

    category must be one of grocery, electronics, clothing, household, personal_care.
    """
    if category not in CATEGORIES:
        return {"error": f"category must be one of {CATEGORIES}."}
    if unit_price < 0 or cost_price < 0 or not name.strip():
        return {"error": "name is required and prices must not be negative."}
    return _as_dict(
        _api_request(
            "POST",
            "/api/v1/products",
            payload={
                "name": name,
                "category": category,
                "unit_price": unit_price,
                "cost_price": cost_price,
                "unit_of_measure": unit_of_measure,
                "reorder_point": reorder_point,
                "reorder_quantity": reorder_quantity,
                "supplier_id": supplier_id,
            },
        )
    )


def search_inventory_policy(query: str) -> dict[str, Any]:
    """Search the inventory operations manual for policies, procedures and formulas."""
    if not query.strip():
        return {"error": "A non-empty policy query is required."}
    try:
        from agent.tools import search_inventory_policy as policy_search

        return _as_dict(policy_search.invoke({"query": query}))
    except Exception as error:
        return {"error": f"Policy search is unavailable: {error}"}
