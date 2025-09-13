# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

This is a **Supply Chain & Tariff Monitor** application designed for ASEAN/Singapore SMEs that import/export to the US. The project is currently in the planning/specification stage with comprehensive requirements documented in README.md.

## Architecture

The planned architecture uses a **monorepo structure** with the following components:

- **Frontend**: Next.js 14 (App Router) on Vercel with Tailwind CSS and shadcn/ui
- **Backend API**: FastAPI on Railway (Python 3.11)
- **Database**: PostgreSQL on Railway
- **Cache/Queue**: Redis on Railway for Celery tasks and caching
- **ETL Workers**: Celery workers + Celery Beat scheduler on Railway
- **Auth**: Clerk or NextAuth for authentication

### Planned Directory Structure
```
apps/
  web/          # Next.js frontend
  api/          # FastAPI backend
workers/
  etl/          # Celery ETL workers
packages/
  shared/       # Shared types, configs
```

## Data Sources & ETL

The application integrates with several official data sources:

1. **US Harmonized Tariff Schedule (HTS)** - CSV/JSON from Data.gov (no API key required)
2. **UN Comtrade** - Global trade data via API (requires API key)
3. **OFAC Sanctions Lists** - CSV downloads (no API key required)
4. **OpenSanctions** - Optional enhanced sanctions data

### ETL Schedule (Singapore Time)
- 02:15 SGT - HTS tariff data ingestion
- 03:00 SGT - OFAC sanctions refresh & fuzzy matching
- 04:00 SGT - UN Comtrade monthly trade data pulls
- 05:00 SGT - Anomaly detection & alert processing

## Core Features

1. **HS Code Monitoring** - Track US tariff rates and changes
2. **Trade Data Dashboard** - Monthly volume/value trends by HS6 and partners
3. **Sanctions Screening** - Automated supplier screening against OFAC/OpenSanctions
4. **Alerts System** - Email/Slack notifications for changes
5. **Landed Cost Simulator** - Calculate impact of tariff changes on SKU costs

## Database Schema

Key tables include:
- `organizations`, `users` - Multi-tenant structure
- `suppliers` - Supplier master data
- `products`, `sku_hs_map` - Product catalog and HS code mapping
- `tariff_versions`, `tariffs` - Tariff data with versioning
- `comtrade_series` - Trade statistics
- `sanctions_entities`, `sanctions_hits` - Sanctions screening
- `alert_rules`, `alerts` - Notification system
- `job_runs` - ETL job logging

## Development Workflow

The project follows a **6-week MVP development plan**:

### Week 1: Project scaffolding, DB setup, basic API/Web boilerplate
### Week 2: HTS data ingestion and tariff API/UI
### Week 3: Supplier management and sanctions screening
### Week 4: UN Comtrade integration and trade trend visualization
### Week 5: Landed cost calculator and alerts system
### Week 6: Testing, hardening, and pilot preparation

## Security & Compliance

- **Row-Level Security**: All data scoped by `org_id`
- **PDPA Compliance**: Business entity focus, minimal personal data
- **Sanctions Compliance**: Fuzzy matching with human review workflow
- **Audit Trail**: Complete ETL run logging and data lineage

## Environment Variables

Key environment variables to configure:
- `DATABASE_URL`, `REDIS_URL`
- `COMTRADE_API_KEY` (UN Comtrade developer portal)
- `RESEND_API_KEY` or `SENDGRID_API_KEY`
- `SLACK_WEBHOOK_URL` (optional)
- `ADMIN_SIGNING_KEY` (JWT for admin operations)

## Special Considerations

- **Keyless Operation**: MVP can run without API keys using CSV downloads and user-uploaded data
- **Fuzzy Matching**: OFAC sanctions screening uses RapidFuzz + phonetic matching to replicate official search behavior
- **Data Freshness**: UI should clearly indicate data staleness and source timestamps
- **Multi-tenant**: All features support organization-level data isolation

## Implementation Notes

- Use **Alembic** for database migrations
- Implement **Celery Beat** for scheduled ETL jobs
- **SQLAlchemy 2.0** with async support for the API
- **Pydantic** models for API validation
- **pg_trgm** extension for fuzzy text search capabilities
- **OpenAPI** client generation for frontend-backend integration