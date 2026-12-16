from sqlalchemy.orm import Session
from app.models import (
    Supplier, Product, StockLevel, StockMovement, PurchaseOrder, POItem,
    StockAlert, User, POStatus
)
from app.schemas import (
    ProductCreate, StockMovementCreate, PurchaseOrderCreate
)
from app.services.inventory_service import generate_sku, check_stock_alerts

# Supplier CRUD
def get_supplier(db: Session, supplier_id: int):
    return db.query(Supplier).filter(Supplier.id == supplier_id).first()

def get_suppliers(db: Session):
    return db.query(Supplier).all()

def create_supplier(db: Session, name: str, supplier_code: str, 
                    contact_email: str = None, payment_terms_days: int = 30,
                    lead_time_days: int = 7):
    supplier = Supplier(
        name=name,
        supplier_code=supplier_code,
        contact_email=contact_email,
        payment_terms_days=payment_terms_days,
        lead_time_days=lead_time_days
    )
    db.add(supplier)
    db.commit()
    db.refresh(supplier)
    return supplier

# Product CRUD
def create_product(db: Session, product: ProductCreate, supplier_id: int = None):
    sku = generate_sku(product.category, db)
    db_product = Product(
        sku=sku,
        name=product.name,
        category=product.category,
        unit_price=product.unit_price,
        cost_price=product.cost_price,
        unit_of_measure=product.unit_of_measure,
        reorder_point=product.reorder_point,
        reorder_quantity=product.reorder_quantity,
        supplier_id=supplier_id
    )
    db.add(db_product)
    db.flush()
    
    # Create stock level record
    stock_level = StockLevel(product_id=db_product.id)
    db.add(stock_level)
    db.commit()
    db.refresh(db_product)
    return db_product

def get_product(db: Session, product_id: int):
    return db.query(Product).filter(Product.id == product_id).first()

def get_products(db: Session, category: str = None):
    query = db.query(Product)
    if category:
        query = query.filter(Product.category == category)
    return query.all()

def update_product_stock(db: Session, product_id: int, movement: StockMovementCreate):
    product = get_product(db, product_id)
    if not product:
        return None
    
    stock = product.stock_level
    if not stock:
        return None
    
    # Apply movement
    if movement.movement_type == "receipt":
        stock.quantity_on_hand += movement.quantity
    elif movement.movement_type == "sale":
        stock.quantity_on_hand = max(0, stock.quantity_on_hand + movement.quantity)
    elif movement.movement_type == "adjustment":
        stock.quantity_on_hand += movement.quantity
    
    # Create movement record
    movement_record = StockMovement(
        product_id=product_id,
        movement_type=movement.movement_type,
        quantity=movement.quantity,
        reference_number=movement.reference_number,
        notes=movement.notes,
        recorded_by="system"
    )
    db.add(movement_record)
    
    # Check for alerts
    check_stock_alerts(product, stock, db)
    
    db.commit()
    db.refresh(stock)
    return product

# PurchaseOrder CRUD
def create_purchase_order(db: Session, po: PurchaseOrderCreate):
    from app.services.inventory_service import generate_po_number
    
    po_number = generate_po_number(db)
    
    db_po = PurchaseOrder(
        po_number=po_number,
        supplier_id=po.supplier_id,
        order_date=po.order_date,
        expected_delivery=po.expected_delivery,
        status=POStatus.draft
    )
    db.add(db_po)
    db.flush()
    
    total_amount = 0.0
    for item in po.items:
        po_item = POItem(
            po_id=db_po.id,
            product_id=item.product_id,
            quantity_ordered=item.quantity_ordered,
            unit_cost=item.unit_cost
        )
        db.add(po_item)
        total_amount += item.quantity_ordered * item.unit_cost
    
    db_po.total_amount = total_amount
    db.commit()
    db.refresh(db_po)
    return db_po

def get_purchase_order(db: Session, po_id: int):
    return db.query(PurchaseOrder).filter(PurchaseOrder.id == po_id).first()

def get_purchase_orders(db: Session, status: str = None):
    query = db.query(PurchaseOrder)
    if status:
        query = query.filter(PurchaseOrder.status == status)
    return query.all()

def receive_purchase_order(db: Session, po_id: int):
    from app.services.inventory_service import receive_purchase_order as receive_po_service
    receive_po_service(po_id, db)
    return get_purchase_order(db, po_id)

# Stock Alert CRUD
def get_low_stock_alerts(db: Session):
    alerts = db.query(StockAlert).filter(
        StockAlert.is_resolved == False,
        StockAlert.alert_type.in_(["low_stock", "out_of_stock"])
    ).all()
    
    # Get unique products with alerts
    products_with_alerts = []
    seen_product_ids = set()
    
    for alert in alerts:
        if alert.product_id not in seen_product_ids:
            product = db.query(Product).filter(Product.id == alert.product_id).first()
            if product:
                products_with_alerts.append(product)
                seen_product_ids.add(alert.product_id)
    
    return products_with_alerts

# Dashboard
def get_dashboard_metrics(db: Session):
    total_products = db.query(Product).count()
    
    # Count distinct products with low stock alerts
    low_stock_products = db.query(StockAlert.product_id).filter(
        StockAlert.is_resolved == False,
        StockAlert.alert_type == "low_stock"
    ).distinct().all()
    low_stock_count = len(low_stock_products)
    
    # Count distinct products with out of stock alerts
    out_of_stock_products = db.query(StockAlert.product_id).filter(
        StockAlert.is_resolved == False,
        StockAlert.alert_type == "out_of_stock"
    ).distinct().all()
    out_of_stock_count = len(out_of_stock_products)
    
    open_po_count = db.query(PurchaseOrder).filter(
        PurchaseOrder.status.in_([POStatus.draft, POStatus.submitted, POStatus.acknowledged])
    ).count()
    
    # Calculate total stock value
    stock_levels = db.query(StockLevel).all()
    total_stock_value = 0.0
    for stock in stock_levels:
        product = stock.product
        if product:
            total_stock_value += stock.quantity_on_hand * product.cost_price
    
    return {
        "total_products": total_products,
        "low_stock_count": low_stock_count,
        "out_of_stock_count": out_of_stock_count,
        "open_po_count": open_po_count,
        "total_stock_value": total_stock_value
    }

# User CRUD
def create_user(db: Session, email: str, hashed_password: str, full_name: str, role: str = "staff"):
    user = User(
        email=email,
        hashed_password=hashed_password,
        full_name=full_name,
        role=role
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user

def get_user_by_email(db: Session, email: str):
    return db.query(User).filter(User.email == email).first()

def get_user(db: Session, user_id: int):
    return db.query(User).filter(User.id == user_id).first()

