"""Celery configuration for HTS ETL pipeline."""

from celery import Celery
from .config import settings

# Create Celery app
app = Celery("hts_etl")

# Configure Celery
app.conf.update(
    broker_url=settings.redis_url,
    result_backend=settings.redis_url,
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone=settings.etl_schedule_timezone,
    enable_utc=True,
    
    # Task routing
    task_routes={
        "hts_etl.tasks.*": {"queue": "hts_etl"}
    },
    
    # Task retry configuration
    task_retry_kwargs={
        "max_retries": settings.retry_attempts,
        "countdown": 60,  # Wait 60 seconds before retrying
    },
    
    # Worker configuration
    worker_prefetch_multiplier=1,
    task_acks_late=True,
    worker_max_tasks_per_child=1000,
)

# Import tasks to register them
from . import tasks  # noqa

if __name__ == "__main__":
    app.start()