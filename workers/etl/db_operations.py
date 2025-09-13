"""Database operations for HTS ETL pipeline."""

import logging
from datetime import datetime, date
from typing import List, Dict, Any, Optional
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy import and_, or_
from .database import get_db_session
from .models import TariffVersion, Tariff, JobRun, JobStatus

logger = logging.getLogger(__name__)


class HTSDatabase:
    """Database operations for HTS tariff data."""
    
    def __init__(self):
        self.batch_size = 1000
    
    def create_tariff_version(self, source: str = "USITC_HTS", version_date: date = None, notes: str = None) -> str:
        """
        Create a new tariff version record.
        
        Args:
            source: Data source identifier
            version_date: Version date
            notes: Optional notes
            
        Returns:
            UUID of created tariff version
        """
        if version_date is None:
            version_date = date.today()
            
        try:
            with get_db_session() as session:
                # Check if version already exists
                existing = session.query(TariffVersion).filter(
                    and_(
                        TariffVersion.source == source,
                        TariffVersion.version_date == version_date
                    )
                ).first()
                
                if existing:
                    logger.info(f"Tariff version already exists: {existing.id}")
                    return str(existing.id)
                
                # Create new version
                tariff_version = TariffVersion(
                    source=source,
                    version_date=version_date,
                    notes=notes
                )
                
                session.add(tariff_version)
                session.flush()  # Get the ID
                
                logger.info(f"Created tariff version: {tariff_version.id}")
                return str(tariff_version.id)
                
        except SQLAlchemyError as e:
            logger.error(f"Error creating tariff version: {e}")
            raise
    
    def insert_tariffs_batch(self, tariff_version_id: str, tariff_data: List[Dict[str, Any]]) -> int:
        """
        Insert tariff data in batches.
        
        Args:
            tariff_version_id: UUID of tariff version
            tariff_data: List of cleaned tariff records
            
        Returns:
            Number of records inserted
        """
        total_inserted = 0
        
        try:
            # Process data in batches
            for i in range(0, len(tariff_data), self.batch_size):
                batch = tariff_data[i:i + self.batch_size]
                inserted = self._insert_tariff_batch(tariff_version_id, batch)
                total_inserted += inserted
                logger.info(f"Inserted batch {i//self.batch_size + 1}: {inserted} records")
                
            logger.info(f"Total tariff records inserted: {total_inserted}")
            return total_inserted
            
        except Exception as e:
            logger.error(f"Error inserting tariffs: {e}")
            raise
    
    def _insert_tariff_batch(self, tariff_version_id: str, batch: List[Dict[str, Any]]) -> int:
        """Insert a single batch of tariff records."""
        try:
            with get_db_session() as session:
                tariffs = []
                
                for record in batch:
                    tariff = Tariff(
                        tariff_version_id=tariff_version_id,
                        hs_code=record["hs_code"],
                        description=record["description"],
                        rate_type=record["rate_type"],
                        ad_valorem_rate=record.get("ad_valorem_rate"),
                        specific_rate=record.get("specific_rate"),
                        unit=record.get("unit"),
                        start_date=record["start_date"],
                        end_date=record.get("end_date"),
                        legal_ref=record.get("legal_ref", "19 USC 1202")
                    )
                    tariffs.append(tariff)
                
                session.add_all(tariffs)
                session.flush()
                
                return len(tariffs)
                
        except SQLAlchemyError as e:
            logger.error(f"Error inserting tariff batch: {e}")
            raise
    
    def cleanup_old_versions(self, keep_versions: int = 5) -> int:
        """
        Clean up old tariff versions, keeping only the most recent ones.
        
        Args:
            keep_versions: Number of versions to keep
            
        Returns:
            Number of versions deleted
        """
        try:
            with get_db_session() as session:
                # Get all versions ordered by date (newest first)
                versions = session.query(TariffVersion).order_by(
                    TariffVersion.version_date.desc()
                ).all()
                
                if len(versions) <= keep_versions:
                    logger.info("No old versions to cleanup")
                    return 0
                
                # Delete old versions
                old_versions = versions[keep_versions:]
                deleted_count = 0
                
                for version in old_versions:
                    # Delete associated tariffs first
                    session.query(Tariff).filter(
                        Tariff.tariff_version_id == version.id
                    ).delete()
                    
                    # Delete version
                    session.delete(version)
                    deleted_count += 1
                    
                logger.info(f"Cleaned up {deleted_count} old tariff versions")
                return deleted_count
                
        except SQLAlchemyError as e:
            logger.error(f"Error cleaning up old versions: {e}")
            raise
    
    def get_latest_version(self) -> Optional[TariffVersion]:
        """Get the latest tariff version."""
        try:
            with get_db_session() as session:
                return session.query(TariffVersion).order_by(
                    TariffVersion.version_date.desc()
                ).first()
        except SQLAlchemyError as e:
            logger.error(f"Error getting latest version: {e}")
            return None
    
    def get_tariff_count(self, tariff_version_id: str = None) -> int:
        """Get count of tariff records."""
        try:
            with get_db_session() as session:
                query = session.query(Tariff)
                
                if tariff_version_id:
                    query = query.filter(Tariff.tariff_version_id == tariff_version_id)
                    
                return query.count()
                
        except SQLAlchemyError as e:
            logger.error(f"Error getting tariff count: {e}")
            return 0
    
    def search_tariffs(self, hs_code_pattern: str = None, limit: int = 10) -> List[Tariff]:
        """Search tariffs by HTS code pattern."""
        try:
            with get_db_session() as session:
                query = session.query(Tariff)
                
                if hs_code_pattern:
                    query = query.filter(Tariff.hs_code.like(f"{hs_code_pattern}%"))
                    
                return query.limit(limit).all()
                
        except SQLAlchemyError as e:
            logger.error(f"Error searching tariffs: {e}")
            return []


class JobTracker:
    """Job execution tracking."""
    
    def create_job_run(self, job_name: str, scheduled_for: datetime = None) -> str:
        """Create a new job run record."""
        if scheduled_for is None:
            scheduled_for = datetime.utcnow()
            
        try:
            with get_db_session() as session:
                job_run = JobRun(
                    job_name=job_name,
                    scheduled_for=scheduled_for,
                    status=JobStatus.SCHEDULED
                )
                
                session.add(job_run)
                session.flush()
                
                logger.info(f"Created job run: {job_run.id} for {job_name}")
                return str(job_run.id)
                
        except SQLAlchemyError as e:
            logger.error(f"Error creating job run: {e}")
            raise
    
    def start_job(self, job_run_id: str) -> None:
        """Mark job as started."""
        try:
            with get_db_session() as session:
                job_run = session.query(JobRun).filter(JobRun.id == job_run_id).first()
                
                if job_run:
                    job_run.status = JobStatus.RUNNING
                    job_run.started_at = datetime.utcnow()
                    logger.info(f"Started job: {job_run_id}")
                    
        except SQLAlchemyError as e:
            logger.error(f"Error starting job: {e}")
            raise
    
    def complete_job(self, job_run_id: str, message: str = None) -> None:
        """Mark job as completed."""
        try:
            with get_db_session() as session:
                job_run = session.query(JobRun).filter(JobRun.id == job_run_id).first()
                
                if job_run:
                    job_run.status = JobStatus.COMPLETED
                    job_run.finished_at = datetime.utcnow()
                    job_run.message = message
                    logger.info(f"Completed job: {job_run_id}")
                    
        except SQLAlchemyError as e:
            logger.error(f"Error completing job: {e}")
            raise
    
    def fail_job(self, job_run_id: str, error_message: str) -> None:
        """Mark job as failed."""
        try:
            with get_db_session() as session:
                job_run = session.query(JobRun).filter(JobRun.id == job_run_id).first()
                
                if job_run:
                    job_run.status = JobStatus.FAILED
                    job_run.finished_at = datetime.utcnow()
                    job_run.message = error_message
                    logger.error(f"Failed job: {job_run_id} - {error_message}")
                    
        except SQLAlchemyError as e:
            logger.error(f"Error failing job: {e}")
            raise
    
    def get_recent_jobs(self, limit: int = 10) -> List[JobRun]:
        """Get recent job runs."""
        try:
            with get_db_session() as session:
                return session.query(JobRun).order_by(
                    JobRun.scheduled_for.desc()
                ).limit(limit).all()
                
        except SQLAlchemyError as e:
            logger.error(f"Error getting recent jobs: {e}")
            return []