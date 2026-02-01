# Lithuanian Company Data MCP Server

MCP server for searching and analyzing 222K+ Lithuanian companies with financial data, employment records, and contact information.

## Installation

```bash
npm install
npm run build
```

## Configuration

Set environment variables or use defaults:

```bash
# API endpoint (default: http://localhost:8001/api/v1)
export LT_LEADS_API_URL=http://localhost:8001/api/v1

# API key (default: sk_dev_test_key_12345)
export LT_LEADS_API_KEY=sk_dev_test_key_12345
```

## Usage with Claude Code

Add to your `~/.claude/mcp.json`:

```json
{
  "mcpServers": {
    "lt-leads": {
      "command": "node",
      "args": ["/home/mekopa/LT_companies_data/lt-leads-mcp-server/dist/index.js"],
      "env": {
        "LT_LEADS_API_URL": "http://localhost:8001/api/v1",
        "LT_LEADS_API_KEY": "sk_dev_test_key_12345"
      }
    }
  }
}
```

Then restart Claude Code.

## Available Tools

### Data Access Tools

| Tool | Description |
|------|-------------|
| `leads_search_companies` | Search/filter companies with 46 fields, 13 operators, boolean flags |
| `leads_get_company` | Get full details for a single company |
| `leads_get_financials` | Get financial statement history (2015-2024) |
| `leads_get_employment` | Get employment history snapshots |
| `leads_batch_lookup` | Lookup up to 500 companies at once |

### Discovery Tools

| Tool | Description |
|------|-------------|
| `leads_list_industries` | List EVRK/NACE industry codes with company counts |
| `leads_list_municipalities` | List Lithuanian municipalities with statistics |
| `leads_get_statistics` | Dataset stats (summary, by-industry, by-size, etc.) |

## Example Conversations

Once configured, you can have conversations like:

> "I sell HR software, help me find potential customers"

Claude will:
1. Use `leads_get_statistics` to understand the data
2. Use `leads_list_industries` to find relevant sectors
3. Use `leads_search_companies` with appropriate filters
4. Present findings with reasoning

> "Find IT companies in Vilnius with 10-50 employees"

Claude will search with:
- `filter.activity_code_startswith = "62"`
- `filter.municipality = "Vilniaus m. sav."`
- `filter.employee_count_between = "10,50"`

## Development

```bash
# Run in development mode
npm run dev

# Build
npm run build

# Type check
npm run typecheck
```

## License

MIT
