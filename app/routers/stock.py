from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.database import get_db
from app.schemas import ProductResponse
from app import crud

router = APIRouter(prefix="/api/v1/stock", tags=["stock"])

@router.get("/low-alerts", response_model=list[ProductResponse])
def get_low_alerts(db: Session = Depends(get_db)):
    products = crud.get_low_stock_alerts(db)
    return products
