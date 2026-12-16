from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.database import Base, engine
from app.routers import products, orders, dashboard, suppliers
from app.routers import stock

# Create all tables
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="POC-07 Inventory Management",
    description="Phase 1: Full-Stack CRUD Inventory System",
    version="1.0.0"
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(products.router)
app.include_router(orders.router)
app.include_router(dashboard.router)
app.include_router(suppliers.router)
app.include_router(stock.router)

@app.get("/", tags=["health"])
def read_root():
    return {
        "message": "POC-07 Inventory Management API",
        "version": "1.0.0",
        "phase": "Phase 1: Full-Stack CRUD"
    }

@app.get("/health", tags=["health"])
def health_check():
    return {"status": "healthy"}
