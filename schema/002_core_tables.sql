-- 002_core_tables.sql
-- Core business entity tables

-- Main companies table
CREATE TABLE companies (
    id BIGSERIAL PRIMARY KEY,
    country_code CHAR(2) NOT NULL REFERENCES countries(code),
    company_code TEXT NOT NULL,           -- ja_kodas for Lithuania
    name TEXT NOT NULL,
    name_search TEXT,                     -- Lowercase normalized for search

    -- Legal classification
    legal_form_id INT REFERENCES legal_forms(id),
    status TEXT,                          -- Current status name
    status_code TEXT,                     -- Status code
    status_date DATE,                     -- When status changed

    -- Location
    address TEXT,
    municipality TEXT,

    -- VAT information
    vat_code TEXT,                        -- e.g., LT123456789
    vat_registered_date DATE,

    -- Important dates
    registration_date DATE,

    -- Metadata
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),

    -- Ensure unique company per country
    UNIQUE(country_code, company_code)
);

-- Employment data from SODRA (social insurance)
-- Multiple snapshots per company (one per date)
CREATE TABLE company_employment (
    id BIGSERIAL PRIMARY KEY,
    company_id BIGINT NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
    snapshot_date DATE NOT NULL,
    employee_count INT,
    activity_code TEXT,                   -- EVRK code
    activity_name TEXT,                   -- Activity description
    sodra_debt DECIMAL(15,2),             -- Current debt to SODRA
    sodra_deferred_debt DECIMAL(15,2),    -- Deferred debt
    created_at TIMESTAMP DEFAULT NOW(),

    -- One record per company per date
    UNIQUE(company_id, snapshot_date)
);

-- Financial statements (pivoted from vertical format)
-- One row per company per fiscal year
CREATE TABLE financial_statements (
    id BIGSERIAL PRIMARY KEY,
    company_id BIGINT NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
    fiscal_year INT NOT NULL,
    period_start DATE,
    period_end DATE,

    -- Income Statement fields
    revenue DECIMAL(18,2),                -- PARDAVIMO PAJAMOS
    cost_of_sales DECIMAL(18,2),          -- PARDUOTŲ PREKIŲ SAVIKAINA
    gross_profit DECIMAL(18,2),           -- BENDRASIS PELNAS
    operating_profit DECIMAL(18,2),       -- VEIKLOS PELNAS
    net_profit DECIMAL(18,2),             -- GRYNASIS PELNAS (NUOSTOLIAI)

    -- Balance Sheet fields
    total_assets DECIMAL(18,2),           -- TURTAS IŠ VISO
    non_current_assets DECIMAL(18,2),     -- ILGALAIKIS TURTAS
    current_assets DECIMAL(18,2),         -- TRUMPALAIKIS TURTAS
    total_equity DECIMAL(18,2),           -- NUOSAVAS KAPITALAS
    total_liabilities DECIMAL(18,2),      -- ĮSIPAREIGOJIMAI

    -- Raw JSON for all line items (for detailed access)
    raw_income JSONB,
    raw_balance JSONB,

    created_at TIMESTAMP DEFAULT NOW(),

    -- One record per company per year
    UNIQUE(company_id, fiscal_year)
);

-- Share capital information
CREATE TABLE company_capital (
    id BIGSERIAL PRIMARY KEY,
    company_id BIGINT NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
    amount DECIMAL(18,2),
    currency TEXT DEFAULT 'EUR',
    effective_date DATE,
    created_at TIMESTAMP DEFAULT NOW()
);

-- Shareholder counts (not individual names)
CREATE TABLE company_shareholders (
    id BIGSERIAL PRIMARY KEY,
    company_id BIGINT NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
    lt_individuals INT DEFAULT 0,          -- Lithuanian individual shareholders
    lt_legal_entities INT DEFAULT 0,       -- Lithuanian corporate shareholders
    foreign_individuals INT DEFAULT 0,     -- Foreign individual shareholders
    foreign_legal_entities INT DEFAULT 0,  -- Foreign corporate shareholders
    created_at TIMESTAMP DEFAULT NOW()
);

-- Trigger to update updated_at on companies
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER update_companies_updated_at
    BEFORE UPDATE ON companies
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();
