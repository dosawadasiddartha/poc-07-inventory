import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session
from fastapi.testclient import TestClient
from app.main import app
from app.database import Base, get_db
from app.models import Supplier, Product, StockLevel, User, Category, POStatus
from app.auth import get_password_hash
from datetime import date
import os

# Test database setup
SQLALCHEMY_DATABASE_URL = "sqlite:///./test.db"

engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args={"check_same_thread": False}
)

TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base.metadata.create_all(bind=engine)

def override_get_db():
    try:
        db = TestingSessionLocal()
        yield db
    finally:
        db.close()

app.dependency_overrides[get_db] = override_get_db

client = TestClient(app)

@pytest.fixture(autouse=True)
def reset_database():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)

@pytest.fixture
def db_session():
    db = TestingSessionLocal()
    yield db
    db.close()

@pytest.fixture
def seeded_supplier_db(db_session):
    supplier = Supplier(
        name="Test Supplier",
        supplier_code="SUP001",
        contact_email="supplier@test.com",
        payment_terms_days=30,
        lead_time_days=7
    )
    db_session.add(supplier)
    db_session.commit()
    db_session.refresh(supplier)
    return supplier

@pytest.fixture
def seeded_product_db(db_session, seeded_supplier_db):
    product = Product(
        sku="SKU-GRO-0001",
        name="Test Product",
        category="grocery",
        unit_price=100.0,
        cost_price=80.0,
        reorder_point=10,
        reorder_quantity=50,
        supplier_id=seeded_supplier_db.id
    )
    db_session.add(product)
    db_session.flush()
    
    stock = StockLevel(product_id=product.id, quantity_on_hand=100)
    db_session.add(stock)
    db_session.commit()
    db_session.refresh(product)
    return product

@pytest.fixture
def auth_headers(db_session):
    user = User(
        email="test@test.com",
        hashed_password=get_password_hash("password123"),
        full_name="Test User",
        role="admin"
    )
    db_session.add(user)
    db_session.commit()
    return {"Authorization": "Bearer test-token"}

@pytest.fixture
def seeded_supplier(auth_headers, db_session):
    supplier = Supplier(
        name="Test Supplier",
        supplier_code="SUP001",
        contact_email="supplier@test.com"
    )
    db_session.add(supplier)
    db_session.commit()
    db_session.refresh(supplier)
    return {"id": supplier.id, "name": supplier.name}

@pytest.fixture
def seeded_product(auth_headers, db_session, seeded_supplier):
    product = Product(
        sku="SKU-GRO-0001",
        name="Test Product",
        category="grocery",
        unit_price=100.0,
        cost_price=80.0,
        supplier_id=seeded_supplier["id"]
    )
    db_session.add(product)
    db_session.flush()
    
    stock = StockLevel(product_id=product.id, quantity_on_hand=1000)
    db_session.add(stock)
    db_session.commit()
    db_session.refresh(product)
    return {"id": product.id, "sku": product.sku, "stock_level": {"quantity_on_hand": 1000}}

@pytest.fixture
def submitted_po(auth_headers, db_session, seeded_supplier, seeded_product):
    from app.models import PurchaseOrder, POItem
    po = PurchaseOrder(
        po_number="PO-2026-0001",
        supplier_id=seeded_supplier["id"],
        order_date=date.today(),
        status=POStatus.submitted
    )
    db_session.add(po)
    db_session.flush()
    
    item = POItem(
        po_id=po.id,
        product_id=seeded_product["id"],
        quantity_ordered=100,
        unit_cost=80.0
    )
    db_session.add(item)
    db_session.commit()
    db_session.refresh(po)
    return po.id

# ============ UNIT TESTS ============

def test_sku_format():
    from unittest.mock import MagicMock
    from app.services.inventory_service import generate_sku
    mock_db = MagicMock()
    mock_db.query.return_value.filter.return_value.count.return_value = 41
    sku = generate_sku("grocery", mock_db)
    assert sku == "SKU-GRO-0042"
    assert sku.startswith("SKU-GRO-")

def test_sku_categories():
    from unittest.mock import MagicMock
    from app.services.inventory_service import generate_sku
    mock_db = MagicMock()
    mock_db.query.return_value.filter.return_value.count.return_value = 0
    assert generate_sku("electronics", mock_db).startswith("SKU-ELC-")
    assert generate_sku("clothing", mock_db).startswith("SKU-CLO-")
    assert generate_sku("household", mock_db).startswith("SKU-HHD-")

def test_po_number():
    from unittest.mock import MagicMock
    from app.services.inventory_service import generate_po_number
    mock_db = MagicMock()
    mock_db.query.return_value.filter.return_value.count.return_value = 41
    po_num = generate_po_number(mock_db)
    year = date.today().year
    assert po_num == f"PO-{year}-0042"

def test_low_stock_alert():
    from unittest.mock import MagicMock
    from app.services.inventory_service import check_stock_alerts
    mock_product = MagicMock()
    mock_product.id = 1
    mock_product.sku = "SKU-GRO0001"
    mock_product.reorder_point = 20
    mock_stock = MagicMock()
    mock_stock.quantity_available = 15
    mock_db = MagicMock()
    check_stock_alerts(mock_product, mock_stock, mock_db)
    mock_db.add.assert_called_once()
    call_args = mock_db.add.call_args[0][0]
    assert call_args.alert_type == "low_stock"

def test_out_of_stock_alert():
    from unittest.mock import MagicMock
    from app.services.inventory_service import check_stock_alerts
    mock_product = MagicMock()
    mock_product.id = 1
    mock_product.sku = "SKU-GRO0002"
    mock_product.reorder_point = 20
    mock_stock = MagicMock()
    mock_stock.quantity_available = 0
    mock_db = MagicMock()
    check_stock_alerts(mock_product, mock_stock, mock_db)
    call_args = mock_db.add.call_args[0][0]
    assert call_args.alert_type == "out_of_stock"

def test_no_alert_above_reorder():
    from unittest.mock import MagicMock
    from app.services.inventory_service import check_stock_alerts
    mock_product = MagicMock()
    mock_product.id = 1
    mock_product.sku = "SKU-ELC0001"
    mock_product.reorder_point = 10
    mock_stock = MagicMock()
    mock_stock.quantity_available = 50
    mock_db = MagicMock()
    check_stock_alerts(mock_product, mock_stock, mock_db)
    mock_db.add.assert_not_called()

def test_stock_value():
    products_data = [
        {"quantity_on_hand": 100, "cost_price": 50.0},
        {"quantity_on_hand": 50, "cost_price": 200.0},
    ]
    total = sum(p["quantity_on_hand"] * p["cost_price"] for p in products_data)
    assert total == 15000.0

def test_quantity_available():
    from app.models import StockLevel
    stock = StockLevel()
    stock.quantity_on_hand = 100
    stock.quantity_reserved = 30
    assert stock.quantity_available == 70

# ============ DATABASE TESTS ============

def test_sku_unique(db_session):
    p1 = Product(sku="SKU-GRO-9999", name="Test 1", category="grocery",
                 unit_price=100.0, cost_price=80.0)
    db_session.add(p1)
    db_session.commit()
    with pytest.raises(Exception):
        p2 = Product(sku="SKU-GRO-9999", name="Test 2", category="grocery",
                     unit_price=100.0, cost_price=80.0)
        db_session.add(p2)
        db_session.commit()

def test_movement_linked(db_session, seeded_product_db):
    from app.models import StockMovement
    m = StockMovement(product_id=seeded_product_db.id, movement_type="receipt",
                      quantity=50, recorded_by="Kiran")
    db_session.add(m)
    db_session.commit()
    assert m.id is not None and m.product_id == seeded_product_db.id

def test_po_unique(db_session, seeded_supplier_db):
    from app.models import PurchaseOrder
    po1 = PurchaseOrder(po_number="PO-2026-9999",
                        supplier_id=seeded_supplier_db.id,
                        order_date=date.today())
    db_session.add(po1)
    db_session.commit()
    with pytest.raises(Exception):
        po2 = PurchaseOrder(po_number="PO-2026-9999",
                            supplier_id=seeded_supplier_db.id,
                            order_date=date.today())
        db_session.add(po2)
        db_session.commit()

def test_stock_level_one_to_one(db_session):
    product = Product(sku="SKU-TEST-9999", name="Test Product", category="grocery",
                      unit_price=100.0, cost_price=80.0)
    db_session.add(product)
    db_session.flush()
    s1 = StockLevel(product_id=product.id, quantity_on_hand=100)
    db_session.add(s1)
    db_session.commit()
    with pytest.raises(Exception):
        s2 = StockLevel(product_id=product.id, quantity_on_hand=50)
        db_session.add(s2)
        db_session.commit()


# ============ API TESTS ============

def test_create_product(auth_headers, seeded_supplier):
    payload = {
        "name": "Basmati Rice 5kg",
        "category": "grocery",
        "unit_price": 350.0,
        "cost_price": 280.0,
        "unit_of_measure": "box",
        "reorder_point": 20,
        "reorder_quantity": 100,
        "supplier_id": seeded_supplier["id"]
    }
    response = client.post("/api/v1/products", json=payload, headers=auth_headers)
    assert response.status_code == 201
    data = response.json()
    assert data["sku"].startswith("SKU-GRO-")

def test_stock_update_alert(auth_headers, seeded_product):
    payload = {
        "movement_type": "sale",
        "quantity": -1000,
        "reference_number": "SALE-001",
        "notes": "Bulk sale"
    }
    response = client.patch(f"/api/v1/products/{seeded_product['id']}/stock",
                           json=payload, headers=auth_headers)
    assert response.status_code == 200
    alerts = client.get("/api/v1/stock/low-alerts", headers=auth_headers).json()
    assert any(p["id"] == seeded_product["id"] for p in alerts)

def test_create_po(auth_headers, seeded_supplier, seeded_product):
    payload = {
        "supplier_id": seeded_supplier["id"],
        "order_date": "2026-06-18",
        "expected_delivery": "2026-06-25",
        "items": [{"product_id": seeded_product["id"], "quantity_ordered": 100,
                   "unit_cost": 280.0}]
    }
    response = client.post("/api/v1/orders", json=payload, headers=auth_headers)
    assert response.status_code == 201
    data = response.json()
    assert "po_number" in data
    assert data["po_number"].startswith("PO-")
    assert data["status"] == "draft"

def test_receive_po_updates_stock(auth_headers, submitted_po, seeded_product):
    initial_stock = client.get(f"/api/v1/products/{seeded_product['id']}",
                              headers=auth_headers).json().get("stock_level", {})
    response = client.patch(f"/api/v1/orders/{submitted_po}/receive",
                           headers=auth_headers)
    assert response.status_code == 200
    updated = client.get(f"/api/v1/products/{seeded_product['id']}",
                        headers=auth_headers).json()
    new_stock = updated.get("stock_level", {})
    assert new_stock.get("quantity_on_hand", 0) > initial_stock.get("quantity_on_hand", 0)

def test_low_alerts(auth_headers):
    response = client.get("/api/v1/stock/low-alerts", headers=auth_headers)
    assert response.status_code == 200
    assert isinstance(response.json(), list)

def test_supplier_catalog(auth_headers, seeded_supplier):
    response = client.get(f"/api/v1/suppliers/{seeded_supplier['id']}/catalog",
                         headers=auth_headers)
    assert response.status_code == 200
    assert isinstance(response.json(), list)

def test_filter_by_category(auth_headers):
    response = client.get("/api/v1/products?category=grocery",
                         headers=auth_headers)
    assert response.status_code == 200
    for p in response.json():
        assert p["category"] == "grocery"

def test_dashboard(auth_headers):
    response = client.get("/api/v1/dashboard", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()
    for field in ["total_products", "low_stock_count", "out_of_stock_count",
                  "open_po_count", "total_stock_value"]:
        assert field in data
