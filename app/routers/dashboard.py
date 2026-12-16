from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.database import get_db
from app.schemas import DashboardResponse
from app import crud

router = APIRouter(prefix="/api/v1", tags=["dashboard"])

@router.get("/dashboard", response_model=DashboardResponse)
def get_dashboard(db: Session = Depends(get_db)):
    metrics = crud.get_dashboard_metrics(db)
    return DashboardResponse(**metrics)
