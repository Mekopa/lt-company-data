-- Test queries for financial data
-- Run these after ETL to validate data loading

-- ==========================================
-- BASIC COUNTS
-- ==========================================

-- Total financial records
SELECT COUNT(*) as total_records FROM financial_statements;

-- Unique companies with financial data
SELECT COUNT(DISTINCT company_id) as companies_with_financials
FROM financial_statements;
-- Expected: ~200,000

-- Records by fiscal year
SELECT
    fiscal_year,
    COUNT(*) as records,
    COUNT(revenue) as with_revenue,
    COUNT(net_profit) as with_profit
FROM financial_statements
GROUP BY fiscal_year
ORDER BY fiscal_year DESC;

-- ==========================================
-- FINANCIAL METRICS
-- ==========================================

-- Average financials by year
SELECT
    fiscal_year,
    ROUND(AVG(revenue)::numeric, 2) as avg_revenue,
    ROUND(AVG(net_profit)::numeric, 2) as avg_profit,
    ROUND(AVG(total_assets)::numeric, 2) as avg_assets
FROM financial_statements
WHERE revenue > 0
GROUP BY fiscal_year
ORDER BY fiscal_year DESC;

-- Top 10 by revenue (latest year)
SELECT
    c.company_code,
    c.name,
    f.fiscal_year,
    f.revenue,
    f.net_profit,
    f.total_assets
FROM financial_statements f
JOIN companies c ON f.company_id = c.id
WHERE f.fiscal_year = (SELECT MAX(fiscal_year) FROM financial_statements)
ORDER BY f.revenue DESC NULLS LAST
LIMIT 10;

-- Most profitable companies (latest year)
SELECT
    c.company_code,
    c.name,
    f.fiscal_year,
    f.revenue,
    f.net_profit,
    ROUND((f.net_profit / NULLIF(f.revenue, 0) * 100)::numeric, 2) as profit_margin_pct
FROM financial_statements f
JOIN companies c ON f.company_id = c.id
WHERE f.fiscal_year = (SELECT MAX(fiscal_year) FROM financial_statements)
  AND f.revenue > 1000000  -- Filter for companies with >1M revenue
ORDER BY f.net_profit DESC NULLS LAST
LIMIT 10;

-- ==========================================
-- DISTRIBUTION ANALYSIS
-- ==========================================

-- Revenue distribution (latest year)
SELECT
    CASE
        WHEN revenue < 100000 THEN '< 100K'
        WHEN revenue < 1000000 THEN '100K - 1M'
        WHEN revenue < 10000000 THEN '1M - 10M'
        WHEN revenue < 100000000 THEN '10M - 100M'
        ELSE '> 100M'
    END as revenue_band,
    COUNT(*) as companies
FROM financial_statements
WHERE fiscal_year = (SELECT MAX(fiscal_year) FROM financial_statements)
  AND revenue IS NOT NULL
GROUP BY 1
ORDER BY
    CASE
        WHEN revenue < 100000 THEN 1
        WHEN revenue < 1000000 THEN 2
        WHEN revenue < 10000000 THEN 3
        WHEN revenue < 100000000 THEN 4
        ELSE 5
    END;

-- ==========================================
-- DATA QUALITY
-- ==========================================

-- Records with all key fields
SELECT
    fiscal_year,
    COUNT(*) as total,
    COUNT(revenue) as has_revenue,
    COUNT(net_profit) as has_profit,
    COUNT(total_assets) as has_assets,
    COUNT(total_equity) as has_equity
FROM financial_statements
GROUP BY fiscal_year
ORDER BY fiscal_year DESC;

-- Sample of raw JSON data
SELECT
    c.name,
    f.fiscal_year,
    f.revenue,
    f.net_profit,
    jsonb_array_length(COALESCE(f.raw_income::jsonb, '[]'::jsonb)) as income_lines,
    jsonb_array_length(COALESCE(f.raw_balance::jsonb, '[]'::jsonb)) as balance_lines
FROM financial_statements f
JOIN companies c ON f.company_id = c.id
WHERE f.raw_income IS NOT NULL
LIMIT 5;
