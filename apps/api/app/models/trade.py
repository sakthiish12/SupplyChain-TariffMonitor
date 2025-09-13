"""Trade data models for UN Comtrade integration."""

from sqlalchemy import Column, Integer, String, ForeignKey, BigInteger, DateTime, Numeric
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import UUID
import uuid

from ..db.database import Base
from .base import TimestampMixin


class ComtradeSeries(Base):
    """UN Comtrade trade statistics by HS6 code."""
    
    __tablename__ = "comtrade_series"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    org_id = Column(UUID(as_uuid=True), ForeignKey("organizations.id"), nullable=False)
    
    # Trade classification
    hs6 = Column(String(6), nullable=False)  # 6-digit HS code
    reporter = Column(String(3), nullable=False)  # ISO 3166-1 alpha-3 reporter country
    partner = Column(String(3), nullable=False)  # ISO 3166-1 alpha-3 partner country
    period = Column(String(7), nullable=False)  # YYYY-MM format
    flow = Column(String(10), nullable=False)  # "import", "export", "re-export", "re-import"
    
    # Trade values
    value = Column(BigInteger, nullable=True)  # Trade value in USD
    quantity = Column(BigInteger, nullable=True)  # Quantity in reporting units
    unit = Column(String(20), nullable=True)  # Quantity unit (kg, ea, etc.)
    
    # Data provenance
    source = Column(String(50), nullable=False, default="UN_COMTRADE")
    ingested_at = Column(DateTime, nullable=False)
    
    # Relationships
    organization = relationship("Organization", back_populates="comtrade_series")