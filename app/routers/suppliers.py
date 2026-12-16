from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.database import get_db
from app.schemas import ProductResponse, SupplierBase, SupplierResponse
from app import crud

router = APIRouter(prefix="/api/v1/suppliers", tags=["suppliers"])

@router.post("", status_code=201, response_model=SupplierResponse)
def create_supplier(supplier: SupplierBase, db: Session = Depends(get_db)):
    if any(s.supplier_code == supplier.supplier_code for s in crud.get_suppliers(db)):
        raise HTTPException(status_code=409, detail="Supplier code already exists")
    return crud.create_supplier(db, **supplier.model_dump())

@router.get("", response_model=list[SupplierResponse])
def list_suppliers(db: Session = Depends(get_db)):
    return crud.get_suppliers(db)

@router.get("/{supplier_id}/catalog", response_model=list[ProductResponse])
def get_supplier_catalog(supplier_id: int, db: Session = Depends(get_db)):
    supplier = crud.get_supplier(db, supplier_id)
    if not supplier:
        raise HTTPException(status_code=404, detail="Supplier not found")
    return supplier.products
