"""ETL job tracking models."""

from sqlalchemy import Column, String, DateTime, Text, Enum as SQLEnum
from sqlalchemy.dialects.postgresql import UUID
import uuid
import enum

from ..db.database import Base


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