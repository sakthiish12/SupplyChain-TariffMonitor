#!/bin/bash

# Railway Setup Script for Supply Chain Monitor
set -e

echo "🚂 Setting up Railway services for Supply Chain Monitor..."

# Check if Railway CLI is installed
if ! command -v railway &> /dev/null; then
    echo "❌ Railway CLI not found. Installing..."
    npm install -g @railway/cli
fi

echo "✅ Railway CLI found"

# Check if user is logged in
if ! railway whoami &> /dev/null; then
    echo "🔐 Please login to Railway:"
    railway login
else
    echo "✅ Already logged in to Railway"
fi

# Create new Railway project
echo "📦 Creating new Railway project..."
railway new supply-chain-monitor

# Add PostgreSQL
echo "🐘 Adding PostgreSQL database..."
railway add postgresql

# Add Redis
echo "🔴 Adding Redis cache..."
railway add redis

# Show project status
echo "📊 Project status:"
railway status

# Get environment variables
echo "🔧 Environment variables:"
railway variables

echo ""
echo "✅ Railway setup complete!"
echo ""
echo "Next steps:"
echo "1. Copy the DATABASE_URL and REDIS_URL from above"
echo "2. Update your .env files"
echo "3. Run database migrations: cd apps/api && alembic upgrade head"
echo ""
echo "🚀 Ready to deploy!"