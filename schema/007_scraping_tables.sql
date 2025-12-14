-- 007_scraping_tables.sql
-- Tables for storing scraped contact data from rekvizitai.vz.lt
--
-- Features:
--   - Tracks scraping progress with resume capability
--   - Stores all contact data (email, phone, website, socials, manager)
--   - Flags failed scrapes for later review

-- ==========================================
-- SCRAPE QUEUE TABLE
-- Tracks which companies have been scraped
-- ==========================================

CREATE TABLE IF NOT EXISTS scrape_queue (
    id BIGSERIAL PRIMARY KEY,
    company_id BIGINT NOT NULL REFERENCES companies(id),
    company_code TEXT NOT NULL,
    company_name TEXT NOT NULL,

    -- Slug generation
    generated_slug TEXT,

    -- Scraping status
    status TEXT NOT NULL DEFAULT 'pending',  -- pending, success, failed, skipped

    -- Attempt tracking
    attempts INT DEFAULT 0,
    last_attempt_at TIMESTAMP,
    last_http_status INT,
    last_error TEXT,

    -- Timestamps
    created_at TIMESTAMP DEFAULT NOW(),
    completed_at TIMESTAMP,

    UNIQUE(company_id)
);

-- Index for getting next batch to scrape
CREATE INDEX idx_scrape_queue_status ON scrape_queue(status, attempts);
CREATE INDEX idx_scrape_queue_company_code ON scrape_queue(company_code);

-- ==========================================
-- COMPANY CONTACTS TABLE
-- Stores successfully scraped contact data
-- ==========================================

CREATE TABLE IF NOT EXISTS company_contacts (
    id BIGSERIAL PRIMARY KEY,
    company_id BIGINT NOT NULL REFERENCES companies(id),
    company_code TEXT NOT NULL,

    -- Source tracking
    source TEXT NOT NULL DEFAULT 'rekvizitai.vz.lt',
    source_url TEXT,
    scraped_at TIMESTAMP DEFAULT NOW(),

    -- Contact info
    email TEXT,
    website TEXT,
    phones TEXT[],  -- Array of phone numbers

    -- Social media
    facebook TEXT,
    linkedin TEXT,
    instagram TEXT,
    twitter TEXT,
    youtube TEXT,

    -- Manager/Director
    manager_name TEXT,

    -- Additional data from rekvizitai
    rekvizitai_rating DECIMAL(3,1),  -- Their 1-10 rating
    logo_url TEXT,
    description TEXT,  -- Meta description / summary

    -- Metadata
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),

    UNIQUE(company_id)
);

CREATE INDEX idx_company_contacts_code ON company_contacts(company_code);
CREATE INDEX idx_company_contacts_has_email ON company_contacts(email) WHERE email IS NOT NULL;
CREATE INDEX idx_company_contacts_has_phone ON company_contacts(phones) WHERE phones IS NOT NULL;

-- ==========================================
-- HELPER FUNCTIONS
-- ==========================================

-- Populate scrape queue from companies table
CREATE OR REPLACE FUNCTION populate_scrape_queue()
RETURNS INT AS $$
DECLARE
    inserted_count INT;
BEGIN
    INSERT INTO scrape_queue (company_id, company_code, company_name)
    SELECT c.id, c.company_code, c.name
    FROM companies c
    WHERE c.name IS NOT NULL
      AND c.name != ''
      AND NOT EXISTS (
          SELECT 1 FROM scrape_queue sq WHERE sq.company_id = c.id
      )
    ON CONFLICT (company_id) DO NOTHING;

    GET DIAGNOSTICS inserted_count = ROW_COUNT;
    RETURN inserted_count;
END;
$$ LANGUAGE plpgsql;

-- Get next batch of companies to scrape
CREATE OR REPLACE FUNCTION get_scrape_batch(batch_size INT DEFAULT 100)
RETURNS TABLE (
    id BIGINT,
    company_id BIGINT,
    company_code TEXT,
    company_name TEXT
) AS $$
BEGIN
    RETURN QUERY
    SELECT sq.id, sq.company_id, sq.company_code, sq.company_name
    FROM scrape_queue sq
    WHERE sq.status = 'pending'
      AND sq.attempts < 3  -- Max 3 attempts
    ORDER BY sq.id
    LIMIT batch_size
    FOR UPDATE SKIP LOCKED;  -- Allow parallel workers
END;
$$ LANGUAGE plpgsql;

-- Update scrape result
CREATE OR REPLACE FUNCTION update_scrape_result(
    p_queue_id BIGINT,
    p_status TEXT,
    p_http_status INT DEFAULT NULL,
    p_error TEXT DEFAULT NULL,
    p_slug TEXT DEFAULT NULL
)
RETURNS VOID AS $$
BEGIN
    UPDATE scrape_queue
    SET status = p_status,
        attempts = attempts + 1,
        last_attempt_at = NOW(),
        last_http_status = p_http_status,
        last_error = p_error,
        generated_slug = COALESCE(p_slug, generated_slug),
        completed_at = CASE WHEN p_status IN ('success', 'skipped') THEN NOW() ELSE NULL END
    WHERE id = p_queue_id;
END;
$$ LANGUAGE plpgsql;

-- ==========================================
-- PROGRESS VIEW
-- ==========================================

CREATE OR REPLACE VIEW scrape_progress AS
SELECT
    COUNT(*) AS total,
    COUNT(*) FILTER (WHERE status = 'pending') AS pending,
    COUNT(*) FILTER (WHERE status = 'success') AS success,
    COUNT(*) FILTER (WHERE status = 'failed') AS failed,
    COUNT(*) FILTER (WHERE status = 'skipped') AS skipped,
    ROUND(100.0 * COUNT(*) FILTER (WHERE status = 'success') / NULLIF(COUNT(*), 0), 2) AS success_rate,
    ROUND(100.0 * COUNT(*) FILTER (WHERE status IN ('success', 'failed', 'skipped')) / NULLIF(COUNT(*), 0), 2) AS progress_pct
FROM scrape_queue;

-- ==========================================
-- COMBINED VIEW: Companies with contacts
-- ==========================================

CREATE OR REPLACE VIEW company_with_contacts AS
SELECT
    co.*,
    cc.email AS contact_email,
    cc.website AS contact_website,
    cc.phones AS contact_phones,
    cc.facebook,
    cc.linkedin,
    cc.instagram,
    cc.manager_name,
    cc.rekvizitai_rating,
    cc.description AS rekvizitai_description,
    sq.status AS scrape_status,
    sq.last_error AS scrape_error
FROM company_overview co
LEFT JOIN company_contacts cc ON co.id = cc.company_id
LEFT JOIN scrape_queue sq ON co.id = sq.company_id;

-- ==========================================
-- COMMENTS
-- ==========================================

COMMENT ON TABLE scrape_queue IS 'Tracks scraping progress for rekvizitai.vz.lt';
COMMENT ON TABLE company_contacts IS 'Contact data scraped from rekvizitai.vz.lt';
COMMENT ON COLUMN scrape_queue.status IS 'pending=not scraped, success=data found, failed=http error, skipped=company not on site';
COMMENT ON COLUMN scrape_queue.attempts IS 'Number of scrape attempts (max 3)';
