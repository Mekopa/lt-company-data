# Lithuanian Company Data Service - Technical Documentation

## Table of Contents

1. [Overview](#overview)
2. [Architecture](#architecture)
3. [Database Schema](#database-schema)
4. [Data Sources](#data-sources)
5. [ETL Pipeline](#etl-pipeline)
6. [API Service](#api-service)
7. [Deployment](#deployment)
8. [Operations](#operations)
9. [Extending the System](#extending-the-system)

---

## Overview

### Purpose
A company data service that aggregates Lithuanian government data sources into a unified, queryable database. Designed to support:
- Lead finding and qualification
- Company research and enrichment
- Business intelligence queries

### Current Capabilities
- **222,610** Lithuanian companies loaded
- **1,080,830** financial statement records (2015-2025)
- **124,883** companies with employment data
- **119,333** companies with VAT information
- **156,431** companies with contact data (scraped from rekvizitai.vz.lt)
  - **139,613** emails (89%)
  - **147,180** phone numbers (94%)
  - **118,600** manager names (76%)
  - **12,171** Facebook pages (8%)
  - **2,009** LinkedIn pages (1.3%)
- Multi-country architecture ready for expansion

### Tech Stack
| Component | Technology |
|-----------|------------|
| Database | PostgreSQL 15 |
| ETL | Python 3.11+ (pandas, psycopg2) |
| API | FastAPI + asyncpg |
| Container | Docker / Docker Compose |

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                        DATA SOURCES (CSV)                           │
│  JAR │ SODRA │ VMI │ RC (Financials) │ JADIS │ EVRK                │
└──────────────────────────┬──────────────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────────────┐
│                      ETL PIPELINE (Python)                          │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐                 │
│  │ Loaders     │  │ Transformers│  │ Orchestrator│                 │
│  │ (per source)│  │ (pivot,dedup)│ │ (load_all)  │                 │
│  └─────────────┘  └─────────────┘  └─────────────┘                 │
└──────────────────────────┬──────────────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────────────┐
│                      PostgreSQL DATABASE                            │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐                 │
│  │ Reference   │  │ Core Tables │  │ Materialized│                 │
│  │ Tables      │  │             │  │ View        │                 │
│  └─────────────┘  └─────────────┘  └─────────────┘                 │
└──────────────────────────┬──────────────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────────────┐
│                      API SERVICE (FastAPI)                          │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐                 │
│  │ REST API    │  │ API Key     │  │ Response    │                 │
│  │ /api/v1/*   │  │ Auth        │  │ Envelope    │                 │
│  └─────────────┘  └─────────────┘  └─────────────┘                 │
└─────────────────────────────────────────────────────────────────────┘
```

### Directory Structure

```
lt-company-data-service/
├── docker-compose.yml          # PostgreSQL container config
├── .env                        # Environment configuration
├── .env.example                # Template for .env
├── README.md                   # Quick start guide
├── DOCUMENTATION.md            # This file
│
├── schema/                     # Database schema (SQL)
│   ├── 001_reference_tables.sql
│   ├── 002_core_tables.sql
│   ├── 003_indexes.sql
│   ├── 004_views.sql
│   ├── 005_api_tables.sql      # API keys table
│   ├── 006_derived_metrics.sql # Financial ratios in view
│   └── 007_scraping_tables.sql # Contact scraping tables
│
├── etl/                        # ETL Pipeline (Python)
│   ├── __init__.py
│   ├── requirements.txt
│   ├── config.py               # Configuration management
│   ├── load_all.py             # CLI entry point
│   ├── loaders/
│   │   ├── __init__.py
│   │   ├── base.py             # ChunkedCSVReader, utilities
│   │   ├── reference.py        # EVRK, UUID mapping
│   │   ├── jar_companies.py    # Master company registry
│   │   ├── sodra.py            # Employment data
│   │   ├── vmi.py              # VAT information
│   │   ├── financials.py       # Financial statements (pivot)
│   │   ├── capital.py          # Share capital
│   │   └── shareholders.py     # Shareholder counts
│   │
│   └── scrapers/               # Web scrapers
│       ├── __init__.py
│       ├── validate_slugs.py   # Slug validation tool
│       └── rekvizitai_scraper.py  # Contact data scraper
│
├── api/                        # REST API (FastAPI)
│   ├── __init__.py
│   ├── main.py                 # FastAPI application
│   ├── config.py               # API configuration
│   ├── requirements.txt
│   ├── core/
│   │   ├── database.py         # asyncpg connection pool
│   │   ├── exceptions.py       # Custom exceptions
│   │   └── security.py         # API key authentication
│   ├── models/
│   │   └── common.py           # Response envelope models
│   ├── routers/
│   │   ├── companies.py        # Company endpoints
│   │   ├── search.py           # Search endpoint
│   │   ├── reference.py        # Reference data endpoints
│   │   ├── stats.py            # Statistics endpoints
│   │   └── system.py           # Health, schema endpoints
│   └── utils/
│       └── filters.py          # Query filter parsing
│
├── scripts/
│   └── generate_api_key.py     # API key generator
│
├── queries/                    # Test/validation SQL
│   ├── test_companies.sql
│   ├── test_financials.sql
│   └── test_overview.sql
│
└── exports/                    # Exported data files
```

---

## Database Schema

### Entity Relationship Diagram

```
                    ┌──────────────────┐
                    │    countries     │
                    │ (code PK)        │
                    └────────┬─────────┘
                             │
         ┌───────────────────┼───────────────────┐
         │                   │                   │
         ▼                   ▼                   ▼
┌─────────────────┐ ┌─────────────────┐ ┌─────────────────┐
│  legal_forms    │ │   companies     │ │ activity_codes  │
│ (id PK)         │ │ (id PK)         │ │ (code PK)       │
│ country_code FK │◄┤ country_code FK │ │                 │
│                 │ │ legal_form_id FK│ │                 │
└─────────────────┘ └────────┬────────┘ └─────────────────┘
                             │
         ┌───────────────────┼───────────────────┬──────────────────┐
         │                   │                   │                  │
         ▼                   ▼                   ▼                  ▼
┌─────────────────┐ ┌─────────────────┐ ┌─────────────────┐ ┌─────────────────┐
│company_employment│ │financial_       │ │ company_capital │ │company_         │
│ (id PK)         │ │statements (id PK)│ │ (id PK)         │ │shareholders     │
│ company_id FK   │ │ company_id FK   │ │ company_id FK   │ │ (id PK)         │
│ snapshot_date   │ │ fiscal_year     │ │                 │ │ company_id FK   │
└─────────────────┘ └─────────────────┘ └─────────────────┘ └─────────────────┘

                    ┌──────────────────┐
                    │  uuid_mapping    │
                    │ (uuid PK)        │◄── Links financial data
                    │ company_code     │    to companies
                    └──────────────────┘
```

### Table Definitions

#### Reference Tables

**countries**
```sql
CREATE TABLE countries (
    code CHAR(2) PRIMARY KEY,      -- ISO 3166-1 alpha-2 (LT, LV, EE)
    name TEXT NOT NULL,            -- English name
    name_local TEXT                -- Native name
);
```

**legal_forms**
```sql
CREATE TABLE legal_forms (
    id SERIAL PRIMARY KEY,
    country_code CHAR(2) REFERENCES countries(code),
    code TEXT NOT NULL,            -- Form code (310, 320, etc.)
    name TEXT NOT NULL,            -- Full name
    UNIQUE(country_code, code)
);
```
Lithuanian legal forms:
| Code | Name | English |
|------|------|---------|
| 310 | Uždaroji akcinė bendrovė | Private Limited Company (UAB) |
| 320 | Akcinė bendrovė | Public Limited Company (AB) |
| 140 | Mažoji bendrija | Small Partnership (MB) |
| 305 | Viešoji įstaiga | Public Institution (VšĮ) |
| 610 | Individuali įmonė | Sole Proprietorship (IĮ) |

**activity_codes**
```sql
CREATE TABLE activity_codes (
    code TEXT PRIMARY KEY,         -- EVRK/NACE code
    name TEXT NOT NULL,            -- Lithuanian name
    name_en TEXT,                  -- English name
    level INT,                     -- Hierarchy level (1-5)
    parent_code TEXT,              -- Parent code for hierarchy
    notes TEXT
);
```

**uuid_mapping**
```sql
CREATE TABLE uuid_mapping (
    uuid UUID PRIMARY KEY,         -- UUID from financial systems
    company_code TEXT NOT NULL,    -- ja_kodas
    company_name TEXT
);
```
**Critical**: Financial data sources use UUIDs. This table bridges them to `company_code`.

#### Combined View

**company_with_contacts** - Joins company_overview with contact data
```sql
CREATE VIEW company_with_contacts AS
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
```
This view is used by the API to serve contact data alongside company data.

#### Core Tables

**companies**
```sql
CREATE TABLE companies (
    id BIGSERIAL PRIMARY KEY,
    country_code CHAR(2) NOT NULL REFERENCES countries(code),
    company_code TEXT NOT NULL,    -- ja_kodas (9-digit for Lithuania)
    name TEXT NOT NULL,
    name_search TEXT,              -- Lowercase for search

    legal_form_id INT REFERENCES legal_forms(id),
    status TEXT,                   -- Status name
    status_code TEXT,              -- Status code
    status_date DATE,

    address TEXT,
    municipality TEXT,             -- From SODRA

    vat_code TEXT,                 -- LT + 9/12 digits
    vat_registered_date DATE,

    registration_date DATE,

    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),

    UNIQUE(country_code, company_code)
);
```

**company_employment**
```sql
CREATE TABLE company_employment (
    id BIGSERIAL PRIMARY KEY,
    company_id BIGINT NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
    snapshot_date DATE NOT NULL,   -- Date of the data
    employee_count INT,
    activity_code TEXT,            -- EVRK code
    activity_name TEXT,
    sodra_debt DECIMAL(15,2),
    sodra_deferred_debt DECIMAL(15,2),
    UNIQUE(company_id, snapshot_date)
);
```

**financial_statements**
```sql
CREATE TABLE financial_statements (
    id BIGSERIAL PRIMARY KEY,
    company_id BIGINT NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
    fiscal_year INT NOT NULL,
    period_start DATE,
    period_end DATE,

    -- Income Statement
    revenue DECIMAL(18,2),              -- PARDAVIMO PAJAMOS
    cost_of_sales DECIMAL(18,2),
    gross_profit DECIMAL(18,2),
    operating_profit DECIMAL(18,2),
    net_profit DECIMAL(18,2),           -- GRYNASIS PELNAS

    -- Balance Sheet
    total_assets DECIMAL(18,2),
    non_current_assets DECIMAL(18,2),   -- ILGALAIKIS TURTAS
    current_assets DECIMAL(18,2),       -- TRUMPALAIKIS TURTAS
    total_equity DECIMAL(18,2),         -- NUOSAVAS KAPITALAS
    total_liabilities DECIMAL(18,2),

    -- Raw JSON for all line items
    raw_income JSONB,
    raw_balance JSONB,

    UNIQUE(company_id, fiscal_year)
);
```

**company_capital**
```sql
CREATE TABLE company_capital (
    id BIGSERIAL PRIMARY KEY,
    company_id BIGINT NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
    amount DECIMAL(18,2),
    currency TEXT DEFAULT 'EUR',
    effective_date DATE
);
```

**company_shareholders**
```sql
CREATE TABLE company_shareholders (
    id BIGSERIAL PRIMARY KEY,
    company_id BIGINT NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
    lt_individuals INT DEFAULT 0,       -- Lithuanian individual shareholders
    lt_legal_entities INT DEFAULT 0,    -- Lithuanian corporate shareholders
    foreign_individuals INT DEFAULT 0,
    foreign_legal_entities INT DEFAULT 0
);
```

#### Contact Data Tables (from rekvizitai.vz.lt)

**scrape_queue** - Tracks scraping progress
```sql
CREATE TABLE scrape_queue (
    id BIGSERIAL PRIMARY KEY,
    company_id BIGINT NOT NULL REFERENCES companies(id),
    company_code TEXT NOT NULL,
    company_name TEXT NOT NULL,
    generated_slug TEXT,
    status TEXT NOT NULL DEFAULT 'pending',  -- pending, success, failed, skipped
    attempts INT DEFAULT 0,
    last_attempt_at TIMESTAMP,
    last_http_status INT,
    last_error TEXT,
    created_at TIMESTAMP DEFAULT NOW(),
    completed_at TIMESTAMP,
    UNIQUE(company_id)
);
```

**company_contacts** - Scraped contact data
```sql
CREATE TABLE company_contacts (
    id BIGSERIAL PRIMARY KEY,
    company_id BIGINT NOT NULL REFERENCES companies(id),
    company_code TEXT NOT NULL,
    source TEXT NOT NULL DEFAULT 'rekvizitai.vz.lt',
    source_url TEXT,
    scraped_at TIMESTAMP DEFAULT NOW(),

    -- Contact info
    email TEXT,
    website TEXT,
    phones TEXT[],              -- Array of phone numbers

    -- Social media
    facebook TEXT,
    linkedin TEXT,
    instagram TEXT,
    twitter TEXT,
    youtube TEXT,

    -- Manager/Director
    manager_name TEXT,

    -- Additional data
    rekvizitai_rating DECIMAL(3,1),
    logo_url TEXT,
    description TEXT,

    UNIQUE(company_id)
);
```

#### Materialized View

**company_overview** - Denormalized view for fast queries
```sql
CREATE MATERIALIZED VIEW company_overview AS
SELECT
    c.id, c.country_code, c.company_code, c.name, c.name_search,
    c.address, c.municipality, c.status, c.registration_date, c.vat_code,
    lf.name as legal_form, lf.code as legal_form_code,

    -- Latest employment
    emp.employee_count, emp.snapshot_date as employment_date,
    emp.activity_code, emp.activity_name, emp.sodra_debt,

    -- Latest financials
    fin.fiscal_year, fin.revenue, fin.net_profit,
    fin.total_assets, fin.total_equity, fin.total_liabilities,

    -- Latest capital
    cap.amount as share_capital,

    -- Shareholders summary
    COALESCE(sh.lt_individuals,0) + COALESCE(sh.lt_legal_entities,0) +
    COALESCE(sh.foreign_individuals,0) + COALESCE(sh.foreign_legal_entities,0) as total_shareholders

FROM companies c
LEFT JOIN legal_forms lf ON c.legal_form_id = lf.id
LEFT JOIN LATERAL (SELECT * FROM company_employment WHERE company_id = c.id ORDER BY snapshot_date DESC LIMIT 1) emp ON true
LEFT JOIN LATERAL (SELECT * FROM financial_statements WHERE company_id = c.id ORDER BY fiscal_year DESC LIMIT 1) fin ON true
LEFT JOIN LATERAL (SELECT * FROM company_capital WHERE company_id = c.id ORDER BY effective_date DESC LIMIT 1) cap ON true
LEFT JOIN LATERAL (SELECT * FROM company_shareholders WHERE company_id = c.id LIMIT 1) sh ON true;
```

### Indexes

Key indexes for performance:
```sql
-- Company lookups
CREATE INDEX idx_companies_name_trgm ON companies USING gin(name_search gin_trgm_ops);
CREATE INDEX idx_companies_country_code ON companies(country_code, company_code);

-- Employment queries
CREATE INDEX idx_employment_company ON company_employment(company_id);
CREATE INDEX idx_employment_date ON company_employment(snapshot_date DESC);

-- Financial queries
CREATE INDEX idx_financials_company ON financial_statements(company_id);
CREATE INDEX idx_financials_year ON financial_statements(fiscal_year DESC);
CREATE INDEX idx_financials_revenue ON financial_statements(revenue DESC) WHERE revenue > 0;

-- Materialized view
CREATE INDEX idx_overview_name_trgm ON company_overview USING gin(name_search gin_trgm_ops);
CREATE INDEX idx_overview_employees ON company_overview(employee_count DESC NULLS LAST);
CREATE INDEX idx_overview_revenue ON company_overview(revenue DESC NULLS LAST);
```

---

## Data Sources

### Overview

| Source | File Pattern | Delimiter | Encoding | Records | Update Frequency |
|--------|--------------|-----------|----------|---------|------------------|
| JAR (Registry) | JAR_IREGISTRUOTI.csv | `\|` (pipe) | UTF-8 | 222,610 | Weekly |
| SODRA (Employment) | daily-*.csv | `;` (semicolon) | UTF-8-BOM | ~3.9M | Daily |
| VMI (Tax) | VMI_MokesciuMoketojas.csv | `,` (comma) | UTF-8 | 910,257 | Monthly |
| RC Pelnas | PelnoAtaskaita.csv | `,` (comma) | UTF-8 | 3,232,740 | Quarterly |
| RC Balansas | BalansoAtaskaita.csv | `,` (comma) | UTF-8 | 4,799,743 | Quarterly |
| UUID Mapping | JuridinisAsmuo_mapping.csv | `,` (comma) | UTF-8 | 529,504 | As needed |
| JAR Kapitalas | JAR_Kapitalas.csv | `,` (comma) | UTF-8 | 101,235 | Monthly |
| JADIS | JADIS_Dalyviai.csv | `,` (comma) | UTF-8 | 172,845 | Monthly |
| EVRK | EVRK_klasifikatorius.csv | `,` (comma) | UTF-8 | 1,771 | Rarely |

### Source Details

#### JAR_IREGISTRUOTI.csv (Master Registry)
**Source**: Registrų Centras (Centre of Registers)
**URL**: https://www.registrucentras.lt/jar/

| Column | Description | Example |
|--------|-------------|---------|
| ja_kodas | Company code (PK) | 304197060 |
| ja_pavadinimas | Company name | UAB "Adima" |
| adresas | Full address | Vilnius, T. Ševčenkos g. 19 |
| ja_reg_data | Registration date | 2016-03-03 |
| form_kodas | Legal form code | 310 |
| form_pavadinimas | Legal form name | Uždaroji akcinė bendrovė |
| stat_kodas | Status code | 0 |
| stat_pavadinimas | Status name | Teisinis stat neįregistruotas |
| stat_data_nuo | Status date | 2025-03-04 |
| formavimo_data | Data formation date | 2025-12-12 |

#### daily-*.csv (SODRA Employment)
**Source**: SODRA (State Social Insurance Fund Board)
**URL**: https://atvira.sodra.lt/

| Column | Internal Name | Description |
|--------|---------------|-------------|
| Draudėjo kodas (code) | sodra_code | SODRA employer code |
| Juridinių asmenų registro kodas (jarCode) | company_code | Links to ja_kodas |
| Pavadinimas (name) | name | Company name |
| Savivaldybė, kurioje registruota(municipality) | municipality | Municipality |
| Ekonominės veiklos rūšies kodas(ecoActCode) | activity_code | EVRK code |
| Ekonominės veiklos rūšies pavadinimas(ecoActName) | activity_name | Activity description |
| Data (date) | date | Snapshot date |
| Apdraustųjų skaičius (numInsured) | employee_count | Number of insured employees |
| Skola Sodrai(debt) | sodra_debt | Current debt to SODRA |
| Atidėta skola Sodrai(deferredDebt) | sodra_deferred_debt | Deferred debt |

**Important**: File contains daily snapshots. ETL deduplicates to keep only the latest per company.

#### PelnoAtaskaita.csv / BalansoAtaskaita.csv (Financial Statements)
**Source**: Registrų Centras (from annual reports)
**Format**: VERTICAL (one row per line item)

| Column | Description |
|--------|-------------|
| juridinis_asmuo._id | Company UUID (needs mapping!) |
| line_name | Financial line item name |
| reiksme | Value in EUR |
| laikotarpis_nuo | Period start |
| laikotarpis_iki | Period end |

**Key Line Items (Income Statement)**:
| Lithuanian Name | English | DB Column |
|-----------------|---------|-----------|
| PARDAVIMO PAJAMOS | Revenue | revenue |
| GRYNASIS PELNAS (NUOSTOLIAI) | Net Profit/Loss | net_profit |
| TIPINĖS VEIKLOS PELNAS | Operating Profit | operating_profit |

**Key Line Items (Balance Sheet)**:
| Lithuanian Name | English | DB Column |
|-----------------|---------|-----------|
| ILGALAIKIS TURTAS | Non-current Assets | non_current_assets |
| TRUMPALAIKIS TURTAS | Current Assets | current_assets |
| NUOSAVAS KAPITALAS | Equity | total_equity |
| MOKĖTINOS SUMOS IR ĮSIPAREIGOJIMAI | Liabilities | total_liabilities |

**Important**: ETL pivots vertical format to horizontal (one row per company per year).

#### VMI_MokesciuMoketojas.csv (Tax Registry)
**Source**: VMI (State Tax Inspectorate)

Key columns used:
| Column | Description |
|--------|-------------|
| ja_kodas | Company code |
| pvm_kodas | VAT number |
| pvm_iregistruota | VAT registration date |

---

## ETL Pipeline

### Load Order

The ETL pipeline must run in this order due to dependencies:

```
1. Reference Data (no dependencies)
   ├── EVRK_klasifikatorius.csv → activity_codes
   └── JuridinisAsmuo_mapping.csv → uuid_mapping

2. Master Companies (depends on: legal_forms auto-created)
   └── JAR_IREGISTRUOTI.csv → companies + legal_forms

3. Operational Data (depends on: companies)
   ├── daily-*.csv → company_employment
   └── VMI_MokesciuMoketojas.csv → companies.vat_code (UPDATE)

4. Financial Data (depends on: companies + uuid_mapping)
   ├── PelnoAtaskaita.csv → financial_statements
   └── BalansoAtaskaita.csv → financial_statements (merged)

5. Supplementary (depends on: companies + uuid_mapping)
   ├── JAR_Kapitalas.csv → company_capital
   └── JADIS_Dalyviai.csv → company_shareholders

6. Post-Load
   └── REFRESH MATERIALIZED VIEW company_overview
```

### Key Transformations

#### SODRA Deduplication
```python
# SODRA files have multiple rows per company (daily snapshots)
# Keep only the latest date per company
df_sorted = df.sort_values(['company_code', 'date'])
df_latest = df_sorted.groupby('company_code').last().reset_index()
```

#### Financial Statement Pivot
```python
# Source is vertical: one row per line item
# Target is horizontal: one row per company per year

# Group by company UUID + fiscal year
# Map line_name to columns using LINE_MAPPING
# Store unmapped items in raw_income / raw_balance JSONB
```

#### UUID Resolution
```python
# Financial data uses UUIDs, companies use ja_kodas
uuid_to_code = dict(zip(mapping_df['_id'], mapping_df['ja_kodas']))
df['company_code'] = df['juridinis_asmuo._id'].map(uuid_to_code)
```

### CLI Usage

```bash
# Full pipeline
python -m etl.load_all

# Specific step
python -m etl.load_all --step reference
python -m etl.load_all --step companies
python -m etl.load_all --step employment
python -m etl.load_all --step vat
python -m etl.load_all --step financials
python -m etl.load_all --step capital
python -m etl.load_all --step shareholders
python -m etl.load_all --step views

# Refresh view only
python -m etl.load_all --refresh-view

# Show statistics
python -m etl.load_all --stats

# Custom data directory
python -m etl.load_all --data-dir /path/to/csv/files

# Verbose logging
python -m etl.load_all -v
```

### Performance

Typical load times on standard hardware:

| Step | Records | Time |
|------|---------|------|
| reference | 531K | ~25s |
| companies | 223K | ~30s |
| employment | 3.9M → 125K | ~60s |
| vat | 910K → 119K updates | ~45s |
| financials | 8M → 1.08M | ~8min |
| capital | 101K | ~10s |
| shareholders | 173K | ~10s |
| views refresh | - | ~10s |
| **Total** | - | **~12min** |

---

## Contact Data Scraper

The system includes a web scraper that fetches contact information from rekvizitai.vz.lt for all companies.

### What It Scrapes

| Field | Description | Coverage |
|-------|-------------|----------|
| `contact_email` | Primary email address | 89% |
| `contact_phones` | Array of phone numbers | 94% |
| `contact_website` | Company website URL | 26% |
| `manager_name` | CEO/Director name | 76% |
| `facebook` | Facebook page URL | 8% |
| `linkedin` | LinkedIn company URL | 1.3% |
| `instagram` | Instagram profile URL | 2% |
| `rekvizitai_rating` | Rekvizitai's 1-10 rating | 100% |
| `description` | Company summary paragraph | 100% |

### How It Works

1. **Slug Generation**: Converts company name to URL slug
   - Remove legal forms (UAB, AB, MB, etc.)
   - Convert Lithuanian chars to ASCII (ė→e, š→s, etc.)
   - Replace spaces with underscores

2. **Page Fetching**: Requests `https://rekvizitai.vz.lt/en/company/{slug}/`

3. **Data Extraction**: Parses JSON-LD structured data + HTML

4. **Progress Tracking**: Saves status in `scrape_queue` table

### Scrape Status Values

| Status | Meaning | Count |
|--------|---------|-------|
| `success` | Found and scraped | 156,431 |
| `skipped` | Company not on rekvizitai | 52,439 |
| `failed` | Bad company name (empty slug) | 13,740 |
| `pending` | Not yet scraped | 0 |

### Running the Scraper

```bash
# Check current status
python -m etl.scrapers.rekvizitai_scraper --status

# Populate queue (first time only)
python -m etl.scrapers.rekvizitai_scraper --populate

# Run scraper (5 workers, ~4 hours for full scrape)
python -m etl.scrapers.rekvizitai_scraper --workers 5 --delay 0.3

# Run in background
nohup python -m etl.scrapers.rekvizitai_scraper --workers 5 --delay 0.3 > /tmp/scraper.log 2>&1 &

# Monitor progress
tail -f /tmp/scraper.log
```

### CLI Options

| Option | Default | Description |
|--------|---------|-------------|
| `--workers` | 5 | Number of parallel workers |
| `--delay` | 0.3 | Seconds between requests per worker |
| `--batch-size` | 100 | Companies per batch |
| `--status` | - | Show progress and exit |
| `--populate` | - | Add companies to queue and exit |

### Performance

| Workers | Delay | Rate | Time for 222K |
|---------|-------|------|---------------|
| 5 | 0.3s | ~16/sec | ~4 hours |
| 10 | 0.3s | ~30/sec | ~2 hours |

### Resumability

The scraper is fully resumable:
- Progress saved in `scrape_queue` table
- If interrupted, restart with same command
- Only `pending` companies will be processed
- Failed companies can be retried (up to 3 attempts)

---

## Deployment

### Prerequisites

- Docker & Docker Compose
- Python 3.11+
- ~10GB disk space (data files + database)

### Initial Setup

1. **Clone/Copy Project**
   ```bash
   cd /path/to/project
   ```

2. **Configure Environment**
   ```bash
   cp .env.example .env
   # Edit .env with your settings
   ```

3. **Start PostgreSQL**
   ```bash
   docker compose up -d
   # Wait for container to be healthy
   docker compose ps
   ```

4. **Install Python Dependencies**
   ```bash
   pip install -r etl/requirements.txt
   ```

5. **Place Data Files**

   Ensure CSV files are in the `DATA_DIR` specified in `.env`:
   ```
   /path/to/data/
   ├── JAR_IREGISTRUOTI.csv
   ├── daily-2025-10.csv
   ├── VMI_MokesciuMoketojas.csv
   ├── PelnoAtaskaita.csv
   ├── BalansoAtaskaita.csv
   ├── JuridinisAsmuo_mapping.csv
   ├── JAR_Kapitalas.csv
   ├── JADIS_Dalyviai.csv
   └── EVRK_klasifikatorius.csv
   ```

6. **Run ETL**
   ```bash
   python -m etl.load_all
   ```

7. **Verify**
   ```bash
   python -m etl.load_all --stats
   ```

### Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| DB_HOST | localhost | PostgreSQL host |
| DB_PORT | 5433 | PostgreSQL port |
| DB_NAME | companies | Database name |
| DB_USER | postgres | Database user |
| DB_PASSWORD | postgres | Database password |
| DATA_DIR | /home/mekopa/LT_companies_data | CSV files location |
| CHUNK_SIZE | 10000 | Rows per chunk for large files |
| LOG_LEVEL | INFO | Logging level |

### Docker Compose Configuration

```yaml
version: '3.8'
services:
  db:
    image: postgres:15-alpine
    container_name: lt_companies_db
    environment:
      POSTGRES_DB: ${DB_NAME:-companies}
      POSTGRES_USER: ${DB_USER:-postgres}
      POSTGRES_PASSWORD: ${DB_PASSWORD:-postgres}
    ports:
      - "${DB_PORT:-5433}:5432"
    volumes:
      - pgdata:/var/lib/postgresql/data
      - ./schema:/docker-entrypoint-initdb.d:ro  # Auto-runs SQL on first start
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U postgres -d companies"]
      interval: 5s
      timeout: 5s
      retries: 5
    restart: unless-stopped

volumes:
  pgdata:
```

---

## Operations

### Regular Data Updates

#### Weekly: Company Registry (JAR)
```bash
# Download new JAR_IREGISTRUOTI.csv from Registrų Centras
# Then reload:
python -m etl.load_all --step companies
python -m etl.load_all --refresh-view
```

#### Daily/Weekly: Employment Data (SODRA)
```bash
# Download new daily-YYYY-MM.csv from SODRA
# Then reload:
python -m etl.load_all --step employment
python -m etl.load_all --refresh-view
```

#### Monthly: VAT Data (VMI)
```bash
python -m etl.load_all --step vat
python -m etl.load_all --refresh-view
```

#### Quarterly: Financial Statements
```bash
# Download new PelnoAtaskaita.csv and BalansoAtaskaita.csv
# This is the longest running step (~8 min)
python -m etl.load_all --step financials
python -m etl.load_all --refresh-view
```

### Monitoring

#### Check Data Statistics
```bash
python -m etl.load_all --stats
```

Or via SQL:
```sql
SELECT * FROM data_statistics;
```

#### Check Latest Data Dates
```sql
SELECT
    MAX(snapshot_date) as latest_employment,
    (SELECT MAX(fiscal_year) FROM financial_statements) as latest_fiscal_year
FROM company_employment;
```

### Backup & Restore

#### Backup
```bash
docker exec lt_companies_db pg_dump -U postgres companies > backup_$(date +%Y%m%d).sql
```

#### Restore
```bash
docker exec -i lt_companies_db psql -U postgres companies < backup_20251213.sql
```

### Common Queries

#### Find Company by Name
```sql
SELECT company_code, name, legal_form, employee_count, revenue
FROM company_overview
WHERE name ILIKE '%search term%'
ORDER BY revenue DESC NULLS LAST
LIMIT 20;
```

#### IT Companies with Employees
```sql
SELECT company_code, name, employee_count, revenue, municipality
FROM company_overview
WHERE activity_code LIKE '62%'
  AND employee_count > 10
ORDER BY revenue DESC NULLS LAST
LIMIT 50;
```

#### Companies by Revenue Range
```sql
SELECT company_code, name, legal_form, revenue, net_profit
FROM company_overview
WHERE revenue BETWEEN 1000000 AND 10000000
  AND net_profit > 0
ORDER BY net_profit DESC
LIMIT 50;
```

#### Companies by Municipality
```sql
SELECT municipality, COUNT(*) as companies, SUM(employee_count) as employees
FROM company_overview
WHERE municipality IS NOT NULL
GROUP BY municipality
ORDER BY companies DESC
LIMIT 20;
```

---

## Extending the System

### Adding a New Country

1. **Add Country Record**
   ```sql
   INSERT INTO countries (code, name, name_local)
   VALUES ('LV', 'Latvia', 'Latvija');
   ```

2. **Create Country-Specific Loader**
   ```python
   # etl/loaders/lv_companies.py
   def load_latvian_companies(data_dir: Path, country_code: str = 'LV'):
       # Implement loader for Latvian data format
       pass
   ```

3. **Add File Configuration**
   ```python
   # etl/config.py
   FILE_CONFIGS['LV_COMPANIES.csv'] = {
       'delimiter': ';',  # Adjust per actual format
       'encoding': 'utf-8',
       'description': 'Latvian company registry',
   }
   ```

4. **Update Load Order in Orchestrator**
   ```python
   # etl/load_all.py - add to steps dict
   'lv_companies': lambda: load_latvian_companies(data_dir),
   ```

### Adding New Data Fields

1. **Add Column to Schema**
   ```sql
   ALTER TABLE companies ADD COLUMN website TEXT;
   ALTER TABLE companies ADD COLUMN email TEXT;
   ALTER TABLE companies ADD COLUMN phone TEXT;
   ```

2. **Update Materialized View**
   ```sql
   -- Drop and recreate with new columns
   DROP MATERIALIZED VIEW company_overview;
   CREATE MATERIALIZED VIEW company_overview AS ...;
   -- Recreate indexes
   ```

3. **Create Loader for New Data Source**
   ```python
   # etl/loaders/contact_info.py
   def load_contact_info(data_dir: Path):
       # Load from Apollo, web scraping, etc.
       pass
   ```

### Adding Enrichment Sources

For external enrichment (Apollo, LinkedIn, etc.):

1. **Create Enrichment Tables**
   ```sql
   CREATE TABLE company_contacts (
       id SERIAL PRIMARY KEY,
       company_id BIGINT REFERENCES companies(id),
       full_name TEXT,
       title TEXT,
       email TEXT,
       phone TEXT,
       linkedin_url TEXT,
       source TEXT,              -- 'apollo', 'linkedin', 'manual'
       fetched_at TIMESTAMP,
       created_at TIMESTAMP DEFAULT NOW()
   );

   CREATE TABLE company_enrichment (
       company_id BIGINT REFERENCES companies(id) PRIMARY KEY,
       website TEXT,
       linkedin_url TEXT,
       description TEXT,
       technologies TEXT[],
       enriched_at TIMESTAMP,
       sources TEXT[]
   );
   ```

2. **Create Enrichment Loader**
   ```python
   # etl/loaders/enrichment.py
   def load_apollo_enrichment(data_dir: Path):
       # Process Apollo API response files
       pass
   ```

---

## API Service

The REST API provides programmatic access to all company data. Built with FastAPI and asyncpg for high performance.

### Quick Start

```bash
# Install dependencies
pip install -r api/requirements.txt

# Generate API key
python scripts/generate_api_key.py premium "My Key"
# Save the generated key - it cannot be retrieved later!

# Start server
uvicorn api.main:app --host 0.0.0.0 --port 8000

# Access documentation
open http://localhost:8000/api/v1/docs
```

### Authentication

All endpoints (except `/health`) require an API key via the `X-API-Key` header.

```bash
curl -H "X-API-Key: sk_premium_your_key_here" \
  "http://localhost:8000/api/v1/companies"
```

### Response Envelope

All responses follow a consistent format:

```json
{
  "data": { ... } or [ ... ],
  "meta": {
    "timestamp": "2025-12-13T10:30:00Z",
    "request_id": "abc123",
    "version": "v1"
  },
  "pagination": {
    "total": 150000,
    "page": 1,
    "page_size": 50,
    "total_pages": 3000,
    "has_next": true,
    "has_prev": false
  },
  "links": {
    "self": "/api/v1/companies?page=1",
    "next": "/api/v1/companies?page=2"
  }
}
```

**Error Response**:
```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Invalid filter parameter",
    "details": [{"field": "revenue", "issue": "must be numeric"}],
    "request_id": "abc123"
  },
  "meta": { ... }
}
```

### Endpoints

#### Companies

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/v1/companies` | List companies with filtering, pagination |
| GET | `/api/v1/companies/{code}` | Get single company by registration code |
| POST | `/api/v1/companies/batch` | Batch lookup (max 500 codes) |
| GET | `/api/v1/companies/{code}/financials` | Financial statement history |
| GET | `/api/v1/companies/{code}/employment` | Employment history |

#### Search

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/v1/companies?q=term` | Simple text search in name |
| POST | `/api/v1/search` | Advanced search with complex filters |

#### Reference Data

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/v1/industries` | List EVRK/NACE codes |
| GET | `/api/v1/industries/{code}` | Get industry with company count |
| GET | `/api/v1/legal-forms` | List legal forms with counts |
| GET | `/api/v1/municipalities` | List municipalities with stats |
| GET | `/api/v1/countries` | List supported countries |

#### Statistics

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/v1/stats/summary` | Dataset overview |
| GET | `/api/v1/stats/by-industry` | Stats grouped by industry |
| GET | `/api/v1/stats/by-municipality` | Stats grouped by location |
| GET | `/api/v1/stats/by-legal-form` | Stats grouped by legal form |
| GET | `/api/v1/stats/by-size-band` | Stats by employee count bands |
| GET | `/api/v1/stats/by-revenue-band` | Stats by revenue bands |

#### System

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/v1/health` | Health check (no auth required) |
| GET | `/api/v1/schema` | API field definitions |

### Query Parameters

#### Pagination

| Parameter | Type | Default | Max | Description |
|-----------|------|---------|-----|-------------|
| `page` | int | 1 | 200 | Page number (1-based) |
| `page_size` | int | 50 | 500 | Results per page |

#### Field Selection

```bash
# Preset fields
GET /api/v1/companies?fields=summary
GET /api/v1/companies?fields=standard  # default
GET /api/v1/companies?fields=full

# Custom fields
GET /api/v1/companies?fields=company_code,name,revenue
```

**Presets**:
- `summary`: company_code, name, legal_form, status, municipality
- `standard`: summary + employee_count, revenue, net_profit, profit_margin, debt_ratio, activity_code, activity_name
- `metrics`: company_code, name + all derived financial metrics
- `contacts`: company_code, name, municipality + contact_email, contact_website, contact_phones, manager_name, facebook, linkedin, instagram
- `leads`: company_code, name, legal_form, municipality, employee_count, revenue, profit_margin, activity_code, activity_name + contact_email, contact_phones, contact_website, manager_name, facebook, linkedin
- `full`: all available fields including derived metrics and contact data

#### Sorting

```bash
GET /api/v1/companies?sort=revenue          # ascending
GET /api/v1/companies?sort=-revenue         # descending
GET /api/v1/companies?sort=-revenue,name    # multiple fields
```

**Sortable fields**: `name`, `revenue`, `net_profit`, `employee_count`, `total_assets`, `registration_date`, `profit_margin`, `gross_margin`, `operating_margin`, `roa`, `roe`, `debt_ratio`, `equity_ratio`, `debt_to_equity`, `revenue_per_employee`, `profit_per_employee`, `assets_per_employee`

#### Filtering

Use the syntax: `filter[field][operator]=value`

```bash
# Revenue >= 1 million
GET /api/v1/companies?filter[revenue][gte]=1000000

# IT companies (NACE code starts with 62)
GET /api/v1/companies?filter[activity_code][startswith]=62

# Companies in Vilnius or Kaunas
GET /api/v1/companies?filter[municipality][in]=Vilniaus m. sav.,Kauno m. sav.

# Employees between 50 and 100
GET /api/v1/companies?filter[employee_count][between]=50,100

# Has VAT code (not null)
GET /api/v1/companies?filter[vat_code][isnull]=false

# Name contains "Software"
GET /api/v1/companies?filter[name][contains]=Software

# Combine search and filters
GET /api/v1/companies?q=Teltonika&filter[revenue][gte]=10000000
```

**Supported Operators**:

| Operator | Example | Description |
|----------|---------|-------------|
| `eq` | `filter[status]=Veikiantis` | Equal (default if omitted) |
| `neq` | `filter[status][neq]=Likviduotas` | Not equal |
| `gt` | `filter[revenue][gt]=1000000` | Greater than |
| `gte` | `filter[revenue][gte]=1000000` | Greater than or equal |
| `lt` | `filter[employee_count][lt]=10` | Less than |
| `lte` | `filter[employee_count][lte]=100` | Less than or equal |
| `in` | `filter[municipality][in]=Vilniaus,Kauno` | In list (comma-separated) |
| `nin` | `filter[status][nin]=Likviduotas,Bankrutavęs` | Not in list |
| `startswith` | `filter[activity_code][startswith]=62` | Prefix match |
| `contains` | `filter[name][contains]=Software` | Contains (case-insensitive) |
| `isnull` | `filter[vat_code][isnull]=false` | NULL check (true/false) |
| `between` | `filter[revenue][between]=100000,500000` | Range (inclusive) |

**Filterable Fields**:
```
# Identity & Classification
company_code, name, status, municipality, legal_form, activity_code, vat_code, registration_date

# Raw Financial Data
employee_count, revenue, gross_profit, operating_profit, net_profit,
total_assets, total_equity, total_liabilities, share_capital, fiscal_year, sodra_debt

# Derived Metrics: Profitability (%)
profit_margin, gross_margin, operating_margin, roa, roe

# Derived Metrics: Leverage (ratio 0-1+)
debt_ratio, equity_ratio, debt_to_equity

# Derived Metrics: Efficiency (per employee)
revenue_per_employee, profit_per_employee, assets_per_employee

# Contact Data (from rekvizitai.vz.lt)
contact_email, contact_website, manager_name, facebook, linkedin, instagram,
rekvizitai_rating, scrape_status
```

### Example Requests

#### List IT Companies with Revenue > 5M
```bash
curl -H "X-API-Key: $API_KEY" \
  "http://localhost:8000/api/v1/companies?filter[activity_code][startswith]=62&filter[revenue][gte]=5000000&sort=-revenue&page_size=10"
```

#### Get Single Company
```bash
curl -H "X-API-Key: $API_KEY" \
  "http://localhost:8000/api/v1/companies/122351387"
```

#### Financial History
```bash
curl -H "X-API-Key: $API_KEY" \
  "http://localhost:8000/api/v1/companies/122351387/financials?from_year=2020"
```

#### Batch Lookup
```bash
curl -X POST -H "X-API-Key: $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"company_codes": ["122351387", "304197060", "123456789"]}' \
  "http://localhost:8000/api/v1/companies/batch"
```

#### Advanced Search
```bash
curl -X POST -H "X-API-Key: $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "query": "software",
    "filters": {
      "municipality": "Vilniaus m. sav.",
      "revenue": {"gte": 1000000}
    },
    "page_size": 20
  }' \
  "http://localhost:8000/api/v1/search"
```

#### Dataset Statistics
```bash
curl -H "X-API-Key: $API_KEY" \
  "http://localhost:8000/api/v1/stats/summary"
```

#### Filter by Financial Health
```bash
# Find profitable, low-debt companies
curl -H "X-API-Key: $API_KEY" \
  "http://localhost:8000/api/v1/companies?filter[profit_margin][gte]=5&filter[debt_ratio][lte]=0.5&sort=-revenue"

# High-efficiency teams (revenue per employee > 100K)
curl -H "X-API-Key: $API_KEY" \
  "http://localhost:8000/api/v1/companies?filter[revenue_per_employee][gte]=100000&sort=-revenue_per_employee"

# High ROE companies with good margins
curl -H "X-API-Key: $API_KEY" \
  "http://localhost:8000/api/v1/companies?filter[roe][gte]=15&filter[profit_margin][gte]=10"
```

#### Lead Generation Queries
```bash
# Get companies with email for outreach
curl -H "X-API-Key: $API_KEY" \
  "http://localhost:8000/api/v1/companies?fields=leads&filter[contact_email][isnull]=false&page_size=50"

# IT companies with contact info
curl -H "X-API-Key: $API_KEY" \
  "http://localhost:8000/api/v1/companies?fields=leads&filter[activity_code][startswith]=62&filter[contact_email][isnull]=false"

# Get contact data only
curl -H "X-API-Key: $API_KEY" \
  "http://localhost:8000/api/v1/companies?fields=contacts&filter[manager_name][isnull]=false&page_size=100"

# Companies with LinkedIn profiles
curl -H "X-API-Key: $API_KEY" \
  "http://localhost:8000/api/v1/companies?fields=leads&filter[linkedin][isnull]=false&sort=-revenue"

# High-revenue companies with email and manager name
curl -H "X-API-Key: $API_KEY" \
  "http://localhost:8000/api/v1/companies?fields=leads&filter[revenue][gte]=1000000&filter[contact_email][isnull]=false&filter[manager_name][isnull]=false"
```

### Derived Financial Metrics

The API provides 11 derived financial metrics calculated from raw financial data. All formulas follow industry standards (GAAP/IFRS/CFA Institute).

#### Profitability Ratios (%)

| Metric | Formula | Description | Healthy Range |
|--------|---------|-------------|---------------|
| `profit_margin` | `net_profit / revenue × 100` | % of revenue retained as net profit | 5-20% (varies by industry) |
| `gross_margin` | `gross_profit / revenue × 100` | % after direct costs | 20-60% (varies by industry) |
| `operating_margin` | `operating_profit / revenue × 100` | % after operating expenses | 10-25% |
| `roa` | `net_profit / total_assets × 100` | Return on assets - efficiency | 5-15% |
| `roe` | `net_profit / total_equity × 100` | Return on equity - shareholder return | 15-25% |

#### Leverage Ratios (decimal)

| Metric | Formula | Description | Healthy Range |
|--------|---------|-------------|---------------|
| `debt_ratio` | `total_liabilities / total_assets` | Portion financed by debt | < 0.5 (50%) |
| `equity_ratio` | `total_equity / total_assets` | Portion owned by shareholders | > 0.5 (50%) |
| `debt_to_equity` | `total_liabilities / total_equity` | Leverage ratio | < 1.5 |

#### Efficiency Ratios (per employee, EUR)

| Metric | Formula | Description | Notes |
|--------|---------|-------------|-------|
| `revenue_per_employee` | `revenue / employee_count` | Productivity measure | Higher = more productive |
| `profit_per_employee` | `net_profit / employee_count` | Efficiency measure | Higher = more efficient |
| `assets_per_employee` | `total_assets / employee_count` | Capital intensity | Varies by industry |

**Notes**:
- All metrics return `null` if required data is missing or would cause division by zero
- Profitability ratios are expressed as percentages (e.g., `profit_margin: 8.5` means 8.5%)
- Leverage ratios are expressed as decimals (e.g., `debt_ratio: 0.45` means 45%)
- Efficiency ratios are in EUR (e.g., `revenue_per_employee: 150000` means €150,000)

### Complete Field Reference

All fields available via the API (50 total):

#### Identity & Classification
| Field | Type | Description | Example |
|-------|------|-------------|---------|
| `id` | int | Internal ID | 12345 |
| `country_code` | text | ISO country code | "LT" |
| `company_code` | text | Registration code | "304197060" |
| `name` | text | Company name | "UAB Adima" |
| `legal_form` | text | Legal form name | "Uždaroji akcinė bendrovė" |
| `legal_form_code` | text | Legal form code | "310" |
| `status` | text | Company status | "Teisinis stat neįregistruotas" |
| `status_code` | text | Status code | "0" |
| `registration_date` | date | Founded date | "2016-03-03" |
| `vat_code` | text | VAT number | "LT100014047813" |

#### Location
| Field | Type | Description | Example |
|-------|------|-------------|---------|
| `address` | text | Full address | "Vilnius, T. Ševčenkos g. 19" |
| `municipality` | text | Municipality | "Vilniaus m. sav." |

#### Activity & Employment
| Field | Type | Description | Example |
|-------|------|-------------|---------|
| `activity_code` | text | EVRK/NACE code | "620100" |
| `activity_name` | text | Activity description | "Kompiuterių programavimo veikla" |
| `employee_count` | int | Number of employees | 150 |
| `employment_date` | date | Employment data date | "2025-10-31" |
| `sodra_debt` | decimal | Debt to SODRA | 0.00 |

#### Raw Financial Data
| Field | Type | Description | Example |
|-------|------|-------------|---------|
| `fiscal_year` | int | Financial year | 2024 |
| `revenue` | decimal | Sales revenue (EUR) | 5000000.00 |
| `gross_profit` | decimal | Gross profit (EUR) | 2000000.00 |
| `operating_profit` | decimal | Operating profit (EUR) | 800000.00 |
| `net_profit` | decimal | Net profit (EUR) | 600000.00 |
| `total_assets` | decimal | Total assets (EUR) | 3000000.00 |
| `total_equity` | decimal | Shareholder equity (EUR) | 1500000.00 |
| `total_liabilities` | decimal | Total liabilities (EUR) | 1500000.00 |
| `share_capital` | decimal | Registered capital (EUR) | 100000.00 |
| `total_shareholders` | int | Number of shareholders | 3 |

#### Derived Metrics: Profitability (%)
| Field | Type | Description | Formula |
|-------|------|-------------|---------|
| `profit_margin` | decimal | Net profit margin | net_profit / revenue × 100 |
| `gross_margin` | decimal | Gross margin | gross_profit / revenue × 100 |
| `operating_margin` | decimal | Operating margin | operating_profit / revenue × 100 |
| `roa` | decimal | Return on assets | net_profit / total_assets × 100 |
| `roe` | decimal | Return on equity | net_profit / total_equity × 100 |

#### Derived Metrics: Leverage (ratio)
| Field | Type | Description | Formula |
|-------|------|-------------|---------|
| `debt_ratio` | decimal | Debt ratio | total_liabilities / total_assets |
| `equity_ratio` | decimal | Equity ratio | total_equity / total_assets |
| `debt_to_equity` | decimal | Debt-to-equity | total_liabilities / total_equity |

#### Derived Metrics: Efficiency (EUR per employee)
| Field | Type | Description | Formula |
|-------|------|-------------|---------|
| `revenue_per_employee` | decimal | Revenue per employee | revenue / employee_count |
| `profit_per_employee` | decimal | Profit per employee | net_profit / employee_count |
| `assets_per_employee` | decimal | Assets per employee | total_assets / employee_count |

#### Contact Data (from rekvizitai.vz.lt)
| Field | Type | Description | Coverage |
|-------|------|-------------|----------|
| `contact_email` | text | Primary email | 89% |
| `contact_website` | text | Website URL | 26% |
| `contact_phones` | text[] | Phone numbers array | 94% |
| `manager_name` | text | CEO/Director name | 76% |
| `facebook` | text | Facebook page URL | 8% |
| `linkedin` | text | LinkedIn company URL | 1.3% |
| `instagram` | text | Instagram URL | 2% |
| `rekvizitai_rating` | decimal | 1-10 rating | 100% |
| `scrape_status` | text | Scrape result | success/skipped/failed |

**Notes**:
- Fields return `null` when data is not available
- Contact fields require successful scrape (`scrape_status = 'success'`)
- All monetary values are in EUR
- Percentages are stored as numbers (e.g., 8.5 means 8.5%)

### API Key Management

#### Generate New Key
```bash
python scripts/generate_api_key.py [tier] [name]

# Examples:
python scripts/generate_api_key.py standard "Web App"
python scripts/generate_api_key.py premium "Internal Service"
```

**Tiers**:
- `free`: 10 req/min, 500 req/day
- `standard`: 60 req/min, 10,000 req/day
- `premium`: 300 req/min, 100,000 req/day

#### API Keys Table
```sql
CREATE TABLE api_keys (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    key_hash TEXT UNIQUE NOT NULL,
    key_prefix TEXT NOT NULL,
    name TEXT NOT NULL,
    tier TEXT NOT NULL DEFAULT 'standard',
    is_active BOOLEAN DEFAULT true,
    rate_limit_per_minute INT DEFAULT 60,
    rate_limit_per_day INT DEFAULT 10000,
    owner_email TEXT,
    created_at TIMESTAMP DEFAULT NOW(),
    last_used_at TIMESTAMP,
    expires_at TIMESTAMP
);
```

### Error Codes

| HTTP Status | Code | Description |
|-------------|------|-------------|
| 400 | `VALIDATION_ERROR` | Invalid request parameters |
| 400 | `INVALID_FILTER` | Unknown field or operator |
| 401 | `UNAUTHORIZED` | Missing or invalid API key |
| 403 | `FORBIDDEN` | Key deactivated or insufficient permissions |
| 404 | `NOT_FOUND` | Resource not found |
| 429 | `RATE_LIMIT_EXCEEDED` | Too many requests |
| 500 | `INTERNAL_ERROR` | Server error |

---

## Appendix

### Data Quality Notes

1. **Company Names**: May contain extra quotes. Cleaned during load.
2. **SODRA Activity Codes**: 94% fill rate. Some companies have code "0" = unknown.
3. **Financial Data**: Only companies that file annual reports (~200K of 223K).
4. **VAT Codes**: 54% of companies are VAT payers.
5. **Status Field**: "Teisinis stat neįregistruotas" is the default/active status.

### Troubleshooting

**ETL fails with "column not found"**
- Check if source file format changed
- Verify delimiter in FILE_CONFIGS

**Materialized view refresh fails**
- Ensure no active transactions
- Check for disk space

**Slow queries**
- Run `ANALYZE company_overview;`
- Check if indexes exist: `\di` in psql

### Useful SQL

```sql
-- Rebuild all indexes
REINDEX DATABASE companies;

-- Vacuum and analyze
VACUUM ANALYZE;

-- Check table sizes
SELECT relname, pg_size_pretty(pg_total_relation_size(relid))
FROM pg_catalog.pg_statio_user_tables
ORDER BY pg_total_relation_size(relid) DESC;

-- Check index usage
SELECT indexrelname, idx_scan, idx_tup_read
FROM pg_stat_user_indexes
ORDER BY idx_scan DESC;
```

---

*Document Version: 3.0*
*Last Updated: 2025-12-14*

**Changelog**:
- v3.0: Added contact data scraping from rekvizitai.vz.lt (156K emails, 147K phones, 118K manager names)
  - New tables: `scrape_queue`, `company_contacts`
  - New view: `company_with_contacts`
  - New API presets: `contacts`, `leads`
  - New filterable fields: contact_email, manager_name, facebook, linkedin, etc.
  - Added Contact Data Scraper section with CLI documentation
- v2.1: Added 11 derived financial metrics (profitability, leverage, efficiency ratios)
- v2.0: Added complete API Service documentation with filtering, authentication, and examples
- v1.0: Initial documentation with database schema and ETL pipeline
