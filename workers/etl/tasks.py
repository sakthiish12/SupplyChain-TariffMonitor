"""Celery tasks for HTS ETL pipeline."""

import logging
from datetime import datetime, date
from typing import Dict, Any
from celery import Task
from .celery_app import app
from .hts_ingest import HTSDataFetcher
from .data_processor import HTSDataProcessor
from .db_operations import HTSDatabase, JobTracker
from .database import test_db_connection

logger = logging.getLogger(__name__)


class ETLTask(Task):
    """Base class for ETL tasks with error handling and logging."""
    
    def on_failure(self, exc, task_id, args, kwargs, einfo):
        """Handle task failure."""
        logger.error(f"Task {self.name} failed: {exc}")
        
        # Try to update job status in database
        try:
            if 'job_run_id' in kwargs:
                job_tracker = JobTracker()
                job_tracker.fail_job(kwargs['job_run_id'], str(exc))
        except Exception as e:
            logger.error(f"Failed to update job status: {e}")
    
    def on_success(self, retval, task_id, args, kwargs):
        """Handle task success."""
        logger.info(f"Task {self.name} completed successfully")


@app.task(bind=True, base=ETLTask, name="hts_etl.fetch_and_process")
def fetch_and_process_hts_data(self, job_run_id: str = None, cleanup_old: bool = True) -> Dict[str, Any]:
    """
    Main task to fetch and process HTS tariff data.
    
    Args:
        job_run_id: Optional job run ID for tracking
        cleanup_old: Whether to cleanup old versions after processing
        
    Returns:
        Dictionary with processing results
    """
    start_time = datetime.utcnow()
    job_tracker = JobTracker()
    
    # Create job run if not provided
    if not job_run_id:
        job_run_id = job_tracker.create_job_run("fetch_hts", start_time)
    
    try:
        # Start job tracking
        job_tracker.start_job(job_run_id)
        
        logger.info("Starting HTS data ETL process")
        
        # Test database connection
        if not test_db_connection():
            raise Exception("Database connection failed")
        
        # Step 1: Fetch raw data
        logger.info("Step 1: Fetching HTS data")
        fetcher = HTSDataFetcher()
        raw_data = fetcher.fetch_hts_data()
        
        if not raw_data:
            raise Exception("No HTS data fetched")
            
        logger.info(f"Fetched {len(raw_data)} raw HTS records")
        
        # Step 2: Process and clean data
        logger.info("Step 2: Processing and cleaning data")
        processor = HTSDataProcessor()
        processed_data = processor.process_hts_data(raw_data)
        
        if not processed_data:
            raise Exception("No valid records after processing")
            
        processing_stats = processor.get_processing_stats()
        logger.info(f"Processing complete: {processing_stats}")
        
        # Step 3: Create tariff version
        logger.info("Step 3: Creating tariff version")
        db = HTSDatabase()
        tariff_version_id = db.create_tariff_version(
            source="USITC_HTS",
            version_date=date.today(),
            notes=f"ETL run {job_run_id}: {len(processed_data)} records processed"
        )
        
        # Step 4: Insert data into database
        logger.info("Step 4: Inserting data into database")
        records_inserted = db.insert_tariffs_batch(tariff_version_id, processed_data)
        
        # Step 5: Cleanup old versions (optional)
        deleted_versions = 0
        if cleanup_old:
            logger.info("Step 5: Cleaning up old versions")
            deleted_versions = db.cleanup_old_versions(keep_versions=5)
        
        # Calculate processing time
        end_time = datetime.utcnow()
        processing_time = (end_time - start_time).total_seconds()
        
        # Prepare results
        results = {
            "job_run_id": job_run_id,
            "tariff_version_id": tariff_version_id,
            "records_fetched": len(raw_data),
            "records_processed": len(processed_data),
            "records_inserted": records_inserted,
            "deleted_versions": deleted_versions,
            "processing_time_seconds": processing_time,
            "processing_stats": processing_stats,
            "status": "success"
        }
        
        # Mark job as completed
        success_message = f"Successfully processed {records_inserted} HTS records in {processing_time:.2f}s"
        job_tracker.complete_job(job_run_id, success_message)
        
        logger.info(f"HTS ETL completed: {results}")
        return results
        
    except Exception as e:
        # Mark job as failed
        job_tracker.fail_job(job_run_id, str(e))
        logger.error(f"HTS ETL failed: {e}")
        raise


@app.task(bind=True, base=ETLTask, name="hts_etl.test_pipeline")
def test_hts_pipeline(self) -> Dict[str, Any]:
    """
    Test the HTS ETL pipeline with sample data.
    
    Returns:
        Dictionary with test results
    """
    logger.info("Starting HTS pipeline test")
    
    try:
        # Test database connection
        if not test_db_connection():
            return {"status": "failed", "error": "Database connection failed"}
        
        # Create test job
        job_tracker = JobTracker()
        job_run_id = job_tracker.create_job_run("test_hts_pipeline")
        
        # Run the main ETL process
        result = fetch_and_process_hts_data(job_run_id=job_run_id, cleanup_old=False)
        
        # Verify data was inserted
        db = HTSDatabase()
        total_count = db.get_tariff_count()
        latest_version = db.get_latest_version()
        
        # Search for some sample records
        sample_records = db.search_tariffs("0101", limit=5)
        
        test_results = {
            "status": "success",
            "etl_results": result,
            "total_tariff_count": total_count,
            "latest_version": {
                "id": str(latest_version.id) if latest_version else None,
                "version_date": latest_version.version_date.isoformat() if latest_version else None,
                "source": latest_version.source if latest_version else None
            },
            "sample_records": [
                {
                    "hs_code": r.hs_code,
                    "description": r.description[:100] + "..." if len(r.description) > 100 else r.description,
                    "rate_type": r.rate_type,
                    "ad_valorem_rate": float(r.ad_valorem_rate) if r.ad_valorem_rate else None,
                    "specific_rate": float(r.specific_rate) if r.specific_rate else None
                }
                for r in sample_records
            ]
        }
        
        logger.info(f"HTS pipeline test completed: {test_results}")
        return test_results
        
    except Exception as e:
        logger.error(f"HTS pipeline test failed: {e}")
        return {"status": "failed", "error": str(e)}


@app.task(bind=True, base=ETLTask, name="hts_etl.cleanup_old_data")
def cleanup_old_data(self, keep_versions: int = 5) -> Dict[str, Any]:
    """
    Clean up old tariff versions.
    
    Args:
        keep_versions: Number of versions to keep
        
    Returns:
        Dictionary with cleanup results
    """
    logger.info(f"Starting cleanup of old tariff data, keeping {keep_versions} versions")
    
    try:
        db = HTSDatabase()
        deleted_count = db.cleanup_old_versions(keep_versions=keep_versions)
        
        result = {
            "status": "success",
            "deleted_versions": deleted_count,
            "kept_versions": keep_versions
        }
        
        logger.info(f"Cleanup completed: {result}")
        return result
        
    except Exception as e:
        logger.error(f"Cleanup failed: {e}")
        return {"status": "failed", "error": str(e)}


@app.task(bind=True, base=ETLTask, name="hts_etl.health_check")
def health_check(self) -> Dict[str, Any]:
    """
    Health check task to verify ETL pipeline components.
    
    Returns:
        Dictionary with health check results
    """
    logger.info("Starting ETL health check")
    
    results = {
        "timestamp": datetime.utcnow().isoformat(),
        "status": "healthy",
        "components": {}
    }
    
    try:
        # Test database connection
        db_status = test_db_connection()
        results["components"]["database"] = {
            "status": "healthy" if db_status else "unhealthy",
            "connection": db_status
        }
        
        # Test database operations
        try:
            db = HTSDatabase()
            tariff_count = db.get_tariff_count()
            latest_version = db.get_latest_version()
            
            results["components"]["database"]["tariff_count"] = tariff_count
            results["components"]["database"]["latest_version_date"] = (
                latest_version.version_date.isoformat() if latest_version else None
            )
        except Exception as e:
            results["components"]["database"]["error"] = str(e)
            results["components"]["database"]["status"] = "unhealthy"
        
        # Test data fetcher
        try:
            fetcher = HTSDataFetcher()
            # Just test initialization, don't actually fetch data
            results["components"]["data_fetcher"] = {
                "status": "healthy",
                "class": fetcher.__class__.__name__
            }
        except Exception as e:
            results["components"]["data_fetcher"] = {
                "status": "unhealthy",
                "error": str(e)
            }
        
        # Test data processor
        try:
            processor = HTSDataProcessor()
            results["components"]["data_processor"] = {
                "status": "healthy",
                "class": processor.__class__.__name__
            }
        except Exception as e:
            results["components"]["data_processor"] = {
                "status": "unhealthy",
                "error": str(e)
            }
        
        # Overall status
        unhealthy_components = [
            name for name, info in results["components"].items()
            if info.get("status") == "unhealthy"
        ]
        
        if unhealthy_components:
            results["status"] = "unhealthy"
            results["unhealthy_components"] = unhealthy_components
        
        logger.info(f"Health check completed: {results['status']}")
        return results
        
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        results["status"] = "failed"
        results["error"] = str(e)
        return results