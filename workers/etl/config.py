"""Configuration for HTS ETL pipeline."""

import os
from pydantic import BaseSettings


class Settings(BaseSettings):
    """ETL pipeline settings."""
    
    # Database
    database_url: str = os.getenv("DATABASE_URL", "postgresql://localhost:5432/supply_chain_monitor")
    
    # Redis
    redis_url: str = os.getenv("REDIS_URL", "redis://localhost:6379")
    
    # HTS Data Sources
    hts_source_url: str = os.getenv("HTS_SOURCE_URL", "https://www.usitc.gov/tata/hts/bychapter/index.htm")
    hts_data_api: str = "https://api.census.gov/data/timeseries/intltrade/imports/hs"
    
    # Fallback to hardcoded data source
    hts_tariff_data_url: str = "https://hts.usitc.gov/export/2024/basic-hts.csv"
    
    # Job settings
    etl_schedule_timezone: str = os.getenv("ETL_SCHEDULE_TIMEZONE", "UTC")
    batch_size: int = 1000
    retry_attempts: int = 3
    
    # Logging
    log_level: str = os.getenv("LOG_LEVEL", "INFO")
    
    class Config:
        env_file = ".env"


settings = Settings()