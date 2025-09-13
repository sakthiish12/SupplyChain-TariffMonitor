"""Database models for HTS ETL pipeline.

These models mirror the ones in the API app but are standalone for the ETL workers.
"""

import uuid
import enum
from datetime import datetime, date
from sqlalchemy import Column, String, Text, Numeric, Date, DateTime, ForeignKey, Enum as SQLEnum
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship

Base = declarative_base()


class JobStatus(enum.Enum):
    """ETL job status."""
    SCHEDULED = "scheduled"
    RUNNING = "running" 
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class JobRun(Base):
    """ETL job execution tracking."""
    
    __tablename__ = "job_runs"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    job_name = Column(String(100), nullable=False)  # "fetch_hts", "fetch_ofac", etc.
    
    # Scheduling and execution
    scheduled_for = Column(DateTime, nullable=False)
    started_at = Column(DateTime, nullable=True)
    finished_at = Column(DateTime, nullable=True)
    
    # Status and logging
    status = Column(SQLEnum(JobStatus), nullable=False, default=JobStatus.SCHEDULED)
    message = Column(Text, nullable=True)  # Success message or error details


class TariffVersion(Base):
    """Tariff version tracking for HTS dataset releases."""
    
    __tablename__ = "tariff_versions"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    source = Column(String(100), nullable=False, default="USITC_HTS")
    version_date = Column(Date, nullable=False)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    tariffs = relationship("Tariff", back_populates="tariff_version")


class Tariff(Base):
    """Individual tariff entries from HTS."""
    
    __tablename__ = "tariffs"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tariff_version_id = Column(UUID(as_uuid=True), ForeignKey("tariff_versions.id"), nullable=False)
    
    # HTS classification
    hs_code = Column(String(20), nullable=False)  # Up to 10-digit HTS code
    description = Column(Text, nullable=False)
    
    # Tariff rate information
    rate_type = Column(String(50), nullable=False)  # "ad_valorem", "specific", "mixed"
    ad_valorem_rate = Column(Numeric(5, 2), nullable=True)  # Percentage (e.g., 15.50%)
    specific_rate = Column(Numeric(10, 2), nullable=True)  # Dollar amount per unit
    unit = Column(String(50), nullable=True)  # Unit for specific rate (kg, ea, etc.)
    
    # Validity period
    start_date = Column(Date, nullable=False)
    end_date = Column(Date, nullable=True)  # NULL means currently active
    
    # Legal reference
    legal_ref = Column(String(200), nullable=True)
    
    # Relationships
    tariff_version = relationship("TariffVersion", back_populates="tariffs")