"""Sanctions screening models."""

from sqlalchemy import Column, Integer, String, ForeignKey, Text, Boolean, Numeric, DateTime
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import UUID, JSON, ARRAY
import uuid

from ..db.database import Base
from .base import TimestampMixin


class SanctionsEntity(Base, TimestampMixin):
    """Sanctions entities from OFAC, OpenSanctions, etc."""
    
    __tablename__ = "sanctions_entities"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    source = Column(String(50), nullable=False)  # "OFAC_SDN", "OFAC_CONSOLIDATED", "OPENSANCTIONS"
    external_id = Column(String(100), nullable=False)  # Source-specific ID
    
    # Entity information
    name = Column(String(500), nullable=False)
    aliases = Column(ARRAY(String(500)), nullable=True)  # Alternative names
    entity_type = Column(String(50), nullable=True)  # "individual", "entity", "vessel", etc.
    program = Column(String(100), nullable=True)  # Sanctions program
    country = Column(String(3), nullable=True)  # ISO 3166-1 alpha-3 code
    
    # Raw data from source
    raw_json = Column(JSON, nullable=True)
    
    # Relationships
    sanctions_hits = relationship("SanctionsHit", back_populates="sanctions_entity")


class SanctionsHit(Base, TimestampMixin):
    """Potential matches between suppliers and sanctions entities."""
    
    __tablename__ = "sanctions_hits"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    org_id = Column(UUID(as_uuid=True), ForeignKey("organizations.id"), nullable=False)
    supplier_id = Column(UUID(as_uuid=True), ForeignKey("suppliers.id"), nullable=False)
    sanctions_entity_id = Column(UUID(as_uuid=True), ForeignKey("sanctions_entities.id"), nullable=False)
    
    # Match scoring
    match_score = Column(Numeric(3, 2), nullable=False)  # 0.00 to 1.00
    matched_name = Column(String(500), nullable=False)  # Which name/alias matched
    
    # Review workflow
    reviewed = Column(Boolean, nullable=False, default=False)
    reviewer_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    
    # Relationships
    organization = relationship("Organization", back_populates="sanctions_hits")
    supplier = relationship("Supplier", back_populates="sanctions_hits")
    sanctions_entity = relationship("SanctionsEntity", back_populates="sanctions_hits")
    reviewer = relationship("User", back_populates="reviewed_sanctions_hits")