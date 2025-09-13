#!/usr/bin/env python3
"""
Celery Worker startup script for HTS ETL Pipeline.

This script starts the Celery worker process to handle HTS ETL tasks.
"""

import os
import sys
import logging

# Add current directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from celery_app import app

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

if __name__ == '__main__':
    # Start Celery worker
    app.start()