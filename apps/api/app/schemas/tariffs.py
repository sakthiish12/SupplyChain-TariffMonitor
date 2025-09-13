"""Tariff API schemas."""

from datetime import date
from decimal import Decimal
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, Field


class TariffBase(BaseModel):
    """Base tariff schema."""
    hs_code: str = Field(..., description="Harmonized System code")
    description: str = Field(..., description="Product description")
    rate_type: str = Field(..., description="Rate type: ad_valorem, specific, or mixed")
    ad_valorem_rate: Optional[Decimal] = Field(None, description="Percentage rate")
    specific_rate: Optional[Decimal] = Field(None, description="Dollar amount per unit")
    unit: Optional[str] = Field(None, description="Unit for specific rate")
    start_date: date = Field(..., description="Effective start date")
    end_date: Optional[date] = Field(None, description="Effective end date")
    legal_ref: Optional[str] = Field(None, description="Legal reference")


class TariffResponse(TariffBase):
    """Tariff response schema."""
    id: UUID
    tariff_version_id: UUID
    
    class Config:
        from_attributes = True


class TariffVersion(BaseModel):
    """Tariff version schema."""
    id: UUID
    source: str
    version_date: date
    notes: Optional[str] = None
    
    class Config:
        from_attributes = True


class TariffDiff(BaseModel):
    """Tariff rate change comparison."""
    hs_code: str
    description: str
    old_rate: Optional[dict] = None
    new_rate: Optional[dict] = None
    change_type: str = Field(..., description="added, removed, modified, or unchanged")
    effective_date: date


class TariffSearchResponse(BaseModel):
    """Tariff search results."""
    results: list[TariffResponse]
    total: int
    page: int
    per_page: int


class TariffStatsResponse(BaseModel):
    """Tariff statistics."""
    total_tariffs: int
    active_tariffs: int
    latest_version_date: Optional[date]
    rate_types: dict[str, int]
    hs_chapters: dict[str, int]