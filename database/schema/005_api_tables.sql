-- API tables for authentication and usage tracking

-- API Keys table
CREATE TABLE IF NOT EXISTS api_keys (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    key_hash TEXT UNIQUE NOT NULL,
    key_prefix TEXT NOT NULL,  -- First 12 chars for identification (e.g., "sk_standard_")
    name TEXT NOT NULL,
    description TEXT,

    -- Tier and permissions
    tier TEXT NOT NULL DEFAULT 'standard',  -- 'free', 'standard', 'premium'
    is_active BOOLEAN DEFAULT true,

    -- Rate limits (per tier defaults, can be overridden)
    rate_limit_per_minute INT DEFAULT 60,
    rate_limit_per_day INT DEFAULT 10000,

    -- Access control
    allowed_endpoints TEXT[],  -- NULL = all endpoints
    allowed_countries TEXT[],  -- NULL = all countries (for multi-country future)

    -- Metadata
    owner_email TEXT,
    owner_name TEXT,

    -- Timestamps
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),
    last_used_at TIMESTAMP,
    expires_at TIMESTAMP  -- NULL = never expires
);

-- Index for fast key lookup
CREATE INDEX IF NOT EXISTS idx_api_keys_hash ON api_keys(key_hash);
CREATE INDEX IF NOT EXISTS idx_api_keys_prefix ON api_keys(key_prefix);
CREATE INDEX IF NOT EXISTS idx_api_keys_active ON api_keys(is_active) WHERE is_active = true;

-- API Key usage tracking (optional, for analytics)
CREATE TABLE IF NOT EXISTS api_key_usage (
    id BIGSERIAL PRIMARY KEY,
    api_key_id UUID REFERENCES api_keys(id) ON DELETE CASCADE,
    endpoint TEXT NOT NULL,
    method TEXT NOT NULL,
    status_code INT,
    response_time_ms INT,
    request_timestamp TIMESTAMP DEFAULT NOW()
);

-- Index for usage queries
CREATE INDEX IF NOT EXISTS idx_api_usage_key ON api_key_usage(api_key_id);
CREATE INDEX IF NOT EXISTS idx_api_usage_timestamp ON api_key_usage(request_timestamp DESC);

-- Insert a default development API key (remove in production)
-- Key: sk_dev_test_key_12345 (hash this in production)
INSERT INTO api_keys (key_hash, key_prefix, name, description, tier, owner_email)
VALUES (
    -- SHA256 of 'sk_dev_test_key_12345'
    'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855',
    'sk_dev_test_',
    'Development Test Key',
    'Default key for local development',
    'premium',
    'dev@localhost'
) ON CONFLICT (key_hash) DO NOTHING;

-- Function to update updated_at timestamp
CREATE OR REPLACE FUNCTION update_api_key_timestamp()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Trigger for updated_at
DROP TRIGGER IF EXISTS api_keys_updated_at ON api_keys;
CREATE TRIGGER api_keys_updated_at
    BEFORE UPDATE ON api_keys
    FOR EACH ROW
    EXECUTE FUNCTION update_api_key_timestamp();
