-- 003_indexes.sql
-- Performance indexes for common query patterns

-- ==========================================
-- COMPANIES TABLE INDEXES
-- ==========================================

-- Fuzzy text search on company name
CREATE INDEX idx_companies_name_trgm ON companies USING gin(name_search gin_trgm_ops);

-- Filter by status
CREATE INDEX idx_companies_status ON companies(status);

-- Filter by legal form
CREATE INDEX idx_companies_legal_form ON companies(legal_form_id);

-- Filter by municipality
CREATE INDEX idx_companies_municipality ON companies(municipality);

-- Filter/sort by registration date
CREATE INDEX idx_companies_registration ON companies(registration_date);

-- Lookup by VAT code (partial index - only where VAT exists)
CREATE INDEX idx_companies_vat ON companies(vat_code) WHERE vat_code IS NOT NULL;

-- Lookup by company code within country
CREATE INDEX idx_companies_country_code ON companies(country_code, company_code);

-- ==========================================
-- EMPLOYMENT TABLE INDEXES
-- ==========================================

-- Fast lookup by company
CREATE INDEX idx_employment_company ON company_employment(company_id);

-- Sort by date (for getting latest)
CREATE INDEX idx_employment_date ON company_employment(snapshot_date DESC);

-- Filter by employee count (partial index - only where count > 0)
CREATE INDEX idx_employment_count ON company_employment(employee_count)
    WHERE employee_count > 0;

-- Filter by activity code
CREATE INDEX idx_employment_activity ON company_employment(activity_code);

-- ==========================================
-- FINANCIAL STATEMENTS INDEXES
-- ==========================================

-- Fast lookup by company
CREATE INDEX idx_financials_company ON financial_statements(company_id);

-- Sort by year (for getting latest)
CREATE INDEX idx_financials_year ON financial_statements(fiscal_year DESC);

-- Top companies by revenue (partial index - only positive revenue)
CREATE INDEX idx_financials_revenue ON financial_statements(revenue DESC)
    WHERE revenue > 0;

-- Sort by profit (includes negative for losses)
CREATE INDEX idx_financials_profit ON financial_statements(net_profit DESC);

-- Composite for common query: company's latest year
CREATE INDEX idx_financials_company_year ON financial_statements(company_id, fiscal_year DESC);

-- ==========================================
-- CAPITAL & SHAREHOLDERS INDEXES
-- ==========================================

-- Fast lookup by company
CREATE INDEX idx_capital_company ON company_capital(company_id);
CREATE INDEX idx_capital_date ON company_capital(effective_date DESC);

CREATE INDEX idx_shareholders_company ON company_shareholders(company_id);

-- ==========================================
-- ACTIVITY CODES INDEXES
-- ==========================================

-- Hierarchical lookup
CREATE INDEX idx_activity_level ON activity_codes(level);
CREATE INDEX idx_activity_parent ON activity_codes(parent_code);
