"""Authentication and organization models."""

from sqlalchemy import Column, Integer, String, ForeignKey, Text
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import UUID
import uuid

from ..db.database import Base
from .base import TimestampMixin


class Organization(Base, TimestampMixin):
    """Organization/tenant model."""
    
    __tablename__ = "organizations"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(255), nullable=False)
    
    # Relationships
    users = relationship("User", back_populates="organization")
    suppliers = relationship("Supplier", back_populates="organization")
    products = relationship("Product", back_populates="organization")
    sku_hs_maps = relationship("SkuHsMap", back_populates="organization")
    comtrade_series = relationship("ComtradeSeries", back_populates="organization")
    sanctions_hits = relationship("SanctionsHit", back_populates="organization")
    alert_rules = relationship("AlertRule", back_populates="organization")
    alerts = relationship("Alert", back_populates="organization")


class User(Base, TimestampMixin):
    """User model."""
    
    __tablename__ = "users"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    org_id = Column(UUID(as_uuid=True), ForeignKey("organizations.id"), nullable=False)
    email = Column(String(255), nullable=False, unique=True)
    role = Column(String(50), nullable=False, default="viewer")  # admin, analyst, viewer
    
    # External auth provider ID (Clerk, Auth0, etc.)
    external_id = Column(String(255), unique=True, nullable=True)
    
    # Relationships
    organization = relationship("Organization", back_populates="users")
    reviewed_sanctions_hits = relationship("SanctionsHit", back_populates="reviewer", foreign_keys="SanctionsHit.reviewer_id")
    acknowledged_alerts = relationship("Alert", back_populates="acknowledged_by_user", foreign_keys="Alert.acknowledged_by")