#!/usr/bin/env python3
"""
ETL Runner Script for HTS Data Pipeline.

This script provides convenient commands to run ETL tasks.
"""

import os
import sys
import click
import logging
from datetime import datetime

# Add current directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from tasks import fetch_and_process_hts_data, test_hts_pipeline, cleanup_old_data, health_check
from database import test_db_connection
from db_operations import HTSDatabase, JobTracker

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


@click.group()
def cli():
    """HTS ETL Pipeline Runner."""
    pass


@cli.command()
@click.option('--cleanup/--no-cleanup', default=True, help='Clean up old versions after processing')
def run_etl(cleanup):
    """Run the full HTS ETL pipeline."""
    click.echo("🚀 Starting HTS ETL Pipeline")
    click.echo("=" * 50)
    
    try:
        # Test database connection first
        if not test_db_connection():
            click.echo("❌ Database connection failed")
            sys.exit(1)
        
        click.echo("✅ Database connection OK")
        
        # Run ETL task directly (not via Celery)
        result = fetch_and_process_hts_data(cleanup_old=cleanup)
        
        click.echo("=" * 50)
        click.echo("🎉 ETL Pipeline Completed Successfully!")
        click.echo("=" * 50)
        click.echo(f"📊 Records fetched: {result['records_fetched']}")
        click.echo(f"📊 Records processed: {result['records_processed']}")
        click.echo(f"📊 Records inserted: {result['records_inserted']}")
        click.echo(f"⏱️  Processing time: {result['processing_time_seconds']:.2f} seconds")
        
        if result['deleted_versions'] > 0:
            click.echo(f"🗑️  Old versions cleaned: {result['deleted_versions']}")
        
        click.echo(f"🆔 Tariff Version ID: {result['tariff_version_id']}")
        click.echo("=" * 50)
        
    except Exception as e:
        click.echo(f"❌ ETL Pipeline failed: {e}")
        logger.exception("ETL Pipeline error")
        sys.exit(1)


@cli.command()
def test():
    """Test the HTS ETL pipeline."""
    click.echo("🧪 Testing HTS ETL Pipeline")
    click.echo("=" * 40)
    
    try:
        result = test_hts_pipeline()
        
        if result['status'] == 'success':
            click.echo("✅ Pipeline test successful!")
            click.echo(f"📊 Total tariff count: {result['total_tariff_count']}")
            
            if result['sample_records']:
                click.echo("📋 Sample records:")
                for record in result['sample_records'][:3]:
                    click.echo(f"   {record['hs_code']}: {record['description']}")
            
        else:
            click.echo(f"❌ Pipeline test failed: {result.get('error', 'Unknown error')}")
            sys.exit(1)
            
    except Exception as e:
        click.echo(f"❌ Test failed: {e}")
        logger.exception("Test error")
        sys.exit(1)


@cli.command()
@click.option('--keep', default=5, help='Number of versions to keep')
def cleanup(keep):
    """Clean up old tariff versions."""
    click.echo(f"🗑️  Cleaning up old tariff versions (keeping {keep})")
    
    try:
        result = cleanup_old_data(keep_versions=keep)
        
        if result['status'] == 'success':
            click.echo(f"✅ Cleaned up {result['deleted_versions']} old versions")
        else:
            click.echo(f"❌ Cleanup failed: {result.get('error', 'Unknown error')}")
            sys.exit(1)
            
    except Exception as e:
        click.echo(f"❌ Cleanup failed: {e}")
        logger.exception("Cleanup error")
        sys.exit(1)


@cli.command()
def health():
    """Check ETL pipeline health."""
    click.echo("🏥 Running ETL Health Check")
    click.echo("=" * 30)
    
    try:
        result = health_check()
        
        click.echo(f"Overall Status: {result['status'].upper()}")
        click.echo(f"Timestamp: {result['timestamp']}")
        click.echo()
        
        for component, info in result['components'].items():
            status = info['status']
            emoji = "✅" if status == "healthy" else "❌"
            click.echo(f"{emoji} {component}: {status}")
            
            if 'tariff_count' in info:
                click.echo(f"   Tariff count: {info['tariff_count']}")
            
            if 'latest_version_date' in info:
                click.echo(f"   Latest version: {info['latest_version_date']}")
            
            if 'error' in info:
                click.echo(f"   Error: {info['error']}")
        
        if result['status'] != 'healthy':
            sys.exit(1)
            
    except Exception as e:
        click.echo(f"❌ Health check failed: {e}")
        logger.exception("Health check error")
        sys.exit(1)


@cli.command()
@click.option('--limit', default=10, help='Number of recent jobs to show')
def jobs(limit):
    """Show recent ETL jobs."""
    click.echo(f"📋 Recent ETL Jobs (last {limit})")
    click.echo("=" * 50)
    
    try:
        job_tracker = JobTracker()
        recent_jobs = job_tracker.get_recent_jobs(limit)
        
        if not recent_jobs:
            click.echo("No jobs found")
            return
        
        for job in recent_jobs:
            status_emoji = {
                'COMPLETED': '✅',
                'RUNNING': '🔄',
                'FAILED': '❌',
                'SCHEDULED': '⏰',
                'CANCELLED': '⏹️'
            }.get(job.status.value, '❓')
            
            click.echo(f"{status_emoji} {job.job_name}")
            click.echo(f"   Status: {job.status.value}")
            click.echo(f"   Scheduled: {job.scheduled_for}")
            
            if job.started_at:
                click.echo(f"   Started: {job.started_at}")
            
            if job.finished_at:
                click.echo(f"   Finished: {job.finished_at}")
                
                # Calculate duration
                if job.started_at:
                    duration = (job.finished_at - job.started_at).total_seconds()
                    click.echo(f"   Duration: {duration:.2f}s")
            
            if job.message:
                click.echo(f"   Message: {job.message[:100]}...")
            
            click.echo()
            
    except Exception as e:
        click.echo(f"❌ Failed to get jobs: {e}")
        logger.exception("Jobs error")
        sys.exit(1)


@cli.command()
@click.option('--pattern', default='', help='HTS code pattern to search for')
@click.option('--limit', default=10, help='Number of records to show')
def search(pattern, limit):
    """Search tariff records."""
    click.echo(f"🔍 Searching tariff records")
    if pattern:
        click.echo(f"Pattern: {pattern}")
    click.echo("=" * 40)
    
    try:
        db = HTSDatabase()
        records = db.search_tariffs(pattern if pattern else None, limit)
        
        if not records:
            click.echo("No records found")
            return
        
        for record in records:
            click.echo(f"📦 {record.hs_code}")
            click.echo(f"   {record.description[:80]}...")
            click.echo(f"   Rate: {record.rate_type}")
            
            if record.ad_valorem_rate:
                click.echo(f"   Ad Valorem: {record.ad_valorem_rate}%")
            
            if record.specific_rate:
                click.echo(f"   Specific: ${record.specific_rate}")
                if record.unit:
                    click.echo(f"   Unit: {record.unit}")
            
            click.echo()
            
    except Exception as e:
        click.echo(f"❌ Search failed: {e}")
        logger.exception("Search error")
        sys.exit(1)


@cli.command()
def stats():
    """Show database statistics."""
    click.echo("📊 Database Statistics")
    click.echo("=" * 30)
    
    try:
        db = HTSDatabase()
        
        # Total counts
        total_tariffs = db.get_tariff_count()
        click.echo(f"Total tariff records: {total_tariffs}")
        
        # Latest version
        latest_version = db.get_latest_version()
        if latest_version:
            version_count = db.get_tariff_count(str(latest_version.id))
            click.echo(f"Latest version: {latest_version.version_date}")
            click.echo(f"Latest version records: {version_count}")
            click.echo(f"Latest version source: {latest_version.source}")
        
        # Job stats
        job_tracker = JobTracker()
        recent_jobs = job_tracker.get_recent_jobs(5)
        click.echo(f"Recent jobs: {len(recent_jobs)}")
        
    except Exception as e:
        click.echo(f"❌ Failed to get stats: {e}")
        logger.exception("Stats error")
        sys.exit(1)


if __name__ == '__main__':
    cli()