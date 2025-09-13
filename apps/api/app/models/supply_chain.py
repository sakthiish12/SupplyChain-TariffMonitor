"""Supply chain related models - suppliers, products, HS code mappings."""

from sqlalchemy import Column, Integer, String, ForeignKey, Text, Numeric, DateTime
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import UUID, JSON
import uuid

from ..db.database import Base
from .base import TimestampMixin


class Supplier(Base, TimestampMixin):
    """Supplier/vendor model."""
    
    __tablename__ = "suppliers"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    org_id = Column(UUID(as_uuid=True), ForeignKey("organizations.id"), nullable=False)
    legal_name = Column(String(500), nullable=False)
    country = Column(String(3), nullable=True)  # ISO 3166-1 alpha-3 code
    
    # Additional metadata
    extra_json = Column(JSON, nullable=True)
    
    # Relationships
    organization = relationship("Organization", back_populates="suppliers")
    products = relationship("Product", back_populates="supplier")
    sanctions_hits = relationship("SanctionsHit", back_populates="supplier")


class Product(Base, TimestampMixin):
    """Product/SKU model."""
    
    __tablename__ = "products"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    org_id = Column(UUID(as_uuid=True), ForeignKey("organizations.id"), nullable=False)
    sku = Column(String(100), nullable=False)
    name = Column(String(500), nullable=False)
    supplier_id = Column(UUID(as_uuid=True), ForeignKey("suppliers.id"), nullable=True)
    
    # Relationships
    organization = relationship("Organization", back_populates="products")
    supplier = relationship("Supplier", back_populates="products")
    sku_hs_maps = relationship("SkuHsMap", back_populates="product")


class SkuHsMap(Base, TimestampMixin):
    """Mapping between SKUs and HS codes."""
    
    __tablename__ = "sku_hs_map"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    org_id = Column(UUID(as_uuid=True), ForeignKey("organizations.id"), nullable=False)
    sku = Column(String(100), nullable=False)
    hs_code = Column(String(20), nullable=False)  # Up to 10-digit HS code
    hs_level = Column(Integer, nullable=False)  # 2, 4, 6, 8, or 10 digit level
    confidence = Column(Numeric(3, 2), nullable=True)  # 0.00 to 1.00
    notes = Column(Text, nullable=True)
    
    # Product reference (optional - can map SKUs without product records)
    product_id = Column(UUID(as_uuid=True), ForeignKey("products.id"), nullable=True)
    
    # Relationships
    organization = relationship("Organization", back_populates="sku_hs_maps")
    product = relationship("Product", back_populates="sku_hs_maps")