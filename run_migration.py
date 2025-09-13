#!/usr/bin/env python3
"""Run database migration against Railway PostgreSQL."""

import os
import subprocess
import sys

# Set the DATABASE_URL
DATABASE_URL = "postgresql://postgres:NybNQgOaLnUVxNkDreIQNYmyToSKfgIM@interchange.proxy.rlwy.net:15159/railway"

def install_requirements():
    """Install minimal requirements for migration."""
    subprocess.check_call([
        sys.executable, "-m", "pip", "install", 
        "alembic==1.13.0", 
        "sqlalchemy==2.0.23", 
        "psycopg2-binary==2.9.9"
    ])

def run_migration():
    """Run the Alembic migration."""
    os.environ["DATABASE_URL"] = DATABASE_URL
    
    # Change to API directory
    os.chdir("apps/api")
    
    # Run migration
    subprocess.check_call(["alembic", "upgrade", "head"])
    
    print("✅ Database migration completed successfully!")

if __name__ == "__main__":
    try:
        print("🔧 Installing dependencies...")
        install_requirements()
        
        print("📊 Running database migration...")
        run_migration()
        
    except subprocess.CalledProcessError as e:
        print(f"❌ Error: {e}")
        sys.exit(1)