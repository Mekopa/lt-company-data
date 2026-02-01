-- 004_views.sql
-- Materialized views for fast querying

-- ==========================================
-- COMPANY OVERVIEW (denormalized for fast queries)
-- ==========================================

CREATE MATERIALIZED VIEW company_overview AS
SELECT
    c.id,
    c.country_code,
    c.company_code,
    c.name,
    c.name_search,
    c.address,
    c.municipality,
    c.status,
    c.status_code,
    c.registration_date,
    c.vat_code,

    -- Legal form
    lf.name AS legal_form,
    lf.code AS legal_form_code,

    -- Latest employment data
    emp.employee_count,
    emp.snapshot_date AS employment_date,
    emp.activity_code,
    emp.activity_name,
    emp.sodra_debt,

    -- Latest financial data
    fin.fiscal_year,
    fin.revenue,
    fin.net_profit,
    fin.total_assets,
    fin.total_equity,
    fin.total_liabilities,

    -- Latest capital
    cap.amount AS share_capital,

    -- Shareholder summary
    COALESCE(sh.lt_individuals, 0) +
    COALESCE(sh.lt_legal_entities, 0) +
    COALESCE(sh.foreign_individuals, 0) +
    COALESCE(sh.foreign_legal_entities, 0) AS total_shareholders,
    sh.lt_individuals,
    sh.lt_legal_entities,
    sh.foreign_individuals,
    sh.foreign_legal_entities,

    c.updated_at

FROM companies c

LEFT JOIN legal_forms lf ON c.legal_form_id = lf.id

-- Get latest employment record
LEFT JOIN LATERAL (
    SELECT
        employee_count,
        snapshot_date,
        activity_code,
        activity_name,
        sodra_debt
    FROM company_employment
    WHERE company_id = c.id
    ORDER BY snapshot_date DESC
    LIMIT 1
) emp ON true

-- Get latest financial record
LEFT JOIN LATERAL (
    SELECT
        fiscal_year,
        revenue,
        net_profit,
        total_assets,
        total_equity,
        total_liabilities
    FROM financial_statements
    WHERE company_id = c.id
    ORDER BY fiscal_year DESC
    LIMIT 1
) fin ON true

-- Get latest capital record
LEFT JOIN LATERAL (
    SELECT amount
    FROM company_capital
    WHERE company_id = c.id
    ORDER BY effective_date DESC
    LIMIT 1
) cap ON true

-- Get shareholder info (single record per company)
LEFT JOIN LATERAL (
    SELECT
        lt_individuals,
        lt_legal_entities,
        foreign_individuals,
        foreign_legal_entities
    FROM company_shareholders
    WHERE company_id = c.id
    LIMIT 1
) sh ON true;

-- ==========================================
-- INDEXES ON MATERIALIZED VIEW
-- ==========================================

-- Unique index required for CONCURRENTLY refresh
CREATE UNIQUE INDEX idx_overview_id ON company_overview(id);

-- Common lookups
CREATE INDEX idx_overview_company_code ON company_overview(company_code);
CREATE INDEX idx_overview_country_code ON company_overview(country_code, company_code);

-- Text search
CREATE INDEX idx_overview_name_trgm ON company_overview USING gin(name_search gin_trgm_ops);

-- Sorting/filtering
CREATE INDEX idx_overview_employees ON company_overview(employee_count DESC NULLS LAST);
CREATE INDEX idx_overview_revenue ON company_overview(revenue DESC NULLS LAST);
CREATE INDEX idx_overview_profit ON company_overview(net_profit DESC NULLS LAST);
CREATE INDEX idx_overview_assets ON company_overview(total_assets DESC NULLS LAST);

-- Filtering
CREATE INDEX idx_overview_status ON company_overview(status);
CREATE INDEX idx_overview_legal_form ON company_overview(legal_form);
CREATE INDEX idx_overview_municipality ON company_overview(municipality);
CREATE INDEX idx_overview_activity ON company_overview(activity_code);

-- ==========================================
-- REFRESH FUNCTION
-- ==========================================

CREATE OR REPLACE FUNCTION refresh_company_overview()
RETURNS void AS $$
BEGIN
    REFRESH MATERIALIZED VIEW CONCURRENTLY company_overview;
END;
$$ LANGUAGE plpgsql;

-- ==========================================
-- STATISTICS VIEW (for monitoring)
-- ==========================================

CREATE OR REPLACE VIEW data_statistics AS
SELECT
    (SELECT COUNT(*) FROM companies) AS total_companies,
    (SELECT COUNT(*) FROM companies WHERE status = 'Veikiantis') AS active_companies,
    (SELECT COUNT(DISTINCT company_id) FROM company_employment) AS companies_with_employment,
    (SELECT COUNT(DISTINCT company_id) FROM financial_statements) AS companies_with_financials,
    (SELECT COUNT(*) FROM uuid_mapping) AS uuid_mappings,
    (SELECT COUNT(*) FROM activity_codes) AS activity_codes,
    (SELECT COUNT(*) FROM legal_forms) AS legal_forms,
    (SELECT MAX(snapshot_date) FROM company_employment) AS latest_employment_date,
    (SELECT MAX(fiscal_year) FROM financial_statements) AS latest_fiscal_year;
