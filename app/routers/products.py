from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.database import get_db
from app.schemas import ProductResponse, ProductCreate, StockMovementCreate
from app import crud

router = APIRouter(prefix="/api/v1/products", tags=["products"])

@router.post("", status_code=201, response_model=ProductResponse)
def create_product(product: ProductCreate, db: Session = Depends(get_db)):
    db_product = crud.create_product(db, product, supplier_id=product.supplier_id)
    return db_product

@router.get("", response_model=list[ProductResponse])
def list_products(category: str = None, db: Session = Depends(get_db)):
    products = crud.get_products(db, category=category)
    return products

@router.get("/{product_id}", response_model=ProductResponse)
def get_product(product_id: int, db: Session = Depends(get_db)):
    product = crud.get_product(db, product_id)
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    return product

@router.patch("/{product_id}/stock", response_model=ProductResponse)
def update_product_stock(product_id: int, movement: StockMovementCreate, db: Session = Depends(get_db)):
    product = crud.update_product_stock(db, product_id, movement)
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    return product
