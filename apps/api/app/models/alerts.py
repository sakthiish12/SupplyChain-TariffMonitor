"""Alert and notification models."""

from sqlalchemy import Column, Integer, String, ForeignKey, Text, Boolean, DateTime, Enum as SQLEnum
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import UUID, JSON
import uuid
import enum

from ..db.database import Base
from .base import TimestampMixin


class AlertType(enum.Enum):
    """Alert types."""
    TARIFF_CHANGE = "tariff_change"
    SANCTION_MATCH = "sanction_match"  
    TRADE_ANOMALY = "trade_anomaly"


class AlertSeverity(enum.Enum):
    """Alert severity levels."""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class AlertStatus(enum.Enum):
    """Alert status."""
    ACTIVE = "active"
    ACKNOWLEDGED = "acknowledged"
    RESOLVED = "resolved"


class AlertRule(Base, TimestampMixin):
    """User-defined alert rules."""
    
    __tablename__ = "alert_rules"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    org_id = Column(UUID(as_uuid=True), ForeignKey("organizations.id"), nullable=False)
    
    # Rule configuration
    alert_type = Column(SQLEnum(AlertType), nullable=False)
    params_json = Column(JSON, nullable=False)  # Type-specific parameters
    channels_json = Column(JSON, nullable=False)  # Notification channels config
    enabled = Column(Boolean, nullable=False, default=True)
    
    # Relationships
    organization = relationship("Organization", back_populates="alert_rules")
    alerts = relationship("Alert", back_populates="alert_rule")


class Alert(Base, TimestampMixin):
    """Generated alerts."""
    
    __tablename__ = "alerts"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    org_id = Column(UUID(as_uuid=True), ForeignKey("organizations.id"), nullable=False)
    rule_id = Column(UUID(as_uuid=True), ForeignKey("alert_rules.id"), nullable=True)  # NULL for system alerts
    
    # Alert content
    severity = Column(SQLEnum(AlertSeverity), nullable=False)
    title = Column(String(200), nullable=False)
    body = Column(Text, nullable=False)
    payload_json = Column(JSON, nullable=True)  # Alert-specific data
    
    # Status tracking
    status = Column(SQLEnum(AlertStatus), nullable=False, default=AlertStatus.ACTIVE)
    acknowledged_by = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    acknowledged_at = Column(DateTime, nullable=True)
    
    # Relationships
    organization = relationship("Organization", back_populates="alerts")
    alert_rule = relationship("AlertRule", back_populates="alerts")
    acknowledged_by_user = relationship("User", back_populates="acknowledged_alerts")