-- ============================================================================
-- Multi-Agent Financial Investigation Platform - PostgreSQL Initialization
-- ============================================================================

-- Create databases
CREATE DATABASE IF NOT EXISTS n8n;
CREATE DATABASE IF NOT EXISTS langfuse;

-- Switch to investigations database
\c investigations;

-- ============================================================================
-- Extensions
-- ============================================================================
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- ============================================================================
-- Investigations Table
-- ============================================================================
CREATE TABLE IF NOT EXISTS investigations (
    id VARCHAR(255) PRIMARY KEY,
    account_id VARCHAR(255) NOT NULL,
    transaction_ids JSONB NOT NULL,

    -- Agent outputs
    triage_output JSONB,
    evidence JSONB DEFAULT '[]'::jsonb,
    policy_violations JSONB DEFAULT '[]'::jsonb,
    risk_score FLOAT,
    guardrail_result JSONB,
    final_report JSONB,

    -- Execution metadata
    agent_history JSONB DEFAULT '[]'::jsonb,
    tool_calls JSONB DEFAULT '[]'::jsonb,
    llm_calls JSONB DEFAULT '[]'::jsonb,

    -- Status
    status VARCHAR(50) NOT NULL DEFAULT 'pending',
    error_message TEXT,
    retry_count INTEGER DEFAULT 0,

    -- Timestamps
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    completed_at TIMESTAMP WITH TIME ZONE,

    -- Constraints
    CONSTRAINT investigations_status_check CHECK (status IN ('pending', 'in_progress', 'completed', 'failed'))
);

-- Indexes for investigations table
CREATE INDEX IF NOT EXISTS idx_investigations_account_id ON investigations(account_id);
CREATE INDEX IF NOT EXISTS idx_investigations_risk_score ON investigations(risk_score);
CREATE INDEX IF NOT EXISTS idx_investigations_status ON investigations(status);
CREATE INDEX IF NOT EXISTS idx_investigations_created_at ON investigations(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_investigations_completed_at ON investigations(completed_at DESC);

-- GIN indexes for JSONB columns
CREATE INDEX IF NOT EXISTS idx_investigations_transaction_ids ON investigations USING GIN (transaction_ids);
CREATE INDEX IF NOT EXISTS idx_investigations_evidence ON investigations USING GIN (evidence);
CREATE INDEX IF NOT EXISTS idx_investigations_policy_violations ON investigations USING GIN (policy_violations);

-- ============================================================================
-- Transactions Table
-- ============================================================================
CREATE TABLE IF NOT EXISTS transactions (
    id VARCHAR(255) PRIMARY KEY,
    account_id VARCHAR(255) NOT NULL,
    amount NUMERIC(15, 2) NOT NULL,
    merchant VARCHAR(500) NOT NULL,
    merchant_category VARCHAR(100),
    category VARCHAR(100) NOT NULL,
    timestamp TIMESTAMP WITH TIME ZONE NOT NULL,

    -- Transaction metadata
    is_fraud BOOLEAN DEFAULT false,
    metadata JSONB DEFAULT '{}'::jsonb,

    -- Timestamps
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Indexes for transactions table
CREATE INDEX IF NOT EXISTS idx_transactions_account_id ON transactions(account_id);
CREATE INDEX IF NOT EXISTS idx_transactions_timestamp ON transactions(timestamp DESC);
CREATE INDEX IF NOT EXISTS idx_transactions_merchant_category ON transactions(merchant_category);
CREATE INDEX IF NOT EXISTS idx_transactions_is_fraud ON transactions(is_fraud);
CREATE INDEX IF NOT EXISTS idx_transactions_amount ON transactions(amount);

-- ============================================================================
-- Accounts Table
-- ============================================================================
CREATE TABLE IF NOT EXISTS accounts (
    id VARCHAR(255) PRIMARY KEY,
    name VARCHAR(500) NOT NULL,
    account_type VARCHAR(100) NOT NULL,
    balance NUMERIC(15, 2) NOT NULL DEFAULT 0.00,
    risk_profile VARCHAR(50) NOT NULL DEFAULT 'low',

    -- Account metadata
    account_age_days INTEGER NOT NULL DEFAULT 0,
    metadata JSONB DEFAULT '{}'::jsonb,

    -- Timestamps
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,

    -- Constraints
    CONSTRAINT accounts_risk_profile_check CHECK (risk_profile IN ('low', 'medium', 'high'))
);

-- Indexes for accounts table
CREATE INDEX IF NOT EXISTS idx_accounts_risk_profile ON accounts(risk_profile);
CREATE INDEX IF NOT EXISTS idx_accounts_account_type ON accounts(account_type);

-- ============================================================================
-- LangGraph Checkpoints Table (for state persistence)
-- ============================================================================
CREATE TABLE IF NOT EXISTS langgraph_checkpoints (
    thread_id VARCHAR(255) NOT NULL,
    checkpoint_id VARCHAR(255) NOT NULL,
    parent_checkpoint_id VARCHAR(255),
    checkpoint JSONB NOT NULL,
    metadata JSONB DEFAULT '{}'::jsonb,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,

    PRIMARY KEY (thread_id, checkpoint_id)
);

-- Index for LangGraph checkpoints
CREATE INDEX IF NOT EXISTS idx_langgraph_checkpoints_thread_id ON langgraph_checkpoints(thread_id);
CREATE INDEX IF NOT EXISTS idx_langgraph_checkpoints_created_at ON langgraph_checkpoints(created_at DESC);

-- ============================================================================
-- Audit Log Table
-- ============================================================================
CREATE TABLE IF NOT EXISTS audit_logs (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    investigation_id VARCHAR(255) REFERENCES investigations(id),
    event_type VARCHAR(100) NOT NULL,
    event_data JSONB NOT NULL,
    user_id VARCHAR(255),
    ip_address INET,
    timestamp TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Indexes for audit logs
CREATE INDEX IF NOT EXISTS idx_audit_logs_investigation_id ON audit_logs(investigation_id);
CREATE INDEX IF NOT EXISTS idx_audit_logs_event_type ON audit_logs(event_type);
CREATE INDEX IF NOT EXISTS idx_audit_logs_timestamp ON audit_logs(timestamp DESC);

-- ============================================================================
-- Functions
-- ============================================================================

-- Update timestamp trigger function
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Triggers for updated_at
CREATE TRIGGER update_transactions_updated_at
    BEFORE UPDATE ON transactions
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_accounts_updated_at
    BEFORE UPDATE ON accounts
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- ============================================================================
-- Grants
-- ============================================================================
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO investigator;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public TO investigator;

-- ============================================================================
-- Sample Data (for development)
-- ============================================================================

-- Insert sample account
INSERT INTO accounts (id, name, account_type, balance, risk_profile, account_age_days)
VALUES
    ('acc_sample_001', 'John Doe', 'checking', 5000.00, 'low', 365)
ON CONFLICT (id) DO NOTHING;

-- Insert sample transactions
INSERT INTO transactions (id, account_id, amount, merchant, merchant_category, category, timestamp, is_fraud)
VALUES
    ('tx_sample_001', 'acc_sample_001', 1200.50, 'Amazon', 'retail', 'retail', CURRENT_TIMESTAMP - INTERVAL '1 day', false),
    ('tx_sample_002', 'acc_sample_001', 50.00, 'Starbucks', 'food_services', 'food', CURRENT_TIMESTAMP - INTERVAL '2 days', false),
    ('tx_sample_003', 'acc_sample_001', 15000.00, 'Offshore Wire Services', 'wire_transfer', 'wire_transfer', CURRENT_TIMESTAMP - INTERVAL '1 hour', true)
ON CONFLICT (id) DO NOTHING;

-- ============================================================================
-- Views
-- ============================================================================

-- High-risk investigations view
CREATE OR REPLACE VIEW high_risk_investigations AS
SELECT
    id,
    account_id,
    risk_score,
    status,
    created_at,
    completed_at
FROM investigations
WHERE risk_score >= 0.8
ORDER BY created_at DESC;

-- Recent investigations view
CREATE OR REPLACE VIEW recent_investigations AS
SELECT
    id,
    account_id,
    status,
    risk_score,
    created_at,
    completed_at
FROM investigations
ORDER BY created_at DESC
LIMIT 100;

-- ============================================================================
-- Comments
-- ============================================================================
COMMENT ON TABLE investigations IS 'Complete investigation records with agent outputs and audit trail';
COMMENT ON TABLE transactions IS 'Transaction data for anomaly detection';
COMMENT ON TABLE accounts IS 'Account profiles and risk classifications';
COMMENT ON TABLE langgraph_checkpoints IS 'LangGraph state checkpoints for investigation replay';
COMMENT ON TABLE audit_logs IS 'Audit trail for all system actions';

-- ============================================================================
-- Completed
-- ============================================================================
SELECT 'PostgreSQL initialization completed successfully!' AS status;
