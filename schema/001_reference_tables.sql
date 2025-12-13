-- 001_reference_tables.sql
-- Reference/lookup tables for the company data service

-- Enable required extensions
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pg_trgm";

-- Countries table (multi-country ready)
CREATE TABLE countries (
    code CHAR(2) PRIMARY KEY,
    name TEXT NOT NULL,
    name_local TEXT
);

-- Insert Lithuania as default
INSERT INTO countries (code, name, name_local) VALUES ('LT', 'Lithuania', 'Lietuva');

-- Legal forms (UAB, AB, MB, VšĮ, etc.)
CREATE TABLE legal_forms (
    id SERIAL PRIMARY KEY,
    country_code CHAR(2) NOT NULL REFERENCES countries(code),
    code TEXT NOT NULL,
    name TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT NOW(),
    UNIQUE(country_code, code)
);

-- EVRK/NACE activity codes (economic activity classification)
CREATE TABLE activity_codes (
    code TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    name_en TEXT,
    level INT,
    parent_code TEXT,
    notes TEXT,
    created_at TIMESTAMP DEFAULT NOW()
);

-- UUID to company_code mapping
-- Required for linking financial data (uses UUID) to companies (uses ja_kodas)
CREATE TABLE uuid_mapping (
    uuid UUID PRIMARY KEY,
    company_code TEXT NOT NULL,
    company_name TEXT,
    created_at TIMESTAMP DEFAULT NOW()
);

-- Index for reverse lookup
CREATE INDEX idx_uuid_mapping_company_code ON uuid_mapping(company_code);
