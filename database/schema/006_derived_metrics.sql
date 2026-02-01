-- 006_derived_metrics.sql
-- Add derived financial metrics to company_overview materialized view
--
-- Metrics added:
--   Profitability: profit_margin, gross_margin, operating_margin, roa, roe
--   Leverage: debt_ratio, equity_ratio, debt_to_equity
--   Efficiency: revenue_per_employee, profit_per_employee, assets_per_employee
--
-- All formulas are industry standard (GAAP/IFRS/CFA Institute)

-- ==========================================
-- DROP EXISTING VIEW AND INDEXES
-- ==========================================

DROP MATERIALIZED VIEW IF EXISTS company_overview CASCADE;

-- ==========================================
-- CREATE NEW MATERIALIZED VIEW WITH DERIVED METRICS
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

    -- Latest financial data (raw values)
    fin.fiscal_year,
    fin.revenue,
    fin.gross_profit,
    fin.operating_profit,
    fin.net_profit,
    fin.total_assets,
    fin.total_equity,
    fin.total_liabilities,

    -- ==========================================
    -- DERIVED METRICS: Profitability Ratios (%)
    -- ==========================================

    -- Net Profit Margin: net_profit / revenue * 100
    -- Standard: GAAP/IFRS - measures % of revenue retained as profit
    CASE WHEN fin.revenue > 0 AND fin.net_profit IS NOT NULL
         THEN ROUND((fin.net_profit / fin.revenue * 100)::numeric, 2)
    END AS profit_margin,

    -- Gross Profit Margin: gross_profit / revenue * 100
    -- Standard: GAAP/IFRS - measures % after direct costs (COGS)
    CASE WHEN fin.revenue > 0 AND fin.gross_profit IS NOT NULL
         THEN ROUND((fin.gross_profit / fin.revenue * 100)::numeric, 2)
    END AS gross_margin,

    -- Operating Profit Margin: operating_profit / revenue * 100
    -- Standard: GAAP/IFRS - measures % after operating expenses
    CASE WHEN fin.revenue > 0 AND fin.operating_profit IS NOT NULL
         THEN ROUND((fin.operating_profit / fin.revenue * 100)::numeric, 2)
    END AS operating_margin,

    -- Return on Assets (ROA): net_profit / total_assets * 100
    -- Standard: CFA Institute - measures efficiency of asset utilization
    CASE WHEN fin.total_assets > 0 AND fin.net_profit IS NOT NULL
         THEN ROUND((fin.net_profit / fin.total_assets * 100)::numeric, 2)
    END AS roa,

    -- Return on Equity (ROE): net_profit / total_equity * 100
    -- Standard: CFA Institute - measures return for shareholders
    CASE WHEN fin.total_equity > 0 AND fin.net_profit IS NOT NULL
         THEN ROUND((fin.net_profit / fin.total_equity * 100)::numeric, 2)
    END AS roe,

    -- ==========================================
    -- DERIVED METRICS: Leverage Ratios (decimal)
    -- ==========================================

    -- Debt Ratio: total_liabilities / total_assets
    -- Standard: Universal - measures portion financed by debt
    -- Healthy: < 0.5 (50%)
    CASE WHEN fin.total_assets > 0 AND fin.total_liabilities IS NOT NULL
         THEN ROUND((fin.total_liabilities / fin.total_assets)::numeric, 3)
    END AS debt_ratio,

    -- Equity Ratio: total_equity / total_assets
    -- Standard: Universal - measures portion owned by shareholders
    -- Healthy: > 0.5 (50%)
    CASE WHEN fin.total_assets > 0 AND fin.total_equity IS NOT NULL
         THEN ROUND((fin.total_equity / fin.total_assets)::numeric, 3)
    END AS equity_ratio,

    -- Debt-to-Equity Ratio: total_liabilities / total_equity
    -- Standard: Universal - measures leverage
    -- Healthy: < 1.5
    CASE WHEN fin.total_equity > 0 AND fin.total_liabilities IS NOT NULL
         THEN ROUND((fin.total_liabilities / fin.total_equity)::numeric, 3)
    END AS debt_to_equity,

    -- ==========================================
    -- DERIVED METRICS: Efficiency Ratios (per employee)
    -- ==========================================

    -- Revenue per Employee: revenue / employee_count
    -- Business metric - measures productivity
    CASE WHEN emp.employee_count > 0 AND fin.revenue IS NOT NULL
         THEN ROUND((fin.revenue / emp.employee_count)::numeric, 0)
    END AS revenue_per_employee,

    -- Profit per Employee: net_profit / employee_count
    -- Business metric - measures efficiency
    CASE WHEN emp.employee_count > 0 AND fin.net_profit IS NOT NULL
         THEN ROUND((fin.net_profit / emp.employee_count)::numeric, 0)
    END AS profit_per_employee,

    -- Assets per Employee: total_assets / employee_count
    -- Business metric - measures capital intensity
    CASE WHEN emp.employee_count > 0 AND fin.total_assets IS NOT NULL
         THEN ROUND((fin.total_assets / emp.employee_count)::numeric, 0)
    END AS assets_per_employee,

    -- ==========================================
    -- CAPITAL AND SHAREHOLDERS
    -- ==========================================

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

-- Get latest financial record (now includes gross_profit and operating_profit)
LEFT JOIN LATERAL (
    SELECT
        fiscal_year,
        revenue,
        gross_profit,
        operating_profit,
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

-- Sorting/filtering on raw financial data
CREATE INDEX idx_overview_employees ON company_overview(employee_count DESC NULLS LAST);
CREATE INDEX idx_overview_revenue ON company_overview(revenue DESC NULLS LAST);
CREATE INDEX idx_overview_profit ON company_overview(net_profit DESC NULLS LAST);
CREATE INDEX idx_overview_assets ON company_overview(total_assets DESC NULLS LAST);

-- Filtering on categorical fields
CREATE INDEX idx_overview_status ON company_overview(status);
CREATE INDEX idx_overview_legal_form ON company_overview(legal_form);
CREATE INDEX idx_overview_municipality ON company_overview(municipality);
CREATE INDEX idx_overview_activity ON company_overview(activity_code);

-- NEW: Indexes for derived metrics (commonly filtered/sorted)
CREATE INDEX idx_overview_profit_margin ON company_overview(profit_margin DESC NULLS LAST);
CREATE INDEX idx_overview_debt_ratio ON company_overview(debt_ratio ASC NULLS LAST);
CREATE INDEX idx_overview_roa ON company_overview(roa DESC NULLS LAST);
CREATE INDEX idx_overview_roe ON company_overview(roe DESC NULLS LAST);
CREATE INDEX idx_overview_revenue_per_emp ON company_overview(revenue_per_employee DESC NULLS LAST);

-- ==========================================
-- REFRESH FUNCTION (unchanged)
-- ==========================================

CREATE OR REPLACE FUNCTION refresh_company_overview()
RETURNS void AS $$
BEGIN
    REFRESH MATERIALIZED VIEW CONCURRENTLY company_overview;
END;
$$ LANGUAGE plpgsql;
