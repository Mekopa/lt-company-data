/**
 * Get Financials Tool
 *
 * Get financial statement history for a company.
 */

import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import { z } from "zod";
import { apiClient, ApiClientError } from "../services/api-client.js";
import { GetFinancialsSchema } from "../schemas/tools.js";
import type { FinancialStatement } from "../types/api.js";

const TOOL_DESCRIPTION = `Get financial statement history for a Lithuanian company.

Returns yearly financial data including:
- Income Statement: revenue, cost of sales, gross profit, operating profit, net profit
- Balance Sheet: total assets, non-current assets, current assets, total equity, total liabilities

DATA COVERAGE: Typically 2015-2024 (varies by company)

Use this to:
- Analyze financial trends over time
- Calculate year-over-year growth
- Assess profitability trajectory
- Evaluate balance sheet changes

PARAMETERS:
- company_code: Company registration number (required)
- from_year: Start year to filter data (optional)
- to_year: End year to filter data (optional)

Results are sorted by fiscal year descending (most recent first).`;

/**
 * Format financial statements for display
 */
function formatFinancials(
  companyCode: string,
  statements: FinancialStatement[]
): string {
  const lines: string[] = [];

  lines.push(`# Financial History: ${companyCode}`);
  lines.push("");

  if (statements.length === 0) {
    lines.push("No financial statements found for this company.");
    lines.push("");
    lines.push("This could mean:");
    lines.push("- The company hasn't filed financial statements");
    lines.push("- The company is newly registered");
    lines.push("- Financial data is not available for this company type");
    return lines.join("\n");
  }

  lines.push(`Found ${statements.length} year(s) of financial data.`);
  lines.push("");

  // Summary table header
  lines.push("## Summary");
  lines.push("| Year | Revenue | Net Profit | Assets | Equity |");
  lines.push("|------|---------|------------|--------|--------|");

  for (const stmt of statements) {
    const revenue =
      stmt.revenue !== undefined
        ? `EUR ${Number(stmt.revenue).toLocaleString()}`
        : "-";
    const profit =
      stmt.net_profit !== undefined
        ? `EUR ${Number(stmt.net_profit).toLocaleString()}`
        : "-";
    const assets =
      stmt.total_assets !== undefined
        ? `EUR ${Number(stmt.total_assets).toLocaleString()}`
        : "-";
    const equity =
      stmt.total_equity !== undefined
        ? `EUR ${Number(stmt.total_equity).toLocaleString()}`
        : "-";

    lines.push(`| ${stmt.fiscal_year} | ${revenue} | ${profit} | ${assets} | ${equity} |`);
  }
  lines.push("");

  // Detailed breakdown for each year
  lines.push("## Detailed Breakdown");
  lines.push("");

  for (const stmt of statements) {
    lines.push(`### ${stmt.fiscal_year}`);

    if (stmt.period_start && stmt.period_end) {
      lines.push(`Period: ${stmt.period_start} to ${stmt.period_end}`);
    }
    lines.push("");

    // Income Statement
    lines.push("**Income Statement:**");
    if (stmt.revenue !== undefined && stmt.revenue !== null) {
      lines.push(`- Revenue: EUR ${Number(stmt.revenue).toLocaleString()}`);
    }
    if (stmt.cost_of_sales !== undefined && stmt.cost_of_sales !== null) {
      lines.push(`- Cost of Sales: EUR ${Number(stmt.cost_of_sales).toLocaleString()}`);
    }
    if (stmt.gross_profit !== undefined && stmt.gross_profit !== null) {
      lines.push(`- Gross Profit: EUR ${Number(stmt.gross_profit).toLocaleString()}`);
    }
    if (stmt.operating_profit !== undefined && stmt.operating_profit !== null) {
      lines.push(`- Operating Profit: EUR ${Number(stmt.operating_profit).toLocaleString()}`);
    }
    if (stmt.net_profit !== undefined && stmt.net_profit !== null) {
      const sign = stmt.net_profit >= 0 ? "" : "-";
      lines.push(`- Net Profit: ${sign}EUR ${Math.abs(Number(stmt.net_profit)).toLocaleString()}`);
    }
    lines.push("");

    // Balance Sheet
    lines.push("**Balance Sheet:**");
    if (stmt.total_assets !== undefined && stmt.total_assets !== null) {
      lines.push(`- Total Assets: EUR ${Number(stmt.total_assets).toLocaleString()}`);
    }
    if (stmt.non_current_assets !== undefined && stmt.non_current_assets !== null) {
      lines.push(`  - Non-current Assets: EUR ${Number(stmt.non_current_assets).toLocaleString()}`);
    }
    if (stmt.current_assets !== undefined && stmt.current_assets !== null) {
      lines.push(`  - Current Assets: EUR ${Number(stmt.current_assets).toLocaleString()}`);
    }
    if (stmt.total_equity !== undefined && stmt.total_equity !== null) {
      lines.push(`- Total Equity: EUR ${Number(stmt.total_equity).toLocaleString()}`);
    }
    if (stmt.total_liabilities !== undefined && stmt.total_liabilities !== null) {
      lines.push(`- Total Liabilities: EUR ${Number(stmt.total_liabilities).toLocaleString()}`);
    }
    lines.push("");
  }

  // Calculate growth if we have multiple years
  if (statements.length >= 2) {
    const latest = statements[0];
    const oldest = statements[statements.length - 1];

    if (
      latest.revenue !== undefined &&
      oldest.revenue !== undefined &&
      oldest.revenue > 0
    ) {
      const revenueGrowth =
        ((latest.revenue - oldest.revenue) / oldest.revenue) * 100;
      const years = latest.fiscal_year - oldest.fiscal_year;

      lines.push("## Growth Analysis");
      lines.push(`Period: ${oldest.fiscal_year} to ${latest.fiscal_year} (${years} years)`);
      lines.push(
        `- Revenue Growth: ${revenueGrowth >= 0 ? "+" : ""}${revenueGrowth.toFixed(1)}%`
      );

      if (
        latest.net_profit !== undefined &&
        oldest.net_profit !== undefined &&
        oldest.net_profit > 0
      ) {
        const profitGrowth =
          ((latest.net_profit - oldest.net_profit) / oldest.net_profit) * 100;
        lines.push(
          `- Profit Growth: ${profitGrowth >= 0 ? "+" : ""}${profitGrowth.toFixed(1)}%`
        );
      }

      if (years > 0) {
        const cagr = (Math.pow(latest.revenue / oldest.revenue, 1 / years) - 1) * 100;
        lines.push(`- Revenue CAGR: ${cagr.toFixed(1)}%`);
      }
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

export function registerGetFinancials(server: McpServer): void {
  server.tool(
    "leads_get_financials",
    TOOL_DESCRIPTION,
    GetFinancialsSchema.shape,
    async (input: z.infer<typeof GetFinancialsSchema>) => {
      try {
        const response = await apiClient.getFinancials(
          input.company_code,
          input.from_year,
          input.to_year
        );

        const statements = response.data;
        const text = formatFinancials(input.company_code, statements);

        return {
          content: [{ type: "text", text }],
        };
      } catch (error) {
        return formatError(error);
      }
    }
  );
}
