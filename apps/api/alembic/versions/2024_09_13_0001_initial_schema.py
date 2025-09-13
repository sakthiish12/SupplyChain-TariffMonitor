"""Initial schema with all core tables

Revision ID: 0001
Revises: 
Create Date: 2024-09-13 20:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = '0001'
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Enable required PostgreSQL extensions
    op.execute('CREATE EXTENSION IF NOT EXISTS "uuid-ossp"')
    op.execute('CREATE EXTENSION IF NOT EXISTS "pg_trgm"')
    
    # Create custom enum types
    alert_type_enum = postgresql.ENUM('tariff_change', 'sanction_match', 'trade_anomaly', name='alerttype')
    alert_severity_enum = postgresql.ENUM('low', 'medium', 'high', 'critical', name='alertseverity')
    alert_status_enum = postgresql.ENUM('active', 'acknowledged', 'resolved', name='alertstatus')
    job_status_enum = postgresql.ENUM('scheduled', 'running', 'completed', 'failed', 'cancelled', name='jobstatus')
    
    alert_type_enum.create(op.get_bind())
    alert_severity_enum.create(op.get_bind())
    alert_status_enum.create(op.get_bind())
    job_status_enum.create(op.get_bind())
    
    # Organizations table
    op.create_table('organizations',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('name', sa.String(length=255), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint('id')
    )
    
    # Users table
    op.create_table('users',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('org_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('email', sa.String(length=255), nullable=False),
        sa.Column('role', sa.String(length=50), nullable=False),
        sa.Column('external_id', sa.String(length=255), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['org_id'], ['organizations.id'], ),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('email'),
        sa.UniqueConstraint('external_id')
    )
    
    # Suppliers table
    op.create_table('suppliers',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('org_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('legal_name', sa.String(length=500), nullable=False),
        sa.Column('country', sa.String(length=3), nullable=True),
        sa.Column('extra_json', postgresql.JSON(astext_type=sa.Text()), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['org_id'], ['organizations.id'], ),
        sa.PrimaryKeyConstraint('id')
    )
    
    # Products table
    op.create_table('products',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('org_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('sku', sa.String(length=100), nullable=False),
        sa.Column('name', sa.String(length=500), nullable=False),
        sa.Column('supplier_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['org_id'], ['organizations.id'], ),
        sa.ForeignKeyConstraint(['supplier_id'], ['suppliers.id'], ),
        sa.PrimaryKeyConstraint('id')
    )
    
    # SKU-HS mapping table
    op.create_table('sku_hs_map',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('org_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('sku', sa.String(length=100), nullable=False),
        sa.Column('hs_code', sa.String(length=20), nullable=False),
        sa.Column('hs_level', sa.Integer(), nullable=False),
        sa.Column('confidence', sa.Numeric(precision=3, scale=2), nullable=True),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('product_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['org_id'], ['organizations.id'], ),
        sa.ForeignKeyConstraint(['product_id'], ['products.id'], ),
        sa.PrimaryKeyConstraint('id')
    )
    
    # Tariff versions table
    op.create_table('tariff_versions',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('source', sa.String(length=100), nullable=False),
        sa.Column('version_date', sa.Date(), nullable=False),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint('id')
    )
    
    # Tariffs table
    op.create_table('tariffs',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('tariff_version_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('hs_code', sa.String(length=20), nullable=False),
        sa.Column('description', sa.Text(), nullable=False),
        sa.Column('rate_type', sa.String(length=50), nullable=False),
        sa.Column('ad_valorem_rate', sa.Numeric(precision=5, scale=2), nullable=True),
        sa.Column('specific_rate', sa.Numeric(precision=10, scale=2), nullable=True),
        sa.Column('unit', sa.String(length=50), nullable=True),
        sa.Column('start_date', sa.Date(), nullable=False),
        sa.Column('end_date', sa.Date(), nullable=True),
        sa.Column('legal_ref', sa.String(length=200), nullable=True),
        sa.ForeignKeyConstraint(['tariff_version_id'], ['tariff_versions.id'], ),
        sa.PrimaryKeyConstraint('id')
    )
    
    # Comtrade series table
    op.create_table('comtrade_series',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('org_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('hs6', sa.String(length=6), nullable=False),
        sa.Column('reporter', sa.String(length=3), nullable=False),
        sa.Column('partner', sa.String(length=3), nullable=False),
        sa.Column('period', sa.String(length=7), nullable=False),
        sa.Column('flow', sa.String(length=10), nullable=False),
        sa.Column('value', sa.BigInteger(), nullable=True),
        sa.Column('quantity', sa.BigInteger(), nullable=True),
        sa.Column('unit', sa.String(length=20), nullable=True),
        sa.Column('source', sa.String(length=50), nullable=False),
        sa.Column('ingested_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['org_id'], ['organizations.id'], ),
        sa.PrimaryKeyConstraint('id')
    )
    
    # Sanctions entities table
    op.create_table('sanctions_entities',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('source', sa.String(length=50), nullable=False),
        sa.Column('external_id', sa.String(length=100), nullable=False),
        sa.Column('name', sa.String(length=500), nullable=False),
        sa.Column('aliases', postgresql.ARRAY(sa.String(length=500)), nullable=True),
        sa.Column('entity_type', sa.String(length=50), nullable=True),
        sa.Column('program', sa.String(length=100), nullable=True),
        sa.Column('country', sa.String(length=3), nullable=True),
        sa.Column('raw_json', postgresql.JSON(astext_type=sa.Text()), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint('id')
    )
    
    # Sanctions hits table
    op.create_table('sanctions_hits',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('org_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('supplier_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('sanctions_entity_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('match_score', sa.Numeric(precision=3, scale=2), nullable=False),
        sa.Column('matched_name', sa.String(length=500), nullable=False),
        sa.Column('reviewed', sa.Boolean(), nullable=False),
        sa.Column('reviewer_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['org_id'], ['organizations.id'], ),
        sa.ForeignKeyConstraint(['reviewer_id'], ['users.id'], ),
        sa.ForeignKeyConstraint(['sanctions_entity_id'], ['sanctions_entities.id'], ),
        sa.ForeignKeyConstraint(['supplier_id'], ['suppliers.id'], ),
        sa.PrimaryKeyConstraint('id')
    )
    
    # Alert rules table
    op.create_table('alert_rules',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('org_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('alert_type', alert_type_enum, nullable=False),
        sa.Column('params_json', postgresql.JSON(astext_type=sa.Text()), nullable=False),
        sa.Column('channels_json', postgresql.JSON(astext_type=sa.Text()), nullable=False),
        sa.Column('enabled', sa.Boolean(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['org_id'], ['organizations.id'], ),
        sa.PrimaryKeyConstraint('id')
    )
    
    # Alerts table
    op.create_table('alerts',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('org_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('rule_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('severity', alert_severity_enum, nullable=False),
        sa.Column('title', sa.String(length=200), nullable=False),
        sa.Column('body', sa.Text(), nullable=False),
        sa.Column('payload_json', postgresql.JSON(astext_type=sa.Text()), nullable=True),
        sa.Column('status', alert_status_enum, nullable=False),
        sa.Column('acknowledged_by', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('acknowledged_at', sa.DateTime(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['acknowledged_by'], ['users.id'], ),
        sa.ForeignKeyConstraint(['org_id'], ['organizations.id'], ),
        sa.ForeignKeyConstraint(['rule_id'], ['alert_rules.id'], ),
        sa.PrimaryKeyConstraint('id')
    )
    
    # Job runs table
    op.create_table('job_runs',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('job_name', sa.String(length=100), nullable=False),
        sa.Column('scheduled_for', sa.DateTime(), nullable=False),
        sa.Column('started_at', sa.DateTime(), nullable=True),
        sa.Column('finished_at', sa.DateTime(), nullable=True),
        sa.Column('status', job_status_enum, nullable=False),
        sa.Column('message', sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint('id')
    )
    
    # Create indexes
    op.create_index('ix_tariffs_hs_code_start_date', 'tariffs', ['hs_code', 'start_date'])
    op.create_index('ix_sku_hs_map_org_sku', 'sku_hs_map', ['org_id', 'sku'])
    op.create_index('ix_comtrade_series_hs6_period', 'comtrade_series', ['hs6', 'period'])
    op.create_index('ix_sanctions_hits_org_reviewed', 'sanctions_hits', ['org_id', 'reviewed'])
    op.create_index('ix_alerts_org_status', 'alerts', ['org_id', 'status'])
    op.create_index('ix_job_runs_job_name_scheduled', 'job_runs', ['job_name', 'scheduled_for'])
    
    # Create trigram indexes for fuzzy text search
    op.execute('CREATE INDEX ix_sanctions_entities_name_trgm ON sanctions_entities USING GIN (name gin_trgm_ops)')
    op.execute('CREATE INDEX ix_suppliers_legal_name_trgm ON suppliers USING GIN (legal_name gin_trgm_ops)')
    
    # Create full-text search indexes
    op.execute("CREATE INDEX ix_sanctions_entities_fts ON sanctions_entities USING GIN (to_tsvector('english', name || ' ' || COALESCE(array_to_string(aliases, ' '), '')))")


def downgrade() -> None:
    # Drop tables in reverse order
    op.drop_table('job_runs')
    op.drop_table('alerts')
    op.drop_table('alert_rules')
    op.drop_table('sanctions_hits')
    op.drop_table('sanctions_entities')
    op.drop_table('comtrade_series')
    op.drop_table('tariffs')
    op.drop_table('tariff_versions')
    op.drop_table('sku_hs_map')
    op.drop_table('products')
    op.drop_table('suppliers')
    op.drop_table('users')
    op.drop_table('organizations')
    
    # Drop enum types
    op.execute('DROP TYPE IF EXISTS jobstatus')
    op.execute('DROP TYPE IF EXISTS alertstatus')
    op.execute('DROP TYPE IF EXISTS alertseverity')
    op.execute('DROP TYPE IF EXISTS alerttype')