# Lithuanian Company Data Service

Database, ETL pipeline, and REST API for Lithuanian company data from government sources.

## Quick Start

### 1. Start PostgreSQL

```bash
cd lt-company-data-service
docker-compose up -d
```

This will:
- Start PostgreSQL on port 5433
- Automatically run schema SQL files from `./schema/`

### 2. Install Python dependencies

```bash
pip install -r etl/requirements.txt
pip install -r api/requirements.txt
```

### 3. Run ETL Pipeline

```bash
# Full pipeline
python -m etl.load_all

# Or run specific steps
python -m etl.load_all --step reference
python -m etl.load_all --step companies
python -m etl.load_all --step employment
python -m etl.load_all --step vat
python -m etl.load_all --step financials
python -m etl.load_all --step capital
python -m etl.load_all --step shareholders
python -m etl.load_all --step views

# Just refresh the materialized view
python -m etl.load_all --refresh-view

# Show statistics
python -m etl.load_all --stats
```

### 4. Start the API

```bash
# Generate an API key
python scripts/generate_api_key.py premium "My Key"
# Save the key! It cannot be retrieved later.

# Start the API server
uvicorn api.main:app --host 0.0.0.0 --port 8000

# Access API docs
open http://localhost:8000/api/v1/docs
```

### 5. Query via API

```bash
# Health check (no auth)
curl http://localhost:8000/api/v1/health

# List companies
curl -H "X-API-Key: YOUR_KEY" \
  "http://localhost:8000/api/v1/companies?page_size=10"

# Search with filters
curl -H "X-API-Key: YOUR_KEY" \
  "http://localhost:8000/api/v1/companies?filter[activity_code][startswith]=62&filter[revenue][gte]=1000000"

# Get single company
curl -H "X-API-Key: YOUR_KEY" \
  "http://localhost:8000/api/v1/companies/122351387"
```

### 6. Query via SQL (Alternative)

```bash
# Connect to database
psql -h localhost -p 5433 -U postgres -d companies

# Run test queries
\i queries/test_companies.sql
\i queries/test_financials.sql
\i queries/test_overview.sql
```

## Data Sources

| File | Description | Records |
|------|-------------|---------|
| JAR_IREGISTRUOTI.csv | Master company registry | 222,610 |
| daily-2025-10.csv | SODRA employment data | 3,892,536 |
| VMI_MokesciuMoketojas.csv | Tax/VAT registry | 910,257 |
| PelnoAtaskaita.csv | Profit/Loss statements | 3,232,740 |
| BalansoAtaskaita.csv | Balance sheets | 4,799,743 |
| JuridinisAsmuo_mapping.csv | UUID to ja_kodas mapping | 529,504 |
| JAR_Kapitalas.csv | Share capital | 101,235 |
| JADIS_Dalyviai.csv | Shareholder counts | 172,845 |
| EVRK_klasifikatorius.csv | Industry codes | 1,771 |

## Database Schema

### Main Tables

- `companies` - Core company data (222K records)
- `company_employment` - SODRA snapshots (latest per company)
- `financial_statements` - Yearly financials (pivoted)
- `company_capital` - Share capital
- `company_shareholders` - Shareholder counts

### Reference Tables

- `countries` - Supported countries (LT, future: LV, EE)
- `legal_forms` - UAB, AB, MB, etc.
- `activity_codes` - EVRK/NACE industry codes
- `uuid_mapping` - Links financial data to companies

### Materialized View

- `company_overview` - Denormalized view with latest data per company

## Example Queries

```sql
-- Find IT companies with employees
SELECT company_code, name, employee_count, revenue
FROM company_overview
WHERE activity_code LIKE '62%'
  AND employee_count > 10
ORDER BY revenue DESC
LIMIT 20;

-- Top companies by revenue
SELECT company_code, name, revenue, net_profit
FROM company_overview
WHERE revenue > 1000000
ORDER BY revenue DESC
LIMIT 10;

-- Companies in Vilnius
SELECT company_code, name, employee_count
FROM company_overview
WHERE municipality LIKE 'Vilniaus%'
ORDER BY employee_count DESC
LIMIT 20;
```

## API Endpoints

| Endpoint | Description |
|----------|-------------|
| `GET /api/v1/companies` | List companies with filtering |
| `GET /api/v1/companies/{code}` | Get single company |
| `POST /api/v1/companies/batch` | Batch lookup (max 500) |
| `GET /api/v1/companies/{code}/financials` | Financial history |
| `POST /api/v1/search` | Advanced search |
| `GET /api/v1/stats/summary` | Dataset statistics |
| `GET /api/v1/industries` | EVRK codes |
| `GET /api/v1/municipalities` | Municipalities |
| `GET /api/v1/health` | Health check (no auth) |

See [DOCUMENTATION.md](DOCUMENTATION.md) for full API reference.

## Project Structure

```
lt-company-data-service/
├── docker-compose.yml      # PostgreSQL
├── schema/                 # SQL schema files
│   ├── 001_reference_tables.sql
│   ├── 002_core_tables.sql
│   ├── 003_indexes.sql
│   ├── 004_views.sql
│   └── 005_api_tables.sql
├── etl/                    # Python ETL
│   ├── load_all.py         # Main entry point
│   ├── config.py           # Configuration
│   └── loaders/            # Data loaders
├── api/                    # REST API (FastAPI)
│   ├── main.py             # Application
│   ├── config.py           # Settings
│   ├── core/               # Database, auth, exceptions
│   ├── routers/            # Endpoint handlers
│   └── utils/              # Filter parsing
├── scripts/
│   └── generate_api_key.py # Key generator
├── queries/                # Test SQL queries
├── .env                    # Configuration
└── README.md
```
