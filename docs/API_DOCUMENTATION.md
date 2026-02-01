# Lithuanian Company Data API

Complete API reference for building applications.

**Base URL:** `http://localhost:8001/api/v1`
**Version:** 1.0.0

---

## Table of Contents

1. [Authentication](#authentication)
2. [Quick Start](#quick-start)
3. [Endpoints](#endpoints)
   - [Health Check](#health-check) - `GET /health`
   - [List Companies](#list-companies) - `GET /companies`
   - [Get Company](#get-company) - `GET /companies/{code}`
   - [Batch Get Companies](#batch-get-companies) - `POST /companies/batch`
   - [Search Companies](#search-companies) - `POST /search`
   - [Statistics](#statistics) - `GET /stats/summary`
   - [Reference Data](#reference-data) - `GET /municipalities`, `GET /legal-forms`, `GET /industries`
4. [Filtering](#filtering)
5. [Field Selection](#field-selection)
6. [Sorting](#sorting)
7. [Pagination](#pagination)
8. [Error Handling](#error-handling)
9. [Code Examples](#code-examples)

---

## Authentication

All endpoints except `/health` require an API key in the header.

```
X-API-Key: your_api_key_here
```

**Example:**
```bash
curl -H "X-API-Key: sk_dev_test_key_12345" http://localhost:8001/api/v1/companies
```

---

## Quick Start

### Python

```python
import httpx

API_URL = "http://localhost:8001/api/v1"
API_KEY = "sk_dev_test_key_12345"

# Create client with auth header
client = httpx.Client(headers={"X-API-Key": API_KEY})

# Get companies
response = client.get(f"{API_URL}/companies", params={
    "municipality": "Vilnius",
    "min_revenue": 100000,
    "preset": "leads",
    "limit": 10
})

data = response.json()
for company in data["data"]:
    print(f"{company['name']}: {company['contact_email']}")
```

### TypeScript

```typescript
const API_URL = "http://localhost:8001/api/v1";
const API_KEY = "sk_dev_test_key_12345";

async function getCompanies() {
  const params = new URLSearchParams({
    municipality: "Vilnius",
    min_revenue: "100000",
    preset: "leads",
    limit: "10"
  });

  const response = await fetch(`${API_URL}/companies?${params}`, {
    headers: { "X-API-Key": API_KEY }
  });

  const { data } = await response.json();
  data.forEach((company: any) => {
    console.log(`${company.name}: ${company.contact_email}`);
  });
}
```

---

## Endpoints

### Health Check

Check if the API is running.

```
GET /health
```

**Authentication:** Not required

**Response:**
```json
{
  "data": {
    "status": "healthy",
    "version": "1.0.0",
    "database": "healthy",
    "timestamp": "2025-12-14T03:07:40.215987"
  },
  "meta": {
    "timestamp": "2025-12-14T03:07:40.215994",
    "version": "v1"
  }
}
```

---

### List Companies

Get paginated list of companies with optional filtering.

```
GET /companies
```

**Query Parameters:**

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `page` | integer | 1 | Page number |
| `limit` | integer | 50 | Results per page (max: 500) |
| `fields` | string | - | Comma-separated field names |
| `preset` | string | - | Field preset name |
| `sort` | string | - | Sort field (prefix `-` for desc) |

**Filter Parameters:** See [Filtering](#filtering) section.

**Example Request:**
```bash
curl -H "X-API-Key: $API_KEY" \
  "http://localhost:8001/api/v1/companies?municipality=Vilnius&min_revenue=100000&preset=leads&limit=10"
```

**Response:**
```json
{
  "data": [
    {
      "company_code": "123456789",
      "name": "UAB Example",
      "legal_form": "UAB",
      "municipality": "Vilnius",
      "employee_count": 25,
      "revenue": 500000.00,
      "profit_margin": 0.15,
      "activity_code": "62.01",
      "activity_name": "Computer programming activities",
      "contact_email": "info@example.lt",
      "contact_phones": ["+37060012345"],
      "contact_website": "https://example.lt",
      "manager_name": "Jonas Jonaitis",
      "facebook": null,
      "linkedin": "https://linkedin.com/company/example"
    }
  ],
  "meta": {
    "timestamp": "2025-12-14T03:07:48.665421",
    "request_id": "abc123",
    "version": "v1",
    "fields": "company_code,name,..."
  },
  "pagination": {
    "total": 15234,
    "page": 1,
    "page_size": 10,
    "total_pages": 1524,
    "has_next": true,
    "has_prev": false
  },
  "links": {
    "self": "/api/v1/companies?page=1&page_size=10",
    "next": "/api/v1/companies?page=2&page_size=10",
    "prev": null,
    "first": "/api/v1/companies?page=1&page_size=10",
    "last": "/api/v1/companies?page=1524&page_size=10"
  }
}
```

---

### Get Company

Get a single company by its code.

```
GET /companies/{company_code}
```

**Path Parameters:**

| Parameter | Type | Description |
|-----------|------|-------------|
| `company_code` | string | The company registration code |

**Query Parameters:**

| Parameter | Type | Description |
|-----------|------|-------------|
| `fields` | string | Comma-separated field names |

**Example Request:**
```bash
curl -H "X-API-Key: $API_KEY" \
  "http://localhost:8001/api/v1/companies/123456789"
```

**Response:**
```json
{
  "data": {
    "id": 12345,
    "company_code": "123456789",
    "name": "UAB Example",
    "legal_form": "UAB",
    "status": "active",
    "registration_date": "2020-01-15",
    "address": "Gedimino pr. 1, Vilnius",
    "municipality": "Vilnius",
    "revenue": 500000.00,
    "profit": 75000.00,
    "profit_margin": 0.15,
    "employee_count": 25,
    "contact_email": "info@example.lt",
    "contact_phones": ["+37060012345"],
    "manager_name": "Jonas Jonaitis"
  },
  "meta": {
    "timestamp": "2025-12-14T03:07:48.665421",
    "request_id": "abc123",
    "version": "v1"
  }
}
```

**Error (404):**
```json
{
  "error": {
    "code": "NOT_FOUND",
    "message": "Company not found",
    "request_id": "abc123"
  }
}
```

---

### Batch Get Companies

Get multiple companies in a single request.

```
POST /companies/batch
```

**Request Body:**
```json
{
  "company_codes": ["123456789", "987654321", "456789123"],
  "fields": "company_code,name,contact_email,revenue"
}
```

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `company_codes` | array | Yes | List of company codes (max: 500) |
| `fields` | string | No | Comma-separated field names |

**Example Request:**
```bash
curl -X POST -H "X-API-Key: $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"company_codes": ["123456789", "987654321"]}' \
  "http://localhost:8001/api/v1/companies/batch"
```

**Response:**
```json
{
  "data": [
    {
      "company_code": "123456789",
      "name": "UAB Example",
      "contact_email": "info@example.lt",
      "revenue": 500000.00
    },
    {
      "company_code": "987654321",
      "name": "UAB Another",
      "contact_email": "hello@another.lt",
      "revenue": 250000.00
    }
  ],
  "meta": {
    "timestamp": "2025-12-14T03:07:48.665421",
    "request_id": "abc123",
    "version": "v1",
    "requested": 2,
    "found": 2
  }
}
```

---

### Search Companies

Full-text search across company names.

```
POST /search
```

**Request Body:**

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `query` | string | Yes | Search query |
| `limit` | integer | No | Maximum results (default: 20) |
| `fields` | string | No | Comma-separated field names |

**Example Request:**
```bash
curl -X POST -H "X-API-Key: $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"query": "software", "limit": 5}' \
  "http://localhost:8001/api/v1/search"
```

**Response:**
```json
{
  "data": [
    {
      "company_code": "123456789",
      "name": "UAB Software Solutions",
      "municipality": "Vilnius"
    },
    {
      "company_code": "987654321",
      "name": "Software Development MB",
      "municipality": "Kaunas"
    }
  ],
  "meta": {
    "timestamp": "2025-12-14T03:07:48.665421",
    "request_id": "abc123",
    "version": "v1",
    "query": "software",
    "count": 2
  }
}
```

---

### Statistics

Get database statistics and overview.

```
GET /stats/summary
```

**Response:**
```json
{
  "data": {
    "total_companies": 222610,
    "companies_with_financials": 89234,
    "companies_with_contacts": 156431,
    "companies_with_email": 139613,
    "companies_with_phone": 147180,
    "municipalities": 60
  },
  "meta": {
    "timestamp": "2025-12-14T03:07:48.665421",
    "version": "v1"
  }
}
```

---

### Reference Data

Get lists for populating dropdown filters.

#### Municipalities

```
GET /municipalities
```

**Response:**
```json
{
  "data": [
    { "name": "Vilniaus m. sav.", "company_count": 85230 },
    { "name": "Kauno m. sav.", "company_count": 38450 },
    { "name": "Klaipėdos m. sav.", "company_count": 18320 }
  ]
}
```

#### Legal Forms

```
GET /legal-forms
```

**Response:**
```json
{
  "data": [
    { "name": "UAB", "company_count": 145000 },
    { "name": "MB", "company_count": 52000 },
    { "name": "IĮ", "company_count": 18000 }
  ]
}
```

#### Industries (Activity Codes)

```
GET /industries
```

**Response:**
```json
{
  "data": [
    { "code": "62.01", "name": "Computer programming activities", "company_count": 4523 },
    { "code": "47.11", "name": "Retail sale in non-specialised stores", "company_count": 8234 }
  ]
}
```

---

## Filtering

### Boolean Flags (Convenience Filters)

Simple true/false filters for common use cases:

| Flag | Description | SQL Logic |
|------|-------------|-----------|
| `has_email` | Companies with email | `contact_email IS NOT NULL` |
| `has_website` | Companies with website | `contact_website IS NOT NULL` |
| `has_phone` | Companies with phone numbers | `contact_phones` array not empty |
| `is_profitable` | Profitable companies | `net_profit > 0` |
| `is_active` | Operating companies | `status_code = '0'` |

**Examples:**
```
GET /companies?has_email=true&is_profitable=true
GET /companies?has_website=true&has_phone=true
GET /companies?is_active=true&is_profitable=false  # Active but unprofitable
```

### Advanced Filter Syntax

For complex filtering, use the `filter[field][operator]=value` syntax:

**Operators:**

| Operator | Description | Example |
|----------|-------------|---------|
| `eq` | Equals (default) | `filter[municipality]=Vilnius` |
| `neq` | Not equals | `filter[status][neq]=Bankrutavęs` |
| `gt` | Greater than | `filter[revenue][gt]=100000` |
| `gte` | Greater than or equal | `filter[revenue][gte]=100000` |
| `lt` | Less than | `filter[revenue][lt]=1000000` |
| `lte` | Less than or equal | `filter[employee_count][lte]=50` |
| `in` | In list (multi-value) | `filter[municipality][in]=Vilnius,Kaunas,Klaipėda` |
| `nin` | Not in list | `filter[status][nin]=Bankrutavęs,Likviduojamas` |
| `between` | Range (inclusive) | `filter[revenue][between]=100000,1000000` |
| `startswith` | Starts with | `filter[activity_code][startswith]=62` |
| `endswith` | Ends with | `filter[name][endswith]=UAB` |
| `contains` | Contains (case-insensitive) | `filter[name][contains]=software` |
| `isnull` | Is null check | `filter[contact_email][isnull]=false` |

### Filterable Fields

| Category | Fields |
|----------|--------|
| **Identity** | `company_code`, `name`, `status`, `status_code`, `municipality`, `legal_form`, `legal_form_code`, `activity_code`, `vat_code`, `country_code` |
| **Dates** | `registration_date` |
| **Financial** | `revenue`, `gross_profit`, `operating_profit`, `net_profit`, `total_assets`, `total_equity`, `total_liabilities`, `share_capital`, `fiscal_year` |
| **Employment** | `employee_count`, `sodra_debt` |
| **Ratios** | `profit_margin`, `gross_margin`, `operating_margin`, `roa`, `roe`, `debt_ratio`, `equity_ratio`, `debt_to_equity` |
| **Efficiency** | `revenue_per_employee`, `profit_per_employee`, `assets_per_employee` |
| **Contacts** | `contact_email`, `contact_website`, `manager_name`, `facebook`, `linkedin`, `instagram` |

### Filter Examples

**Multi-city IT companies with revenue €100K-€10M:**
```
GET /companies?filter[municipality][in]=Vilnius,Kaunas&filter[activity_code][startswith]=62&filter[revenue][between]=100000,10000000
```

**Profitable companies with email and website:**
```
GET /companies?is_profitable=true&has_email=true&has_website=true&fields=leads
```

**Large companies (50+ employees) sorted by revenue:**
```
GET /companies?filter[employee_count][gte]=50&sort=-revenue
```

**High-margin companies (profit margin > 20%):**
```
GET /companies?filter[profit_margin][gt]=0.2&filter[revenue][gte]=50000&sort=-profit_margin
```

**Active companies with financial data:**
```
GET /companies?is_active=true&filter[revenue][isnull]=false&filter[net_profit][isnull]=false
```

**Companies NOT in Vilnius:**
```
GET /companies?filter[municipality][neq]=Vilniaus m. sav.
```

---

## Field Selection

### Using `fields` Parameter

Request only specific fields to reduce response size:

```
GET /companies?fields=company_code,name,contact_email,revenue
```

### Using `preset` Parameter

Use predefined field combinations:

| Preset | Description | Fields |
|--------|-------------|--------|
| `minimal` | Just identifiers | `company_code`, `name` |
| `basic` | Basic info | `company_code`, `name`, `legal_form`, `status`, `municipality`, `address` |
| `financial` | Financial data | `company_code`, `name`, `revenue`, `net_profit`, `profit_margin`, `total_equity`, `total_assets`, `employee_count` |
| `contacts` | Contact info | `company_code`, `name`, `municipality`, `contact_email`, `contact_website`, `contact_phones`, `manager_name`, `facebook`, `linkedin`, `instagram` |
| `leads` | Lead generation | `company_code`, `name`, `legal_form`, `municipality`, `employee_count`, `revenue`, `profit_margin`, `activity_code`, `activity_name`, `contact_email`, `contact_phones`, `contact_website`, `manager_name`, `facebook`, `linkedin` |
| `full` | All fields | All available fields |

**Example:**
```
GET /companies?preset=leads&municipality=Vilnius
```

---

## All Available Fields

### Company Information

| Field | Type | Description |
|-------|------|-------------|
| `id` | integer | Internal database ID |
| `company_code` | string | Official registration code |
| `name` | string | Company name |
| `legal_form` | string | Legal form (UAB, MB, IĮ, etc.) |
| `status` | string | Current status |
| `registration_date` | date | Date of registration |
| `address` | string | Registered address |
| `municipality` | string | Municipality name |

### Financial Data

| Field | Type | Description |
|-------|------|-------------|
| `revenue` | decimal | Annual revenue (EUR) |
| `net_profit` | decimal | Net profit (EUR) |
| `profit_margin` | decimal | Profit / Revenue ratio |
| `ebitda` | decimal | EBITDA (EUR) |
| `total_equity` | decimal | Shareholder equity (EUR) |
| `total_assets` | decimal | Total assets (EUR) |
| `total_liabilities` | decimal | Total liabilities (EUR) |
| `employee_count` | integer | Number of employees |
| `revenue_per_employee` | decimal | Revenue per employee (EUR) |
| `fiscal_year` | integer | Fiscal year of financial data |

### Activity

| Field | Type | Description |
|-------|------|-------------|
| `activity_code` | string | EVRK activity code |
| `activity_name` | string | Activity description |

### Contact Data

| Field | Type | Description |
|-------|------|-------------|
| `contact_email` | string | Primary email address |
| `contact_website` | string | Website URL |
| `contact_phones` | array | List of phone numbers |
| `manager_name` | string | Manager/Director name |
| `facebook` | string | Facebook page URL |
| `linkedin` | string | LinkedIn company URL |
| `instagram` | string | Instagram profile URL |
| `rekvizitai_rating` | decimal | Rating from rekvizitai.lt |
| `scrape_status` | string | Contact data status: `success`, `failed`, `skipped` |

---

## Sorting

Use the `sort` parameter to order results:

```
GET /companies?sort=revenue          # Ascending
GET /companies?sort=-revenue         # Descending (prefix with -)
```

**Sortable Fields:**
- `name`
- `revenue`
- `profit`
- `profit_margin`
- `employee_count`
- `registration_date`
- `municipality`

**Examples:**
```
GET /companies?sort=-revenue              # Largest companies first
GET /companies?sort=-employee_count       # Most employees first
GET /companies?sort=name                  # Alphabetical
GET /companies?sort=-profit_margin        # Most profitable first
```

---

## Pagination

All list endpoints return pagination information:

```json
{
  "pagination": {
    "total": 15234,
    "page": 1,
    "page_size": 50,
    "total_pages": 305,
    "has_next": true,
    "has_prev": false
  },
  "links": {
    "self": "/api/v1/companies?page=1",
    "next": "/api/v1/companies?page=2",
    "prev": null,
    "first": "/api/v1/companies?page=1",
    "last": "/api/v1/companies?page=305"
  }
}
```

### Iterating Through All Results

**Python:**
```python
def get_all_companies(client, **filters):
    companies = []
    page = 1

    while True:
        response = client.get(f"{API_URL}/companies", params={
            **filters,
            "page": page,
            "limit": 100
        })
        data = response.json()
        companies.extend(data["data"])

        if not data["pagination"]["has_next"]:
            break
        page += 1

    return companies
```

**TypeScript:**
```typescript
async function getAllCompanies(filters: Record<string, string>): Promise<Company[]> {
  const companies: Company[] = [];
  let page = 1;

  while (true) {
    const params = new URLSearchParams({ ...filters, page: String(page), limit: "100" });
    const response = await fetch(`${API_URL}/companies?${params}`, {
      headers: { "X-API-Key": API_KEY }
    });
    const data = await response.json();
    companies.push(...data.data);

    if (!data.pagination.has_next) break;
    page++;
  }

  return companies;
}
```

---

## Error Handling

### Error Response Format

```json
{
  "error": {
    "code": "ERROR_CODE",
    "message": "Human-readable error message",
    "details": [
      { "field": "min_revenue", "issue": "Must be a positive number" }
    ],
    "request_id": "abc123"
  },
  "meta": {
    "timestamp": "2025-12-14T03:07:48.665421",
    "version": "v1"
  }
}
```

### Error Codes

| HTTP Status | Error Code | Description |
|-------------|------------|-------------|
| 400 | `VALIDATION_ERROR` | Invalid request parameters |
| 401 | `UNAUTHORIZED` | Missing or invalid API key |
| 404 | `NOT_FOUND` | Resource not found |
| 429 | `RATE_LIMITED` | Too many requests |
| 500 | `INTERNAL_ERROR` | Server error |

### Handling Errors

**Python:**
```python
response = client.get(f"{API_URL}/companies/invalid")

if response.status_code == 404:
    error = response.json()["error"]
    print(f"Error: {error['message']}")
elif response.status_code == 401:
    print("Invalid API key")
elif response.status_code == 429:
    print("Rate limited - wait and retry")
```

**TypeScript:**
```typescript
const response = await fetch(`${API_URL}/companies/invalid`, {
  headers: { "X-API-Key": API_KEY }
});

if (!response.ok) {
  const { error } = await response.json();

  switch (response.status) {
    case 404:
      console.error(`Not found: ${error.message}`);
      break;
    case 401:
      console.error("Invalid API key");
      break;
    case 429:
      console.error("Rate limited");
      break;
  }
}
```

---

## Rate Limits

- **Default:** 100 requests per minute per API key
- **Batch endpoints:** Count as 1 request regardless of items requested

When rate limited, you'll receive a `429` status code. Wait and retry.

---

## Code Examples

### Python: Export Vilnius Companies to CSV

```python
import httpx
import csv

API_URL = "http://localhost:8001/api/v1"
API_KEY = "sk_dev_test_key_12345"

def export_to_csv(filename: str, filters: dict):
    client = httpx.Client(headers={"X-API-Key": API_KEY})

    with open(filename, "w", newline="", encoding="utf-8") as f:
        writer = None
        page = 1

        while True:
            response = client.get(f"{API_URL}/companies", params={
                **filters,
                "preset": "leads",
                "page": page,
                "limit": 100
            })
            data = response.json()

            if not data["data"]:
                break

            # Write header on first iteration
            if writer is None:
                writer = csv.DictWriter(f, fieldnames=data["data"][0].keys())
                writer.writeheader()

            writer.writerows(data["data"])

            if not data["pagination"]["has_next"]:
                break
            page += 1

    print(f"Exported to {filename}")

# Usage
export_to_csv("vilnius_it_companies.csv", {
    "municipality": "Vilnius",
    "activity_code": "62.01",
    "has_email": "true"
})
```

### Python: Find High-Value Leads

```python
import httpx

API_URL = "http://localhost:8001/api/v1"
API_KEY = "sk_dev_test_key_12345"

def find_leads():
    client = httpx.Client(headers={"X-API-Key": API_KEY})

    response = client.get(f"{API_URL}/companies", params={
        "municipality": "Vilnius",
        "min_revenue": 500000,
        "min_profit_margin": 0.1,
        "has_email": "true",
        "preset": "leads",
        "sort": "-revenue",
        "limit": 50
    })

    leads = response.json()["data"]

    for lead in leads:
        print(f"""
Company: {lead['name']}
Revenue: €{lead['revenue']:,.0f}
Margin:  {lead['profit_margin']*100:.1f}%
Email:   {lead['contact_email']}
Phone:   {lead['contact_phones'][0] if lead['contact_phones'] else 'N/A'}
---""")

find_leads()
```

### TypeScript: React Hook for Companies

```typescript
import { useState, useEffect } from 'react';

interface Company {
  company_code: string;
  name: string;
  contact_email: string | null;
  revenue: number | null;
}

interface UseCompaniesOptions {
  municipality?: string;
  minRevenue?: number;
  limit?: number;
}

function useCompanies(options: UseCompaniesOptions = {}) {
  const [companies, setCompanies] = useState<Company[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const fetchCompanies = async () => {
      setLoading(true);
      setError(null);

      const params = new URLSearchParams();
      if (options.municipality) params.set('municipality', options.municipality);
      if (options.minRevenue) params.set('min_revenue', String(options.minRevenue));
      if (options.limit) params.set('limit', String(options.limit));
      params.set('preset', 'leads');

      try {
        const response = await fetch(
          `http://localhost:8001/api/v1/companies?${params}`,
          { headers: { 'X-API-Key': process.env.REACT_APP_API_KEY! } }
        );

        if (!response.ok) {
          throw new Error(`HTTP ${response.status}`);
        }

        const data = await response.json();
        setCompanies(data.data);
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Failed to fetch');
      } finally {
        setLoading(false);
      }
    };

    fetchCompanies();
  }, [options.municipality, options.minRevenue, options.limit]);

  return { companies, loading, error };
}

// Usage in component
function CompanyList() {
  const { companies, loading, error } = useCompanies({
    municipality: 'Vilnius',
    minRevenue: 100000,
    limit: 20
  });

  if (loading) return <div>Loading...</div>;
  if (error) return <div>Error: {error}</div>;

  return (
    <ul>
      {companies.map(c => (
        <li key={c.company_code}>
          {c.name} - {c.contact_email || 'No email'}
        </li>
      ))}
    </ul>
  );
}
```

### TypeScript: API Client Class

```typescript
const API_URL = "http://localhost:8001/api/v1";

interface Company {
  company_code: string;
  name: string;
  legal_form?: string;
  municipality?: string;
  revenue?: number;
  profit_margin?: number;
  contact_email?: string;
  contact_phones?: string[];
  manager_name?: string;
}

interface PaginatedResponse<T> {
  data: T[];
  pagination: {
    total: number;
    page: number;
    page_size: number;
    has_next: boolean;
  };
}

class CompanyAPI {
  private apiKey: string;

  constructor(apiKey: string) {
    this.apiKey = apiKey;
  }

  private async request<T>(path: string, options: RequestInit = {}): Promise<T> {
    const response = await fetch(`${API_URL}${path}`, {
      ...options,
      headers: {
        "X-API-Key": this.apiKey,
        "Content-Type": "application/json",
        ...options.headers,
      },
    });

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.error?.message || `HTTP ${response.status}`);
    }

    return response.json();
  }

  async list(params: Record<string, string | number | boolean> = {}): Promise<PaginatedResponse<Company>> {
    const searchParams = new URLSearchParams();
    Object.entries(params).forEach(([key, value]) => {
      searchParams.set(key, String(value));
    });
    return this.request(`/companies?${searchParams}`);
  }

  async get(companyCode: string): Promise<{ data: Company }> {
    return this.request(`/companies/${companyCode}`);
  }

  async search(query: string, limit = 20): Promise<{ data: Company[] }> {
    return this.request("/search", {
      method: "POST",
      body: JSON.stringify({ query, limit }),
    });
  }

  async batch(codes: string[]): Promise<{ data: Company[] }> {
    return this.request("/companies/batch", {
      method: "POST",
      body: JSON.stringify({ company_codes: codes }),
    });
  }
}

// Usage
const api = new CompanyAPI("sk_dev_test_key_12345");

const { data: companies } = await api.list({
  municipality: "Vilnius",
  min_revenue: 100000,
  preset: "leads"
});

const { data: company } = await api.get("123456789");

const { data: results } = await api.search("software");
```

---

## Interactive Documentation

Swagger UI and ReDoc are available for interactive exploration:

- **Swagger UI:** http://localhost:8001/api/v1/docs
- **ReDoc:** http://localhost:8001/api/v1/redoc
- **OpenAPI JSON:** http://localhost:8001/api/v1/openapi.json

---

## Support

For issues or questions, check the main [DOCUMENTATION.md](./DOCUMENTATION.md) or open an issue in the repository.
