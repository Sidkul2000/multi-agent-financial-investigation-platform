"""Initial database schema with Transaction, Account, and Investigation models

Revision ID: 2b039e750756
Revises:
Create Date: 2026-02-16 19:42:32.770746

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = '2b039e750756'
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # Create transactions table
    op.create_table(
        'transactions',
        sa.Column('id', sa.String(length=255), nullable=False),
        sa.Column('account_id', sa.String(length=255), nullable=False),
        sa.Column('amount', sa.Numeric(precision=15, scale=2), nullable=False),
        sa.Column('merchant', sa.String(length=500), nullable=False),
        sa.Column('merchant_category', sa.String(length=100), nullable=True),
        sa.Column('category', sa.String(length=100), nullable=False),
        sa.Column('timestamp', sa.DateTime(timezone=True), nullable=False),
        sa.Column('is_fraud', sa.Boolean(), nullable=True),
        sa.Column('transaction_metadata', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_transactions_account_id'), 'transactions', ['account_id'], unique=False)
    op.create_index(op.f('ix_transactions_amount'), 'transactions', ['amount'], unique=False)
    op.create_index(op.f('ix_transactions_id'), 'transactions', ['id'], unique=False)
    op.create_index(op.f('ix_transactions_is_fraud'), 'transactions', ['is_fraud'], unique=False)
    op.create_index(op.f('ix_transactions_merchant_category'), 'transactions', ['merchant_category'], unique=False)
    op.create_index(op.f('ix_transactions_timestamp'), 'transactions', ['timestamp'], unique=False)
    op.create_index('idx_tx_account_timestamp', 'transactions', ['account_id', 'timestamp'], unique=False)
    op.create_index('idx_tx_amount_category', 'transactions', ['amount', 'category'], unique=False)

    # Create accounts table
    op.create_table(
        'accounts',
        sa.Column('id', sa.String(length=255), nullable=False),
        sa.Column('name', sa.String(length=500), nullable=False),
        sa.Column('account_type', sa.String(length=100), nullable=False),
        sa.Column('balance', sa.Numeric(precision=15, scale=2), nullable=False),
        sa.Column('risk_profile', sa.String(length=50), nullable=False),
        sa.Column('account_age_days', sa.Integer(), nullable=False),
        sa.Column('account_metadata', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("risk_profile IN ('low', 'medium', 'high')", name='accounts_risk_profile_check'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_accounts_account_type'), 'accounts', ['account_type'], unique=False)
    op.create_index(op.f('ix_accounts_id'), 'accounts', ['id'], unique=False)
    op.create_index(op.f('ix_accounts_risk_profile'), 'accounts', ['risk_profile'], unique=False)

    # Create investigations table
    op.create_table(
        'investigations',
        sa.Column('id', sa.String(length=255), nullable=False),
        sa.Column('account_id', sa.String(length=255), nullable=False),
        sa.Column('transaction_ids', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column('status', sa.String(length=50), nullable=False),
        sa.Column('triage_output', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column('evidence', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column('policy_violations', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column('risk_score', sa.Float(), nullable=True),
        sa.Column('guardrail_result', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column('final_report', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column('agent_history', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column('tool_calls', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column('llm_calls', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column('total_tokens', sa.Integer(), nullable=True),
        sa.Column('total_cost', sa.Float(), nullable=True),
        sa.Column('error_message', sa.Text(), nullable=True),
        sa.Column('retry_count', sa.Integer(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('started_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_investigations_account_id'), 'investigations', ['account_id'], unique=False)
    op.create_index(op.f('ix_investigations_id'), 'investigations', ['id'], unique=False)
    op.create_index(op.f('ix_investigations_risk_score'), 'investigations', ['risk_score'], unique=False)
    op.create_index(op.f('ix_investigations_status'), 'investigations', ['status'], unique=False)
    op.create_index('idx_inv_status_risk', 'investigations', ['status', 'risk_score'], unique=False)
    # Create GIN indexes for JSONB columns
    op.execute('CREATE INDEX idx_inv_evidence_gin ON investigations USING GIN (evidence)')
    op.execute('CREATE INDEX idx_inv_policy_violations_gin ON investigations USING GIN (policy_violations)')


def downgrade() -> None:
    """Downgrade schema."""
    # Drop investigations table
    op.drop_index('idx_inv_policy_violations_gin', table_name='investigations')
    op.drop_index('idx_inv_evidence_gin', table_name='investigations')
    op.drop_index('idx_inv_status_risk', table_name='investigations')
    op.drop_index(op.f('ix_investigations_status'), table_name='investigations')
    op.drop_index(op.f('ix_investigations_risk_score'), table_name='investigations')
    op.drop_index(op.f('ix_investigations_id'), table_name='investigations')
    op.drop_index(op.f('ix_investigations_account_id'), table_name='investigations')
    op.drop_table('investigations')

    # Drop accounts table
    op.drop_index(op.f('ix_accounts_risk_profile'), table_name='accounts')
    op.drop_index(op.f('ix_accounts_id'), table_name='accounts')
    op.drop_index(op.f('ix_accounts_account_type'), table_name='accounts')
    op.drop_table('accounts')

    # Drop transactions table
    op.drop_index('idx_tx_amount_category', table_name='transactions')
    op.drop_index('idx_tx_account_timestamp', table_name='transactions')
    op.drop_index(op.f('ix_transactions_timestamp'), table_name='transactions')
    op.drop_index(op.f('ix_transactions_merchant_category'), table_name='transactions')
    op.drop_index(op.f('ix_transactions_is_fraud'), table_name='transactions')
    op.drop_index(op.f('ix_transactions_id'), table_name='transactions')
    op.drop_index(op.f('ix_transactions_amount'), table_name='transactions')
    op.drop_index(op.f('ix_transactions_account_id'), table_name='transactions')
    op.drop_table('transactions')
