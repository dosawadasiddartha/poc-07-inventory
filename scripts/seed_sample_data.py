"""Load realistic sample suppliers, products, stock and purchase orders.

Run with the API up:  python scripts/seed_sample_data.py
Suppliers have no API endpoint, so they are inserted straight into the database;
everything else goes through the REST API. Re-running skips what already exists.
"""

import os
import sys
from datetime import date, timedelta
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database import SessionLocal  # noqa: E402
from app.models import Supplier  # noqa: E402

API = os.getenv("INVENTORY_API_URL", "http://127.0.0.1:8000").rstrip("/")

SUPPLIERS = [
    ("SUP-001", "Sunrise Agro Foods Pvt Ltd", "orders@sunriseagro.example.com", 30, 5),
    ("SUP-002", "TechNova Distributors", "sales@technova.example.com", 45, 10),
    ("SUP-003", "UrbanWear Apparel Co", "wholesale@urbanwear.example.com", 30, 14),
    ("SUP-004", "HomeEase Supplies", "supply@homeease.example.com", 15, 7),
    ("SUP-005", "PureCare Personal Care", "b2b@purecare.example.com", 30, 6),
]

# name, category, unit_price, cost_price, unit, reorder_point, reorder_qty, supplier_code, opening_stock
PRODUCTS = [
    ("Aashirvaad Whole Wheat Atta 10kg", "grocery", 520, 440, "bag", 25, 100, "SUP-001", 140),
    ("Fortune Sunflower Oil 1L", "grocery", 165, 138, "bottle", 40, 200, "SUP-001", 18),
    ("Tata Salt 1kg", "grocery", 28, 21, "pack", 60, 300, "SUP-001", 220),
    ("India Gate Basmati Rice 5kg", "grocery", 690, 585, "bag", 20, 80, "SUP-001", 0),
    ("Samsung Galaxy M35 5G 128GB", "electronics", 18999, 16800, "piece", 8, 20, "SUP-002", 12),
    ("boAt Rockerz 255 Bluetooth Earphones", "electronics", 1299, 890, "piece", 15, 60, "SUP-002", 9),
    ("Anker 20W USB-C Fast Charger", "electronics", 1499, 1050, "piece", 20, 80, "SUP-002", 64),
    ("Levi's 511 Slim Fit Jeans (32)", "clothing", 3299, 2150, "piece", 10, 40, "SUP-003", 6),
    ("Allen Solly Men's Formal Shirt (M)", "clothing", 1899, 1180, "piece", 12, 50, "SUP-003", 35),
    ("Prestige Induction Cooktop 1900W", "household", 3495, 2680, "piece", 6, 25, "SUP-004", 14),
    ("Milton Thermosteel Flask 1L", "household", 1150, 790, "piece", 12, 48, "SUP-004", 4),
    ("Philips LED Bulb 9W (Pack of 4)", "household", 449, 295, "pack", 30, 150, "SUP-004", 85),
    ("Dove Intense Repair Shampoo 650ml", "personal_care", 520, 385, "bottle", 25, 120, "SUP-005", 47),
    ("Colgate MaxFresh Toothpaste 150g", "personal_care", 115, 82, "tube", 50, 250, "SUP-005", 31),
    ("Dettol Original Hand Wash 900ml", "personal_care", 199, 140, "bottle", 30, 150, "SUP-005", 0),
]

# supplier_code, days_ago, [(product name, qty)], receive_now
ORDERS = [
    ("SUP-001", 12, [("India Gate Basmati Rice 5kg", 80), ("Fortune Sunflower Oil 1L", 200)], True),
    ("SUP-002", 3, [("boAt Rockerz 255 Bluetooth Earphones", 60), ("Samsung Galaxy M35 5G 128GB", 10)], False),
    ("SUP-004", 1, [("Milton Thermosteel Flask 1L", 48)], False),
    ("SUP-005", 0, [("Dettol Original Hand Wash 900ml", 150), ("Colgate MaxFresh Toothpaste 150g", 100)], False),
]


def seed_suppliers() -> dict[str, int]:
    with SessionLocal() as db:
        existing = {s.supplier_code: s for s in db.query(Supplier).all()}
        for code, name, email, terms, lead in SUPPLIERS:
            if code not in existing:
                supplier = Supplier(
                    name=name,
                    supplier_code=code,
                    contact_email=email,
                    payment_terms_days=terms,
                    lead_time_days=lead,
                    is_active=True,
                )
                db.add(supplier)
                existing[code] = supplier
        db.commit()
        return {code: s.id for code, s in existing.items()}


def main() -> None:
    client = httpx.Client(base_url=API, timeout=30)
    supplier_ids = seed_suppliers()
    print(f"Suppliers ready: {len(supplier_ids)}")

    known = {p["name"]: p for p in client.get("/api/v1/products").json()}
    for name, category, price, cost, unit, reorder, qty, code, stock in PRODUCTS:
        if name in known:
            continue
        response = client.post(
            "/api/v1/products",
            json={
                "name": name,
                "category": category,
                "unit_price": price,
                "cost_price": cost,
                "unit_of_measure": unit,
                "reorder_point": reorder,
                "reorder_quantity": qty,
                "supplier_id": supplier_ids[code],
            },
        )
        response.raise_for_status()
        product = response.json()
        known[name] = product
        if stock:
            client.patch(
                f"/api/v1/products/{product['id']}/stock",
                json={
                    "movement_type": "receipt",
                    "quantity": stock,
                    "reference_number": "OPENING",
                    "notes": "Opening stock (sample data)",
                },
            ).raise_for_status()
    print(f"Products in catalog: {len(known)}")

    existing_orders = client.get("/api/v1/orders").json()
    if len(existing_orders) > 1:
        print("Purchase orders already seeded; skipping.")
        return
    for code, days_ago, lines, receive in ORDERS:
        order_date = date.today() - timedelta(days=days_ago)
        response = client.post(
            "/api/v1/orders",
            json={
                "supplier_id": supplier_ids[code],
                "order_date": order_date.isoformat(),
                "expected_delivery": (order_date + timedelta(days=7)).isoformat(),
                "items": [
                    {
                        "product_id": known[item]["id"],
                        "quantity_ordered": quantity,
                        "unit_cost": known[item]["cost_price"],
                    }
                    for item, quantity in lines
                ],
            },
        )
        response.raise_for_status()
        order = response.json()
        if receive:
            client.patch(f"/api/v1/orders/{order['id']}/receive").raise_for_status()
        print(f"  {order['po_number']} ({code}) {'received' if receive else order['status']}")
    print(client.get("/api/v1/dashboard").json())


if __name__ == "__main__":
    main()
