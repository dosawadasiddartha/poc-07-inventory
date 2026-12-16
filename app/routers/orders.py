from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.database import get_db
from app.schemas import PurchaseOrderResponse, PurchaseOrderCreate
from app import crud

router = APIRouter(prefix="/api/v1/orders", tags=["orders"])

@router.post("", status_code=201, response_model=PurchaseOrderResponse)
def create_purchase_order(po: PurchaseOrderCreate, db: Session = Depends(get_db)):
    db_po = crud.create_purchase_order(db, po)
    return db_po

@router.get("", response_model=list[PurchaseOrderResponse])
def list_purchase_orders(status: str = None, db: Session = Depends(get_db)):
    pos = crud.get_purchase_orders(db, status=status)
    return pos

@router.get("/{po_id}", response_model=PurchaseOrderResponse)
def get_purchase_order(po_id: int, db: Session = Depends(get_db)):
    po = crud.get_purchase_order(db, po_id)
    if not po:
        raise HTTPException(status_code=404, detail="Purchase order not found")
    return po

@router.patch("/{po_id}/receive", response_model=PurchaseOrderResponse)
def receive_purchase_order(po_id: int, db: Session = Depends(get_db)):
    po = crud.receive_purchase_order(db, po_id)
    if not po:
        raise HTTPException(status_code=404, detail="Purchase order not found")
    return po
