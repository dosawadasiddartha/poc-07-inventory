from pydantic import BaseModel, ConfigDict
from typing import Optional, List
from datetime import date, datetime

class SupplierBase(BaseModel):
    name: str
    supplier_code: str
    contact_email: Optional[str] = None
    payment_terms_days: int = 30
    lead_time_days: int = 7

class SupplierResponse(SupplierBase):
    id: int
    is_active: bool
    model_config = ConfigDict(from_attributes=True)

class StockLevelResponse(BaseModel):
    id: int
    product_id: int
    quantity_on_hand: int
    quantity_reserved: int
    quantity_available: int
    last_updated: datetime
    model_config = ConfigDict(from_attributes=True)

class ProductBase(BaseModel):
    name: str
    category: str
    unit_price: float
    cost_price: float
    unit_of_measure: str = "pieces"
    reorder_point: int = 10
    reorder_quantity: int = 50
    supplier_id: Optional[int] = None

class ProductCreate(ProductBase):
    pass

class ProductResponse(ProductBase):
    id: int
    sku: str
    created_at: datetime
    stock_level: Optional[StockLevelResponse] = None
    supplier: Optional[SupplierResponse] = None
    model_config = ConfigDict(from_attributes=True)

class StockMovementBase(BaseModel):
    movement_type: str
    quantity: int
    reference_number: Optional[str] = None
    notes: Optional[str] = None

class StockMovementCreate(StockMovementBase):
    pass

class StockMovementResponse(StockMovementBase):
    id: int
    product_id: int
    recorded_at: datetime
    recorded_by: str
    model_config = ConfigDict(from_attributes=True)

class StockAlertResponse(BaseModel):
    id: int
    product_id: int
    alert_type: str
    message: str
    is_resolved: bool
    triggered_at: datetime
    model_config = ConfigDict(from_attributes=True)

class POItemBase(BaseModel):
    product_id: int
    quantity_ordered: int
    unit_cost: float

class POItemCreate(POItemBase):
    pass

class POItemResponse(POItemBase):
    id: int
    po_id: int
    quantity_received: Optional[int] = None
    model_config = ConfigDict(from_attributes=True)

class PurchaseOrderBase(BaseModel):
    supplier_id: int
    order_date: date
    expected_delivery: Optional[date] = None
    items: List[POItemCreate]

class PurchaseOrderCreate(PurchaseOrderBase):
    pass

class PurchaseOrderResponse(BaseModel):
    id: int
    po_number: str
    supplier_id: int
    status: str
    total_amount: float
    order_date: date
    expected_delivery: Optional[date] = None
    received_date: Optional[date] = None
    created_at: datetime
    items: List[POItemResponse] = []
    supplier: Optional[SupplierResponse] = None
    model_config = ConfigDict(from_attributes=True)

class DashboardResponse(BaseModel):
    total_products: int
    low_stock_count: int
    out_of_stock_count: int
    open_po_count: int
    total_stock_value: float

class UserBase(BaseModel):
    email: str
    full_name: str
    role: str = "staff"

class UserCreate(UserBase):
    password: str

class UserResponse(UserBase):
    id: int
    is_active: bool
    model_config = ConfigDict(from_attributes=True)

class LoginRequest(BaseModel):
    email: str
    password: str

class TokenResponse(BaseModel):
    access_token: str
    token_type: str
