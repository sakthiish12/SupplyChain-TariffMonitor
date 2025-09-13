# Development Setup Guide

## Prerequisites

- Node.js 18+ and PNPM 8+
- Python 3.11+
- PostgreSQL (or use Railway managed database)
- Redis (or use Railway managed Redis)

## Quick Start

1. **Install dependencies:**
   ```bash
   pnpm install
   ```

2. **Set up environment variables:**
   ```bash
   cp .env.example .env
   # Edit .env with your actual values
   ```

3. **Set up Python environments:**
   ```bash
   # For API
   cd apps/api
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   pip install -r requirements.txt
   
   # For ETL Workers
   cd ../../workers/etl
   python -m venv venv
   source venv/bin/activate
   pip install -r requirements.txt
   ```

4. **Run database migrations:**
   ```bash
   cd apps/api
   alembic upgrade head
   ```

5. **Start development servers:**
   ```bash
   # Terminal 1: Next.js frontend
   cd apps/web
   pnpm dev
   
   # Terminal 2: FastAPI backend
   cd apps/api
   source venv/bin/activate
   pnpm dev
   
   # Terminal 3: Celery workers (optional)
   cd workers/etl
   source venv/bin/activate
   pnpm dev
   ```

## Project Structure

```
supply-chain-tariff-monitor/
├── apps/
│   ├── web/          # Next.js frontend (port 3000)
│   └── api/          # FastAPI backend (port 8000)
├── workers/
│   └── etl/          # Celery ETL workers
├── packages/
│   └── shared/       # Shared TypeScript types
├── CLAUDE.md         # Claude Code guidance
├── DEVELOPMENT.md    # This file
└── README.md         # Project specifications
```

## Available Commands

From the root directory:
- `pnpm build` - Build all workspaces
- `pnpm dev` - Start all development servers
- `pnpm lint` - Lint all workspaces
- `pnpm test` - Run all tests

## API Keys Required

1. **UN Comtrade API Key** - Register at https://comtradedeveloper.un.org
2. **Clerk Auth Keys** - Set up at https://clerk.com
3. **Resend API Key** - For emails at https://resend.com
4. **Railway Account** - For managed PostgreSQL/Redis

## Development Workflow

1. **Week 1**: Project scaffolding ✅ (Complete)
2. **Week 2**: Database setup + HTS tariff data
3. **Week 3**: Supplier management + sanctions screening
4. **Week 4**: Trade data + trends
5. **Week 5**: Landed cost calculator + alerts
6. **Week 6**: Testing + deployment

## Deployment

- **Frontend**: Deploy to Vercel (automatic via GitHub integration)
- **Backend**: Deploy to Railway (API + Workers)
- **Database**: Railway managed PostgreSQL
- **Cache**: Railway managed Redis