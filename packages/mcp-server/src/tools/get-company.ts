/**
 * Get Company Tool
 *
 * Get detailed information about a single company by registration code.
 */

import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import { z } from "zod";
import { apiClient, ApiClientError } from "../services/api-client.js";
import { GetCompanySchema } from "../schemas/tools.js";
import type { Company } from "../types/api.js";

const TOOL_DESCRIPTION = `Get detailed information about a single Lithuanian company by its registration code.

Returns comprehensive data including:
- Basic info: name, legal form, status, registration date, VAT code
- Location: address, municipality
- Financials: revenue, profit, assets, equity, liabilities (latest year)
- Metrics: profit_margin, ROA, ROE, debt_ratio, equity_ratio
- Employment: employee count, activity code, SODRA debt
- Contact: email, phone, website, social media, manager name

COMPANY CODE: Lithuanian company registration number (typically 9 digits, e.g., "302613045")

Use this when you:
- Have a specific company code and need full details
- Want to deep-dive into a company found via search
- Need contact information for outreach

Related tools:
- leads_get_financials: Get multi-year financial history
- leads_get_employment: Get employment history snapshots`;

/**
 * Format company details for display
 */
function formatCompanyDetails(company: Company): string {
  const lines: string[] = [];

  // Header
  lines.push(`# ${company.name}`);
  lines.push(`Registration Code: ${company.company_code}`);
  lines.push("");

  // Basic Information
  lines.push("## Basic Information");
  if (company.legal_form) lines.push(`- Legal Form: ${company.legal_form}`);
  if (company.status) lines.push(`- Status: ${company.status}`);
  if (company.registration_date) lines.push(`- Registered: ${company.registration_date}`);
  if (company.vat_code) lines.push(`- VAT Code: ${company.vat_code}`);
  lines.push("");

  // Location
  lines.push("## Location");
  if (company.address) lines.push(`- Address: ${company.address}`);
  if (company.municipality) lines.push(`- Municipality: ${company.municipality}`);
  lines.push("");

  // Industry
  if (company.activity_code || company.activity_name) {
    lines.push("## Industry");
    if (company.activity_code) lines.push(`- Activity Code: ${company.activity_code}`);
    if (company.activity_name) lines.push(`- Activity: ${company.activity_name}`);
    lines.push("");
  }

  // Employment
  lines.push("## Employment");
  if (company.employee_count !== undefined) {
    lines.push(`- Employees: ${company.employee_count}`);
  }
  if (company.employment_date) lines.push(`- Data Date: ${company.employment_date}`);
  if (company.sodra_debt !== undefined && company.sodra_debt > 0) {
    lines.push(`- SODRA Debt: EUR ${Number(company.sodra_debt).toLocaleString()}`);
  }
  lines.push("");

  // Financials
  if (company.fiscal_year || company.revenue !== undefined) {
    lines.push("## Financials" + (company.fiscal_year ? ` (${company.fiscal_year})` : ""));

    if (company.revenue !== undefined && company.revenue !== null) {
      lines.push(`- Revenue: EUR ${Number(company.revenue).toLocaleString()}`);
    }
    if (company.gross_profit !== undefined && company.gross_profit !== null) {
      lines.push(`- Gross Profit: EUR ${Number(company.gross_profit).toLocaleString()}`);
    }
    if (company.operating_profit !== undefined && company.operating_profit !== null) {
      lines.push(`- Operating Profit: EUR ${Number(company.operating_profit).toLocaleString()}`);
    }
    if (company.net_profit !== undefined && company.net_profit !== null) {
      const sign = company.net_profit >= 0 ? "" : "-";
      lines.push(`- Net Profit: ${sign}EUR ${Math.abs(Number(company.net_profit)).toLocaleString()}`);
    }
    lines.push("");

    if (company.total_assets !== undefined) {
      lines.push("### Balance Sheet");
      lines.push(`- Total Assets: EUR ${Number(company.total_assets).toLocaleString()}`);
      if (company.total_equity !== undefined) {
        lines.push(`- Total Equity: EUR ${Number(company.total_equity).toLocaleString()}`);
      }
      if (company.total_liabilities !== undefined) {
        lines.push(`- Total Liabilities: EUR ${Number(company.total_liabilities).toLocaleString()}`);
      }
      lines.push("");
    }
  }

  // Financial Metrics
  const metrics: string[] = [];
  if (company.profit_margin !== undefined && company.profit_margin !== null) {
    metrics.push(`Profit Margin: ${company.profit_margin}%`);
  }
  if (company.gross_margin !== undefined && company.gross_margin !== null) {
    metrics.push(`Gross Margin: ${company.gross_margin}%`);
  }
  if (company.operating_margin !== undefined && company.operating_margin !== null) {
    metrics.push(`Operating Margin: ${company.operating_margin}%`);
  }
  if (company.roa !== undefined && company.roa !== null) {
    metrics.push(`ROA: ${company.roa}%`);
  }
  if (company.roe !== undefined && company.roe !== null) {
    metrics.push(`ROE: ${company.roe}%`);
  }
  if (company.debt_ratio !== undefined && company.debt_ratio !== null) {
    metrics.push(`Debt Ratio: ${company.debt_ratio}`);
  }
  if (company.equity_ratio !== undefined && company.equity_ratio !== null) {
    metrics.push(`Equity Ratio: ${company.equity_ratio}`);
  }

  if (metrics.length > 0) {
    lines.push("## Financial Metrics");
    for (const metric of metrics) {
      lines.push(`- ${metric}`);
    }
    lines.push("");
  }

  // Efficiency metrics
  const efficiency: string[] = [];
  if (company.revenue_per_employee !== undefined && company.revenue_per_employee !== null) {
    efficiency.push(`Revenue/Employee: EUR ${Number(company.revenue_per_employee).toLocaleString()}`);
  }
  if (company.profit_per_employee !== undefined && company.profit_per_employee !== null) {
    efficiency.push(`Profit/Employee: EUR ${Number(company.profit_per_employee).toLocaleString()}`);
  }
  if (company.assets_per_employee !== undefined && company.assets_per_employee !== null) {
    efficiency.push(`Assets/Employee: EUR ${Number(company.assets_per_employee).toLocaleString()}`);
  }

  if (efficiency.length > 0) {
    lines.push("## Efficiency Metrics");
    for (const metric of efficiency) {
      lines.push(`- ${metric}`);
    }
    lines.push("");
  }

  // Capital
  if (company.share_capital !== undefined || company.total_shareholders !== undefined) {
    lines.push("## Capital & Ownership");
    if (company.share_capital !== undefined) {
      lines.push(`- Share Capital: EUR ${Number(company.share_capital).toLocaleString()}`);
    }
    if (company.total_shareholders !== undefined) {
      lines.push(`- Total Shareholders: ${company.total_shareholders}`);
    }
    lines.push("");
  }

  // Contact Information
  const hasContact =
    company.contact_email ||
    company.contact_website ||
    (company.contact_phones && company.contact_phones.length > 0) ||
    company.manager_name;

  if (hasContact) {
    lines.push("## Contact Information");
    if (company.manager_name) lines.push(`- Manager: ${company.manager_name}`);
    if (company.contact_email) lines.push(`- Email: ${company.contact_email}`);
    if (company.contact_phones && company.contact_phones.length > 0) {
      lines.push(`- Phone: ${company.contact_phones.join(", ")}`);
    }
    if (company.contact_website) lines.push(`- Website: ${company.contact_website}`);
    lines.push("");

    // Social media
    const social: string[] = [];
    if (company.facebook) social.push(`Facebook: ${company.facebook}`);
    if (company.linkedin) social.push(`LinkedIn: ${company.linkedin}`);
    if (company.instagram) social.push(`Instagram: ${company.instagram}`);

    if (social.length > 0) {
      lines.push("### Social Media");
      for (const s of social) {
        lines.push(`- ${s}`);
      }
      lines.push("");
    }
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
      text += "\n\nCompany not found. Please verify the company code is correct.";
      text += "\nLithuanian company codes are typically 9 digits (e.g., 302613045).";
    } else if (error.code === "TIMEOUT") {
      text += "\n\nThe request timed out. Please try again.";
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

export function registerGetCompany(server: McpServer): void {
  server.tool(
    "leads_get_company",
    TOOL_DESCRIPTION,
    GetCompanySchema.shape,
    async (input: z.infer<typeof GetCompanySchema>) => {
      try {
        const response = await apiClient.getCompany(input.company_code, input.fields);
        const company = response.data;

        const text = formatCompanyDetails(company);

        return {
          content: [{ type: "text", text }],
        };
      } catch (error) {
        return formatError(error);
      }
    }
  );
}
