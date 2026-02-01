/**
 * Search Companies Tool
 *
 * Main search tool for finding Lithuanian companies with comprehensive filtering.
 */

import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import { z } from "zod";
import { apiClient, ApiClientError } from "../services/api-client.js";
import { config } from "../config.js";
import {
  SearchCompaniesSchema,
  type SearchCompaniesInput,
} from "../schemas/tools.js";
import type { Company } from "../types/api.js";

const TOOL_DESCRIPTION = `Search Lithuanian companies with powerful filtering. Use this as your primary tool for finding companies.

DATABASE: 222,000+ Lithuanian companies with financials, employment data, and contacts.

FILTERS (use filter object):
- Text: municipality, legal_form, activity_code, status, name_contains
- Numeric: revenue, employee_count, net_profit, profit_margin, total_assets
- Boolean flags: has_email, has_phone, has_website, is_profitable, is_active

FILTER OPERATORS (suffix to filter fields):
- _gt/_gte/_lt/_lte: numeric comparisons (e.g., revenue_gte: 100000)
- _in: match any in comma-separated list (e.g., municipality_in: "Vilniaus m. sav.,Kauno m. sav.")
- _between: range as "min,max" (e.g., employee_count_between: "10,50")
- _startswith/_contains: text patterns (e.g., activity_code_startswith: "62")

FIELD PRESETS:
- minimal: company_code, name only
- basic: + legal_form, status, municipality, address
- standard: + employee_count, revenue, net_profit, profit_margin, activity_code (DEFAULT)
- metrics: financial ratios (profit_margin, ROA, ROE, debt_ratio, etc.)
- contacts: contact info (email, phone, website, social media, manager)
- leads: best for lead generation (contacts + key metrics)
- full: all 60+ fields

SORTING: Use sort parameter with field name, prefix with - for descending.
Options: name, revenue, net_profit, employee_count, profit_margin, registration_date

PAGINATION: Returns max 500 per page. Check pagination info for more results.

EXAMPLES:
- IT companies with email: filter.activity_code_startswith="62", has_email=true
- Large profitable companies: filter.revenue_gte=1000000, is_profitable=true
- Companies in Vilnius/Kaunas: filter.municipality_in="Vilniaus m. sav.,Kauno m. sav."
- SMEs (10-50 employees): filter.employee_count_between="10,50"`;

/**
 * Convert filter object to API query parameters
 */
function buildApiParams(input: SearchCompaniesInput): Record<string, string | number | boolean> {
  const params: Record<string, string | number | boolean> = {
    page: input.page,
    page_size: input.limit,
    fields: input.fields,
  };

  if (input.sort) params.sort = input.sort;
  if (input.query) params.q = input.query;
  if (input.has_email !== undefined) params.has_email = input.has_email;
  if (input.has_phone !== undefined) params.has_phone = input.has_phone;
  if (input.has_website !== undefined) params.has_website = input.has_website;
  if (input.is_profitable !== undefined) params.is_profitable = input.is_profitable;
  if (input.is_active !== undefined) params.is_active = input.is_active;

  // Convert filter object to API filter syntax
  if (input.filter) {
    for (const [key, value] of Object.entries(input.filter)) {
      if (value === undefined || value === null || value === "") continue;

      // Parse filter key to extract field and operator
      // e.g., "revenue_gte" -> field="revenue", op="gte"
      // e.g., "municipality" -> field="municipality", op="eq"
      const opMatch = key.match(
        /^(.+?)_(gt|gte|lt|lte|in|between|startswith|contains)$/
      );

      if (opMatch) {
        const [, field, op] = opMatch;
        params[`filter[${field}][${op}]`] = value;
      } else {
        // No operator suffix means exact match
        params[`filter[${key}]`] = value;
      }
    }
  }

  return params;
}

/**
 * Format a company for display
 */
function formatCompany(company: Company, index: number): string {
  const lines: string[] = [];

  // Header with name and code
  lines.push(`${index}. ${company.name} (${company.company_code})`);

  // Key details on one line
  const details: string[] = [];
  if (company.municipality) details.push(`Location: ${company.municipality}`);
  if (company.revenue !== undefined && company.revenue !== null) {
    details.push(`Revenue: EUR ${Number(company.revenue).toLocaleString()}`);
  }
  if (company.employee_count) details.push(`Employees: ${company.employee_count}`);

  if (details.length > 0) {
    lines.push(`   ${details.join(" | ")}`);
  }

  // Industry
  if (company.activity_name) {
    lines.push(`   Industry: ${company.activity_code} - ${company.activity_name}`);
  }

  // Metrics if available
  const metrics: string[] = [];
  if (company.profit_margin !== undefined && company.profit_margin !== null) {
    metrics.push(`Margin: ${company.profit_margin}%`);
  }
  if (company.net_profit !== undefined && company.net_profit !== null) {
    const profitStr =
      company.net_profit >= 0
        ? `EUR ${Number(company.net_profit).toLocaleString()}`
        : `-EUR ${Math.abs(Number(company.net_profit)).toLocaleString()}`;
    metrics.push(`Profit: ${profitStr}`);
  }
  if (metrics.length > 0) {
    lines.push(`   Metrics: ${metrics.join(" | ")}`);
  }

  // Contact info
  const contacts: string[] = [];
  if (company.contact_email) contacts.push(`Email: ${company.contact_email}`);
  if (company.contact_website) contacts.push(`Web: ${company.contact_website}`);
  if (company.contact_phones && company.contact_phones.length > 0) {
    contacts.push(`Phone: ${company.contact_phones[0]}`);
  }
  if (contacts.length > 0) {
    lines.push(`   Contact: ${contacts.join(" | ")}`);
  }

  return lines.join("\n");
}

/**
 * Format error for response
 */
function formatError(error: unknown): { content: Array<{ type: "text"; text: string }>; isError: true } {
  if (error instanceof ApiClientError) {
    let text = `Error: ${error.message} (${error.code})`;

    if (error.code === "NOT_FOUND") {
      text += "\n\nThe requested resource was not found. Please verify the company code.";
    } else if (error.code === "VALIDATION_ERROR" && error.details) {
      text += "\n\nValidation issues:";
      for (const detail of error.details) {
        text += `\n- ${detail.field || "unknown"}: ${detail.issue || "invalid"}`;
      }
    } else if (error.code === "TIMEOUT") {
      text += "\n\nThe request timed out. Try more specific filters to reduce results.";
    } else if (error.code === "UNAUTHORIZED") {
      text += "\n\nAPI key is invalid or missing. Check LT_LEADS_API_KEY configuration.";
    }

    return {
      content: [{ type: "text", text }],
      isError: true,
    };
  }

  return {
    content: [{ type: "text", text: `Unexpected error: ${String(error)}` }],
    isError: true,
  };
}

export function registerSearchCompanies(server: McpServer): void {
  server.tool(
    "leads_search_companies",
    TOOL_DESCRIPTION,
    SearchCompaniesSchema.shape,
    async (input: z.infer<typeof SearchCompaniesSchema>) => {
      try {
        const params = buildApiParams(input);
        const response = await apiClient.listCompanies(params);

        const companies = response.data;
        const pagination = response.pagination;

        // Build response text
        let text = "";

        if (pagination) {
          text += `Found ${pagination.total.toLocaleString()} companies matching your criteria.\n\n`;

          if (companies.length === 0) {
            text += "No companies match these filters. Try:\n";
            text += "- Broadening your search criteria\n";
            text += "- Removing some filters\n";
            text += "- Using leads_list_industries to find valid activity codes\n";
            text += "- Using leads_list_municipalities to find valid city names\n";
          } else {
            text += `Showing page ${pagination.page} of ${pagination.total_pages} (${companies.length} results):\n\n`;
          }
        }

        // Format each company
        const displayCount = Math.min(companies.length, config.maxResultsDisplay);
        for (let i = 0; i < displayCount; i++) {
          text += formatCompany(companies[i], i + 1) + "\n\n";
        }

        if (companies.length > config.maxResultsDisplay) {
          text += `... and ${companies.length - config.maxResultsDisplay} more on this page.\n\n`;
        }

        // Pagination guidance
        if (pagination) {
          text += "---\n";
          text += `Pagination: Page ${pagination.page}/${pagination.total_pages} | Total: ${pagination.total.toLocaleString()}`;
          if (pagination.has_next) {
            text += `\nMore results available. Use page=${pagination.page + 1} to see next page.`;
          }
        }

        return {
          content: [{ type: "text", text }],
        };
      } catch (error) {
        return formatError(error);
      }
    }
  );
}
