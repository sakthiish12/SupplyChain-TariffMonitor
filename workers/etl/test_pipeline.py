#!/usr/bin/env python3
"""
Test script for HTS ETL Pipeline.

This script allows you to test the HTS ETL pipeline without Celery.
It can be run directly to verify the pipeline works with sample data.
"""

import os
import sys
import logging
from datetime import datetime

# Add the current directory to Python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from config import settings
from database import test_db_connection, get_table_count
from hts_ingest import HTSDataFetcher
from data_processor import HTSDataProcessor
from db_operations import HTSDatabase, JobTracker

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def test_database_connection():
    """Test database connectivity."""
    print("=" * 50)
    print("TESTING DATABASE CONNECTION")
    print("=" * 50)
    
    try:
        # Test basic connection
        if test_db_connection():
            print("✅ Database connection successful")
        else:
            print("❌ Database connection failed")
            return False
        
        # Test table counts
        tables = ["tariff_versions", "tariffs", "job_runs"]
        for table in tables:
            count = get_table_count(table)
            print(f"📊 {table}: {count} records")
        
        return True
        
    except Exception as e:
        print(f"❌ Database test failed: {e}")
        return False


def test_data_fetcher():
    """Test HTS data fetching."""
    print("=" * 50)
    print("TESTING HTS DATA FETCHER")
    print("=" * 50)
    
    try:
        fetcher = HTSDataFetcher()
        data = fetcher.fetch_hts_data()
        
        print(f"✅ Fetched {len(data)} HTS records")
        
        # Show sample records
        for i, record in enumerate(data[:3]):
            print(f"📋 Sample record {i+1}:")
            print(f"   HS Code: {record['hs_code']}")
            print(f"   Description: {record['description'][:80]}...")
            print(f"   Rate Type: {record['rate_type']}")
            print(f"   Ad Valorem: {record.get('ad_valorem_rate')}")
            print(f"   Specific: {record.get('specific_rate')}")
            print()
        
        return data
        
    except Exception as e:
        print(f"❌ Data fetcher test failed: {e}")
        return None


def test_data_processor(raw_data):
    """Test HTS data processing."""
    print("=" * 50)
    print("TESTING HTS DATA PROCESSOR")
    print("=" * 50)
    
    try:
        processor = HTSDataProcessor()
        processed_data = processor.process_hts_data(raw_data)
        
        stats = processor.get_processing_stats()
        print(f"✅ Processing complete:")
        print(f"   Cleaned records: {stats['cleaned_records']}")
        print(f"   Skipped records: {stats['skipped_records']}")
        print(f"   Validation errors: {stats['validation_errors']}")
        
        # Show sample processed records
        for i, record in enumerate(processed_data[:2]):
            print(f"📋 Processed record {i+1}:")
            print(f"   HS Code: {record['hs_code']}")
            print(f"   Description: {record['description'][:60]}...")
            print(f"   Rate Type: {record['rate_type']}")
            print(f"   Start Date: {record['start_date']}")
            print()
        
        return processed_data
        
    except Exception as e:
        print(f"❌ Data processor test failed: {e}")
        return None


def test_database_operations(processed_data):
    """Test database operations."""
    print("=" * 50)
    print("TESTING DATABASE OPERATIONS")
    print("=" * 50)
    
    try:
        # Initialize database and job tracker
        db = HTSDatabase()
        job_tracker = JobTracker()
        
        # Create job run
        job_run_id = job_tracker.create_job_run("test_hts_pipeline")
        print(f"✅ Created job run: {job_run_id}")
        
        # Start job
        job_tracker.start_job(job_run_id)
        print("✅ Started job tracking")
        
        # Create tariff version
        tariff_version_id = db.create_tariff_version(
            source="TEST_HTS",
            notes=f"Test run with {len(processed_data)} records"
        )
        print(f"✅ Created tariff version: {tariff_version_id}")
        
        # Insert tariffs
        records_inserted = db.insert_tariffs_batch(tariff_version_id, processed_data)
        print(f"✅ Inserted {records_inserted} tariff records")
        
        # Complete job
        job_tracker.complete_job(
            job_run_id, 
            f"Test completed: {records_inserted} records inserted"
        )
        print("✅ Completed job tracking")
        
        # Test search functionality
        sample_records = db.search_tariffs("0101", limit=3)
        print(f"✅ Search test: Found {len(sample_records)} records matching '0101'")
        
        for record in sample_records:
            print(f"   {record.hs_code}: {record.description[:50]}...")
        
        # Get total count
        total_count = db.get_tariff_count()
        print(f"📊 Total tariff records in database: {total_count}")
        
        return True
        
    except Exception as e:
        print(f"❌ Database operations test failed: {e}")
        return False


def test_full_pipeline():
    """Run complete pipeline test."""
    print("🚀 STARTING HTS ETL PIPELINE TEST")
    print("=" * 60)
    print(f"Timestamp: {datetime.now()}")
    print(f"Database URL: {settings.database_url[:50]}...")
    print("=" * 60)
    
    # Step 1: Test database connection
    if not test_database_connection():
        print("❌ Pipeline test failed: Database connection failed")
        return False
    
    # Step 2: Test data fetching
    raw_data = test_data_fetcher()
    if not raw_data:
        print("❌ Pipeline test failed: Data fetching failed")
        return False
    
    # Step 3: Test data processing
    processed_data = test_data_processor(raw_data)
    if not processed_data:
        print("❌ Pipeline test failed: Data processing failed")
        return False
    
    # Step 4: Test database operations
    if not test_database_operations(processed_data):
        print("❌ Pipeline test failed: Database operations failed")
        return False
    
    # Success!
    print("=" * 60)
    print("🎉 HTS ETL PIPELINE TEST COMPLETED SUCCESSFULLY!")
    print("=" * 60)
    print(f"✅ Processed {len(raw_data)} raw records")
    print(f"✅ Cleaned {len(processed_data)} records")
    print(f"✅ Database operations successful")
    print("=" * 60)
    
    return True


def show_database_stats():
    """Show current database statistics."""
    print("=" * 50)
    print("DATABASE STATISTICS")
    print("=" * 50)
    
    try:
        db = HTSDatabase()
        job_tracker = JobTracker()
        
        # Tariff stats
        total_tariffs = db.get_tariff_count()
        latest_version = db.get_latest_version()
        
        print(f"📊 Total tariff records: {total_tariffs}")
        
        if latest_version:
            print(f"📅 Latest version: {latest_version.version_date}")
            print(f"🏷️  Version source: {latest_version.source}")
            print(f"🆔 Version ID: {latest_version.id}")
        
        # Job stats
        recent_jobs = job_tracker.get_recent_jobs(5)
        print(f"📋 Recent jobs: {len(recent_jobs)}")
        
        for job in recent_jobs:
            print(f"   {job.job_name} - {job.status.value} - {job.scheduled_for}")
        
    except Exception as e:
        print(f"❌ Error getting database stats: {e}")


def main():
    """Main function."""
    if len(sys.argv) > 1:
        command = sys.argv[1]
        
        if command == "test":
            test_full_pipeline()
        elif command == "db-test":
            test_database_connection()
        elif command == "fetch-test":
            test_data_fetcher()
        elif command == "stats":
            show_database_stats()
        else:
            print("Usage: python test_pipeline.py [test|db-test|fetch-test|stats]")
    else:
        # Run full test by default
        test_full_pipeline()


if __name__ == "__main__":
    main()