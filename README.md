# Lithuanian Company Data Platform

Comprehensive platform for searching and analyzing 222K+ Lithuanian companies with financial data, employment records, and contact information.

## Components

- **Database**: PostgreSQL with 7 normalized tables + materialized views
- **API**: FastAPI REST service with async PostgreSQL, authentication, advanced filtering
- **MCP Server**: Model Context Protocol server for Claude integration
- **ETL**: Python pipeline for ingesting government data sources

## Quick Start

### Option 1: Docker (Recommended)

```bash
# Clone the repository
git clone https://github.com/YOUR_USERNAME/lt-company-data.git
cd lt-company-data

# Copy environment configuration
cp .env.example .env
# Edit .env with your settings

# Start all services
npm run docker:up

# Check service health
npm run docker:ps

# View logs
npm run docker:logs
```

Services will be available at:
- **API**: http://localhost:8001/api/v1/docs
- **MCP**: http://localhost:3001/health
- **Database**: localhost:5432

### Option 2: Local Development

#### Prerequisites
- Node.js 18+
- Python 3.11+
- PostgreSQL 15+

#### Setup

```bash
# 1. Start PostgreSQL
npm run docker:up db  # or use your local PostgreSQL

# 2. Install and build MCP server
cd packages/mcp-server
npm install
npm run build
cd ../..

# 3. Install API dependencies
cd packages/api
pip install -r requirements.txt
cd ../..

# 4. Set environment variables
export $(cat .env | xargs)

# 5. Run API
cd packages/api
uvicorn api.main:app --reload --port 8001 &

# 6. Run MCP server
cd packages/mcp-server
npm run dev
```

## Project Structure

```
lt-company-data/
├── packages/
│   ├── mcp-server/    # TypeScript MCP server
│   ├── api/           # Python FastAPI service
│   └── etl/           # ETL pipeline
├── database/          # PostgreSQL schema & queries
│   ├── schema/        # Migration SQL files
│   └── queries/       # Example queries
├── docker/            # Docker compose configurations
├── scripts/           # Utility scripts
└── docs/              # Documentation
```

## Data Files

This repository does not include the large CSV data files (4.4GB). Data files are stored at `/home/mekopa/LT_companies_data/` and include:

- `JAR_IREGISTRUOTI.csv` - Company registry
- `daily-2025-10.csv` - Employment data
- `VMI_MokesciuMoketojas.csv` - VAT taxpayer info
- `PelnoAtaskaita.csv` - Profit & Loss statements
- `BalansoAtaskaita.csv` - Balance Sheet statements
- `JAR_Kapitalas.csv` - Share capital
- `JADIS_Dalyviai.csv` - Shareholders
- `EVRK_klasifikatorius.csv` - Industry codes

Set the `DATA_DIR` environment variable to point to your data files location.

## Documentation

- [API Documentation](docs/API_DOCUMENTATION.md) - REST API endpoints and usage
- [Full Documentation](docs/DOCUMENTATION.md) - Complete system documentation
- [MCP Server README](packages/mcp-server/README.md) - MCP server details
- [Database Schema](database/schema/) - SQL schema files

## Development

### Available Scripts

```bash
# Build all packages
npm run build

# Build MCP server only
npm run build:mcp

# Run MCP server in development mode
npm run dev:mcp

# Type check all TypeScript
npm run typecheck

# Docker commands
npm run docker:up        # Start all services
npm run docker:down      # Stop all services
npm run docker:dev       # Start in development mode
npm run docker:logs      # View logs
npm run docker:ps        # Check status
```

### Running ETL

```bash
# Install dependencies
cd packages/etl
pip install -r requirements.txt

# Load all data
python -m etl.load_all

# Load specific step
python -m etl.load_all --step reference

# Show database statistics
python -m etl.load_all --stats

# Refresh materialized view
python -m etl.load_all --refresh-view
```

## API Usage

### Authentication

All API requests require an API key:

```bash
curl -H "X-API-Key: sk_dev_test_key_12345" \
  http://localhost:8001/api/v1/companies?page_size=5
```

### Example Queries

```bash
# Search companies
curl -H "X-API-Key: YOUR_KEY" \
  "http://localhost:8001/api/v1/companies?filter[revenue][gte]=1000000&has_email=true"

# Get company details
curl -H "X-API-Key: YOUR_KEY" \
  "http://localhost:8001/api/v1/companies/123456789"

# Get financial history
curl -H "X-API-Key: YOUR_KEY" \
  "http://localhost:8001/api/v1/companies/123456789/financials"
```

## MCP Integration

Add to your Claude configuration (`~/.claude/mcp.json`):

```json
{
  "mcpServers": {
    "lt-leads": {
      "command": "node",
      "args": ["/path/to/lt-company-data/packages/mcp-server/dist/index.js"],
      "env": {
        "LT_LEADS_API_URL": "http://localhost:8001/api/v1",
        "LT_LEADS_API_KEY": "your_api_key"
      }
    }
  }
}
```

## Contributing

This is a personal project. If you find issues or have suggestions, feel free to open an issue.

## License

MIT License - see LICENSE file for details.

## Acknowledgments

Data sourced from Lithuanian government registries:
- JAR (Register of Legal Entities)
- SODRA (Social Insurance)
- VMI (Tax Authority)
