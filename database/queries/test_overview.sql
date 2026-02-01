-- Test queries for the company_overview materialized view
-- Run these after ETL and view refresh

-- ==========================================
-- BASIC CHECKS
-- ==========================================

-- Total companies in overview
SELECT COUNT(*) as total FROM company_overview;

-- Sample data
SELECT * FROM company_overview LIMIT 5;

-- ==========================================
-- LEAD FINDING QUERIES
-- ==========================================

-- IT companies with employees (potential leads)
SELECT
    company_code,
    name,
    legal_form,
    employee_count,
    revenue,
    net_profit,
    municipality,
    activity_name
FROM company_overview
WHERE activity_code LIKE '62%'  -- IT/Software
  AND employee_count > 5
ORDER BY revenue DESC NULLS LAST
LIMIT 20;

-- Growing companies (revenue > 1M, positive profit)
SELECT
    company_code,
    name,
    legal_form,
    employee_count,
    revenue,
    net_profit,
    ROUND((net_profit / NULLIF(revenue, 0) * 100)::numeric, 1) as margin_pct,
    activity_name
FROM company_overview
WHERE revenue > 1000000
  AND net_profit > 0
  AND employee_count >= 10
ORDER BY net_profit DESC
LIMIT 20;

-- Companies by industry with financials
SELECT
    LEFT(activity_code, 2) as industry_group,
    activity_name,
    COUNT(*) as companies,
    SUM(employee_count) as total_employees,
    ROUND(AVG(revenue)::numeric, 0) as avg_revenue,
    ROUND(AVG(net_profit)::numeric, 0) as avg_profit
FROM company_overview
WHERE activity_code IS NOT NULL
  AND revenue > 0
GROUP BY LEFT(activity_code, 2), activity_name
ORDER BY total_employees DESC NULLS LAST
LIMIT 20;

-- ==========================================
-- GEOGRAPHIC ANALYSIS
-- ==========================================

-- Companies by municipality
SELECT
    municipality,
    COUNT(*) as companies,
    SUM(employee_count) as total_employees,
    ROUND(AVG(revenue)::numeric, 0) as avg_revenue
FROM company_overview
WHERE municipality IS NOT NULL
GROUP BY municipality
ORDER BY companies DESC
LIMIT 15;

-- Vilnius tech companies
SELECT
    company_code,
    name,
    employee_count,
    revenue,
    activity_name
FROM company_overview
WHERE municipality LIKE 'Vilniaus%'
  AND activity_code LIKE '62%'
  AND employee_count > 10
ORDER BY revenue DESC NULLS LAST
LIMIT 20;

-- ==========================================
-- COMPANY SIZE ANALYSIS
-- ==========================================

-- By employee count bands
SELECT
    CASE
        WHEN employee_count IS NULL THEN 'Unknown'
        WHEN employee_count = 0 THEN 'No employees'
        WHEN employee_count <= 10 THEN '1-10'
        WHEN employee_count <= 50 THEN '11-50'
        WHEN employee_count <= 250 THEN '51-250'
        ELSE '250+'
    END as size_band,
    COUNT(*) as companies,
    SUM(employee_count) as total_employees
FROM company_overview
GROUP BY 1
ORDER BY
    CASE
        WHEN employee_count IS NULL THEN 0
        WHEN employee_count = 0 THEN 1
        WHEN employee_count <= 10 THEN 2
        WHEN employee_count <= 50 THEN 3
        WHEN employee_count <= 250 THEN 4
        ELSE 5
    END;

-- ==========================================
-- DATA COVERAGE
-- ==========================================

-- Coverage statistics
SELECT
    COUNT(*) as total_companies,
    COUNT(legal_form) as with_legal_form,
    COUNT(employee_count) as with_employees,
    COUNT(revenue) as with_revenue,
    COUNT(net_profit) as with_profit,
    COUNT(activity_code) as with_industry,
    COUNT(vat_code) as with_vat,
    COUNT(share_capital) as with_capital,
    COUNT(total_shareholders) as with_shareholders
FROM company_overview;

-- ==========================================
-- SEARCH EXAMPLES
-- ==========================================

-- Fuzzy name search (using trigram)
SELECT company_code, name, legal_form, employee_count, revenue
FROM company_overview
WHERE name_search LIKE '%software%'
   OR name_search LIKE '%program%'
ORDER BY revenue DESC NULLS LAST
LIMIT 10;

-- Combined filters
SELECT
    company_code,
    name,
    legal_form,
    municipality,
    employee_count,
    revenue,
    net_profit
FROM company_overview
WHERE legal_form = 'Uždaroji akcinė bendrovė'  -- UAB
  AND employee_count BETWEEN 20 AND 100
  AND revenue > 500000
  AND municipality LIKE 'Vilniaus%'
ORDER BY revenue DESC
LIMIT 20;
