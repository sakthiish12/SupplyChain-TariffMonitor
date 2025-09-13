"""Tariff API endpoints."""

from datetime import date
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import and_, func, or_
from sqlalchemy.orm import Session

from ..db.database import get_db
from ..models.tariffs import Tariff, TariffVersion
from ..schemas.tariffs import (
    TariffResponse,
    TariffDiff,
    TariffSearchResponse,
    TariffStatsResponse,
    TariffVersion as TariffVersionSchema,
)

router = APIRouter()


@router.get("/orgs/{org_id}/tariffs", response_model=TariffSearchResponse)
async def search_tariffs(
    org_id: UUID,
    hs_code: Optional[str] = Query(None, description="HS code pattern to search"),
    description: Optional[str] = Query(None, description="Description text to search"),
    rate_type: Optional[str] = Query(None, description="Rate type filter"),
    active_only: bool = Query(True, description="Show only active tariffs"),
    as_of_date: Optional[date] = Query(None, description="Query tariffs as of specific date"),
    page: int = Query(1, ge=1, description="Page number"),
    per_page: int = Query(50, ge=1, le=500, description="Items per page"),
    db: Session = Depends(get_db)
):
    """Search tariffs with filters and pagination."""
    
    # Use current date if not specified
    query_date = as_of_date or date.today()
    
    # Build base query
    query = db.query(Tariff).join(TariffVersion)
    
    # Apply date filter for active tariffs
    if active_only:
        query = query.filter(
            and_(
                Tariff.start_date <= query_date,
                or_(Tariff.end_date.is_(None), Tariff.end_date >= query_date)
            )
        )
    
    # Apply search filters
    if hs_code:
        query = query.filter(Tariff.hs_code.ilike(f"%{hs_code}%"))
    
    if description:
        query = query.filter(Tariff.description.ilike(f"%{description}%"))
    
    if rate_type:
        query = query.filter(Tariff.rate_type == rate_type)
    
    # Get total count
    total = query.count()
    
    # Apply pagination
    offset = (page - 1) * per_page
    results = query.offset(offset).limit(per_page).all()
    
    return TariffSearchResponse(
        results=results,
        total=total,
        page=page,
        per_page=per_page
    )


@router.get("/orgs/{org_id}/tariffs/{hs_code}", response_model=TariffResponse)
async def get_current_tariff(
    org_id: UUID,
    hs_code: str,
    as_of_date: Optional[date] = Query(None, description="Query tariff as of specific date"),
    db: Session = Depends(get_db)
):
    """Get current tariff rate for a specific HS code."""
    
    # Use current date if not specified
    query_date = as_of_date or date.today()
    
    # Query for active tariff
    tariff = db.query(Tariff).filter(
        and_(
            Tariff.hs_code == hs_code,
            Tariff.start_date <= query_date,
            or_(Tariff.end_date.is_(None), Tariff.end_date >= query_date)
        )
    ).order_by(Tariff.start_date.desc()).first()
    
    if not tariff:
        raise HTTPException(
            status_code=404, 
            detail=f"No active tariff found for HS code {hs_code}"
        )
    
    return tariff


@router.get("/orgs/{org_id}/tariffs/{hs_code}/diff", response_model=list[TariffDiff])
async def get_tariff_changes(
    org_id: UUID,
    hs_code: str,
    from_date: date = Query(..., description="Start date for comparison"),
    to_date: date = Query(..., description="End date for comparison"),
    db: Session = Depends(get_db)
):
    """Get tariff rate changes between two dates."""
    
    # Get tariffs within the date range
    tariffs = db.query(Tariff).filter(
        and_(
            Tariff.hs_code == hs_code,
            or_(
                and_(Tariff.start_date <= to_date, Tariff.start_date >= from_date),
                and_(Tariff.end_date <= to_date, Tariff.end_date >= from_date),
                and_(Tariff.start_date <= from_date, 
                     or_(Tariff.end_date.is_(None), Tariff.end_date >= to_date))
            )
        )
    ).order_by(Tariff.start_date).all()
    
    if not tariffs:
        raise HTTPException(
            status_code=404,
            detail=f"No tariff data found for HS code {hs_code} in the specified date range"
        )
    
    # Build diff response
    diffs = []
    for i, tariff in enumerate(tariffs):
        if i == 0:
            # First tariff in range
            change_type = "baseline"
        else:
            prev_tariff = tariffs[i-1]
            if (tariff.ad_valorem_rate != prev_tariff.ad_valorem_rate or 
                tariff.specific_rate != prev_tariff.specific_rate):
                change_type = "modified"
            else:
                change_type = "unchanged"
        
        diff = TariffDiff(
            hs_code=tariff.hs_code,
            description=tariff.description,
            old_rate={
                "ad_valorem_rate": float(tariffs[i-1].ad_valorem_rate) if i > 0 and tariffs[i-1].ad_valorem_rate else None,
                "specific_rate": float(tariffs[i-1].specific_rate) if i > 0 and tariffs[i-1].specific_rate else None,
                "unit": tariffs[i-1].unit if i > 0 else None
            } if i > 0 else None,
            new_rate={
                "ad_valorem_rate": float(tariff.ad_valorem_rate) if tariff.ad_valorem_rate else None,
                "specific_rate": float(tariff.specific_rate) if tariff.specific_rate else None,
                "unit": tariff.unit
            },
            change_type=change_type,
            effective_date=tariff.start_date
        )
        diffs.append(diff)
    
    return diffs


@router.get("/orgs/{org_id}/tariffs/stats", response_model=TariffStatsResponse)
async def get_tariff_statistics(
    org_id: UUID,
    db: Session = Depends(get_db)
):
    """Get tariff database statistics."""
    
    today = date.today()
    
    # Total tariffs
    total_tariffs = db.query(func.count(Tariff.id)).scalar()
    
    # Active tariffs
    active_tariffs = db.query(func.count(Tariff.id)).filter(
        and_(
            Tariff.start_date <= today,
            or_(Tariff.end_date.is_(None), Tariff.end_date >= today)
        )
    ).scalar()
    
    # Latest version date
    latest_version = db.query(func.max(TariffVersion.version_date)).scalar()
    
    # Rate types distribution
    rate_types = db.query(
        Tariff.rate_type,
        func.count(Tariff.id).label('count')
    ).filter(
        and_(
            Tariff.start_date <= today,
            or_(Tariff.end_date.is_(None), Tariff.end_date >= today)
        )
    ).group_by(Tariff.rate_type).all()
    
    rate_types_dict = {rt[0]: rt[1] for rt in rate_types}
    
    # HS chapters (first 2 digits)
    hs_chapters = db.query(
        func.substr(Tariff.hs_code, 1, 2).label('chapter'),
        func.count(Tariff.id).label('count')
    ).filter(
        and_(
            Tariff.start_date <= today,
            or_(Tariff.end_date.is_(None), Tariff.end_date >= today)
        )
    ).group_by(func.substr(Tariff.hs_code, 1, 2)).all()
    
    hs_chapters_dict = {hc[0]: hc[1] for hc in hs_chapters}
    
    return TariffStatsResponse(
        total_tariffs=total_tariffs or 0,
        active_tariffs=active_tariffs or 0,
        latest_version_date=latest_version,
        rate_types=rate_types_dict,
        hs_chapters=hs_chapters_dict
    )


@router.get("/tariff-versions", response_model=list[TariffVersionSchema])
async def get_tariff_versions(
    limit: int = Query(10, ge=1, le=50, description="Number of versions to return"),
    db: Session = Depends(get_db)
):
    """Get recent tariff versions."""
    
    versions = db.query(TariffVersion).order_by(
        TariffVersion.version_date.desc()
    ).limit(limit).all()
    
    return versions