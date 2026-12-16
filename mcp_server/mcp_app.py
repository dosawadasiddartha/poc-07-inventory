"""Model Context Protocol tools backed by the inventory REST API."""

import os
from typing import Any
from urllib.parse import urlencode

import httpx
from dotenv import load_dotenv
from mcp.server.fastmcp import FastMCP

load_dotenv()

API_BASE_URL = os.getenv("INVENTORY_API_URL", "http://127.0.0.1:8000").rstrip("/")
mcp = FastMCP("Inventory Management Server")


def _api_request(
    method: str,
    path: str,
    *,
    payload: dict[str, Any] | None = None,
) -> Any:
    url = f"{API_BASE_URL.rstrip('/')}/{path.lstrip('/')}"
    try:
        response = httpx.request(method, url, json=payload, timeout=10.0)
        response.raise_for_status()
    except (httpx.RequestError, ConnectionError) as error:
        return {"error": f"Could not connect to the inventory API at {url}: {error}"}
    except httpx.HTTPStatusError as error:
        return {
            "error": (
                f"Inventory API returned HTTP {error.response.status_code} "
                f"for {url}: {error.response.text}"
            )
        }
    return response.json()


@mcp.tool()
def update_stock(
    product_id: int,
    movement_type: str,
    quantity: int,
    reference_number: str | None = None,
    notes: str | None = None,
) -> Any:
    """Record a stock receipt, sale, or adjustment for a product."""
    return _api_request(
        "PATCH",
        f"/api/v1/products/{product_id}/stock",
        payload={
            "movement_type": movement_type,
            "quantity": quantity,
            "reference_number": reference_number,
            "notes": notes,
        },
    )


@mcp.tool()
def create_purchase_order(
    supplier_id: int,
    order_date: str,
    items: list[dict[str, Any]],
    expected_delivery: str | None = None,
) -> Any:
    """Create a draft purchase order for a supplier and its requested items."""
    return _api_request(
        "POST",
        "/api/v1/orders",
        payload={
            "supplier_id": supplier_id,
            "order_date": order_date,
            "expected_delivery": expected_delivery,
            "items": items,
        },
    )


@mcp.tool()
def get_low_stock_products() -> Any:
    """List products with unresolved low-stock or out-of-stock alerts."""
    return _api_request("GET", "/api/v1/stock/low-alerts")


@mcp.tool()
def get_supplier_catalog(supplier_id: int) -> Any:
    """List products associated with a supplier ID."""
    return _api_request("GET", f"/api/v1/suppliers/{supplier_id}/catalog")


@mcp.tool()
def get_purchase_orders(status: str | None = None) -> Any:
    """List purchase orders, optionally filtering by their status."""
    path = "/api/v1/orders"
    if status:
        path = f"{path}?{urlencode({'status': status})}"
    return _api_request("GET", path)


@mcp.tool()
def get_inventory_dashboard() -> Any:
    """Get current inventory totals and stock valuation."""
    return _api_request("GET", "/api/v1/dashboard")


if __name__ == "__main__":
    mcp.run()
