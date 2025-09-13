# HTS Tariff Data ETL Pipeline

This ETL pipeline fetches, processes, and stores US Harmonized Tariff Schedule (HTS) data from official government sources.

## Overview

The pipeline handles:
- Fetching HTS tariff data from official sources (USITC, Census Bureau)
- Cleaning and normalizing tariff rate data
- Processing both ad valorem (percentage) and specific (dollar amount) duties
- Storing data with version tracking for dataset releases
- Job logging and monitoring

## Components

### Core Modules

- `hts_ingest.py` - Data fetching from government sources
- `data_processor.py` - Data cleaning and normalization
- `db_operations.py` - Database operations and utilities
- `tasks.py` - Celery tasks for background processing
- `models.py` - Database models (mirrors API app models)

### Configuration

- `config.py` - Pipeline configuration and settings
- `celery_app.py` - Celery application setup
- `database.py` - Database connection utilities

### Utilities

- `test_pipeline.py` - Test script for pipeline verification
- `run_etl.py` - Command-line interface for ETL operations
- `worker.py` - Celery worker startup script

## Setup

### Prerequisites

1. Python 3.9+ with pip
2. PostgreSQL database (Railway or local)
3. Redis for Celery message broker
4. Environment variables configured

### Installation

```bash
# Install dependencies
pip install -r requirements.txt

# Set environment variables (copy from .env.example)
export DATABASE_URL="postgresql://user:pass@host:port/dbname"
export REDIS_URL="redis://localhost:6379"

# Test database connection
python test_pipeline.py db-test
```

## Usage

### Direct Testing (No Celery Required)

```bash
# Run full pipeline test
python test_pipeline.py

# Test specific components
python test_pipeline.py db-test
python test_pipeline.py fetch-test
python test_pipeline.py stats
```

### Command Line Interface

```bash
# Make script executable
chmod +x run_etl.py

# Run full ETL pipeline
python run_etl.py run-etl

# Test pipeline
python run_etl.py test

# Health check
python run_etl.py health

# View recent jobs
python run_etl.py jobs

# Search tariff records
python run_etl.py search --pattern "0101"

# Database statistics
python run_etl.py stats

# Cleanup old versions
python run_etl.py cleanup --keep 5
```

### Celery Background Processing

```bash
# Start Celery worker
celery -A celery_app worker --loglevel=info --queue=hts_etl

# Or using the worker script
python worker.py

# Schedule ETL task
python -c "from tasks import fetch_and_process_hts_data; fetch_and_process_hts_data.delay()"

# Monitor with Flower (optional)
celery -A celery_app flower
```

## Data Sources

### Primary Sources

1. **USITC HTS Data** - Official US International Trade Commission tariff data
2. **Census Bureau API** - US Census Bureau trade data API
3. **Sample Data** - Fallback test data for development

### Data Format

The pipeline processes HTS data with the following fields:

- `hs_code` - Harmonized System code (e.g., "0101.10.00")
- `description` - Product description
- `rate_type` - "ad_valorem", "specific", or "mixed"
- `ad_valorem_rate` - Percentage rate (e.g., 15.5%)
- `specific_rate` - Dollar amount per unit
- `unit` - Unit of measurement (e.g., "per kg", "per head")
- `start_date` - Effective date
- `end_date` - Expiration date (null for active)
- `legal_ref` - Legal reference (e.g., "19 USC 1202")

## Database Schema

### Tables

#### `tariff_versions`
- Tracks HTS dataset releases
- Links to multiple tariff records
- Includes source, version date, and notes

#### `tariffs`
- Individual HTS tariff entries
- References tariff version
- Contains rate and classification data

#### `job_runs`
- ETL job execution tracking
- Status monitoring and error logging
- Processing time and statistics

## Configuration

### Environment Variables

```bash
# Database
DATABASE_URL=postgresql://user:password@host:port/dbname

# Redis
REDIS_URL=redis://localhost:6379

# HTS Data Sources
HTS_SOURCE_URL=https://www.usitc.gov/tata/hts/bychapter/index.htm
HTS_TARIFF_DATA_URL=https://hts.usitc.gov/export/2024/basic-hts.csv

# ETL Settings
ETL_SCHEDULE_TIMEZONE=UTC
LOG_LEVEL=INFO
```

### Pipeline Settings

- `batch_size`: Number of records to process in each batch (default: 1000)
- `retry_attempts`: Number of retry attempts for failed tasks (default: 3)
- `keep_versions`: Number of tariff versions to retain (default: 5)

## Monitoring and Logging

### Job Tracking

All ETL runs are tracked in the `job_runs` table with:
- Job name and scheduling information
- Start/finish timestamps
- Status (scheduled, running, completed, failed)
- Success messages or error details

### Health Checks

```bash
# Check pipeline health
python run_etl.py health

# View recent job history
python run_etl.py jobs --limit 20
```

### Logging

The pipeline uses Python's logging module with configurable levels:
- INFO: General operation information
- WARNING: Data validation issues
- ERROR: Processing failures
- DEBUG: Detailed processing information

## Error Handling

### Data Validation

The pipeline includes comprehensive data validation:
- HTS code format validation and normalization
- Rate type consistency checking
- Date range validation
- Description cleaning and length limits

### Recovery

- Failed batches are logged and can be retried
- Database transactions ensure data consistency
- Old versions can be cleaned up if corruption occurs
- Sample data fallback for testing when sources are unavailable

## Performance

### Optimization Features

- Batch processing for large datasets
- Database connection pooling
- Efficient upsert operations
- Configurable batch sizes

### Scaling

- Horizontal scaling with multiple Celery workers
- Redis-based task queuing
- Database connection limits and pooling
- Monitoring via Flower web interface

## Troubleshooting

### Common Issues

1. **Database Connection Failures**
   ```bash
   python test_pipeline.py db-test
   ```

2. **Data Source Unavailable**
   - Pipeline will fall back to sample data
   - Check logs for specific source errors

3. **Memory Issues with Large Datasets**
   - Reduce batch size in configuration
   - Monitor worker memory usage

4. **Redis Connection Issues**
   - Verify REDIS_URL configuration
   - Check Redis server availability

### Debug Mode

Enable detailed logging:
```bash
export LOG_LEVEL=DEBUG
python test_pipeline.py
```

## Development

### Adding New Data Sources

1. Extend `HTSDataFetcher` class
2. Add new fetch method
3. Update `fetch_hts_data()` source list
4. Test with sample data first

### Custom Processing Rules

1. Modify `HTSDataProcessor` class
2. Update validation rules in `_validate_hts_record()`
3. Add custom cleaning logic
4. Test with representative data

### Database Schema Changes

1. Update models in `models.py`
2. Create migration script
3. Update API app models to match
4. Test with existing data

## Production Deployment

### Railway Deployment

1. Configure environment variables in Railway dashboard
2. Deploy worker as separate service
3. Set up scheduled tasks via Railway cron
4. Monitor via logs and health checks

### Monitoring Setup

1. Set up log aggregation
2. Configure alerting for failed jobs
3. Monitor database growth
4. Set up automated cleanup schedules

---

## Support

For issues or questions about the HTS ETL pipeline, check:
1. Pipeline logs for error details
2. Database connection and Redis availability
3. Government data source status
4. Configuration environment variables