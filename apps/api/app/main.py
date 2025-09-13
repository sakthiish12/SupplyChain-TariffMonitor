"""FastAPI application entry point."""

import os
from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from .db.database import get_db, engine
from .models import Base

# Create tables (in production, use Alembic migrations)
if os.getenv("ENVIRONMENT") == "development":
    Base.metadata.create_all(bind=engine)

# Create FastAPI app
app = FastAPI(
    title="Supply Chain & Tariff Monitor API",
    description="API for monitoring tariffs, sanctions, and trade data",
    version="0.1.0"
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],  # Next.js dev server
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
async def root():
    """Root endpoint."""
    return {"message": "Supply Chain & Tariff Monitor API"}


@app.get("/healthz")
async def health_check(db: Session = Depends(get_db)):
    """Health check endpoint."""
    try:
        # Test database connection
        db.execute("SELECT 1")
        return {"status": "healthy", "database": "connected"}
    except Exception as e:
        return {"status": "unhealthy", "database": f"error: {str(e)}"}


# Include route modules
from .routes import tariffs
app.include_router(tariffs.router, prefix="/api/v1", tags=["tariffs"])

# TODO: Add remaining route modules
# from .routes import suppliers, sanctions, comtrade, alerts, admin
# app.include_router(suppliers.router, prefix="/api/v1", tags=["suppliers"])
# app.include_router(sanctions.router, prefix="/api/v1", tags=["sanctions"])
# app.include_router(comtrade.router, prefix="/api/v1", tags=["trade"])
# app.include_router(alerts.router, prefix="/api/v1", tags=["alerts"])
# app.include_router(admin.router, prefix="/api/v1/admin", tags=["admin"])