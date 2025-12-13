-- Test queries for companies data
-- Run these after ETL to validate data loading

-- ==========================================
-- BASIC COUNTS
-- ==========================================

-- Total companies loaded
SELECT COUNT(*) as total_companies FROM companies;
-- Expected: ~222,610

-- Companies by country
SELECT country_code, COUNT(*) as count
FROM companies
GROUP BY country_code;

-- Companies by status
SELECT status, COUNT(*) as count
FROM companies
GROUP BY status
ORDER BY count DESC
LIMIT 10;

-- ==========================================
-- LEGAL FORMS
-- ==========================================

-- Companies by legal form
SELECT lf.name as legal_form, lf.code, COUNT(*) as count
FROM companies c
JOIN legal_forms lf ON c.legal_form_id = lf.id
GROUP BY lf.name, lf.code
ORDER BY count DESC;

-- ==========================================
-- SAMPLE DATA CHECKS
-- ==========================================

-- Sample company lookup by code
SELECT
    c.id,
    c.company_code,
    c.name,
    c.address,
    c.municipality,
    lf.name as legal_form,
    c.status,
    c.registration_date,
    c.vat_code
FROM companies c
LEFT JOIN legal_forms lf ON c.legal_form_id = lf.id
WHERE c.company_code = '110003978';

-- Random sample of companies
SELECT
    company_code,
    name,
    status,
    registration_date
FROM companies
ORDER BY random()
LIMIT 10;

-- ==========================================
-- DATA QUALITY CHECKS
-- ==========================================

-- Companies without legal form
SELECT COUNT(*) as no_legal_form
FROM companies
WHERE legal_form_id IS NULL;

-- Companies without registration date
SELECT COUNT(*) as no_reg_date
FROM companies
WHERE registration_date IS NULL;

-- Companies with VAT code
SELECT COUNT(*) as with_vat
FROM companies
WHERE vat_code IS NOT NULL;

-- ==========================================
-- REGISTRATION ANALYSIS
-- ==========================================

-- Companies registered by year
SELECT
    EXTRACT(YEAR FROM registration_date) as year,
    COUNT(*) as registered
FROM companies
WHERE registration_date IS NOT NULL
GROUP BY year
ORDER BY year DESC
LIMIT 20;

-- Active companies (common active status names)
SELECT COUNT(*) as active_companies
FROM companies
WHERE status IN ('Veikiantis', 'Įregistruotas', 'Veikianti');
