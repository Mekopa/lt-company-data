/**
 * Get Statistics Tool
 *
 * Get dataset statistics - overall summary or segmented breakdowns.
 */

import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import { z } from "zod";
import { apiClient, ApiClientError } from "../services/api-client.js";
import { GetStatisticsSchema } from "../schemas/tools.js";
import type {
  DatasetSummary,
  IndustryStats,
  MunicipalityStats,
  LegalFormStats,
  SizeBandStats,
  RevenueBandStats,
} from "../types/api.js";

const TOOL_DESCRIPTION = `Get statistics about the Lithuanian company dataset.

SEGMENT OPTIONS:

1. summary (default) - Overall dataset statistics:
   - total_companies, active_companies
   - with_employees, with_financials, with_revenue
   - total_employees, total_revenue
   - latest_employment_date, latest_fiscal_year

2. industry - Top industries by company count:
   - activity_code, activity_name
   - company_count, total_employees, total_revenue
   Use 'top' parameter (1-100) and 'level' parameter (1-5)

3. municipality - Top municipalities by company count:
   - municipality name
   - company_count, total_employees, total_revenue

4. legal_form - Breakdown by company type:
   - UAB, MB, AB, IĮ, VšĮ, etc.
   - company_count, total_employees, total_revenue

5. size_band - Breakdown by employee count:
   - No employees, 1-9, 10-49, 50-249, 250+
   - company_count per band

6. revenue_band - Breakdown by revenue ranges:
   - No revenue, <100K, 100K-500K, 500K-1M, 1M-5M, 5M+
   - company_count per band

Use this to:
- Understand the dataset before searching
- Analyze market distribution
- Plan targeted search strategies
- Get aggregate statistics for reporting`;

/**
 * Format summary statistics
 */
function formatSummary(data: DatasetSummary): string {
  const lines: string[] = [];

  lines.push("# Dataset Summary");
  lines.push("");
  lines.push("## Company Counts");
  lines.push(`- Total Companies: ${data.total_companies?.toLocaleString() || "N/A"}`);
  lines.push(`- Active Companies: ${data.active_companies?.toLocaleString() || "N/A"}`);
  lines.push(`- With Employees: ${data.with_employees?.toLocaleString() || "N/A"}`);
  lines.push(`- With Financials: ${data.with_financials?.toLocaleString() || "N/A"}`);
  lines.push(`- With Revenue: ${data.with_revenue?.toLocaleString() || "N/A"}`);
  lines.push("");

  lines.push("## Aggregates");
  if (data.total_employees !== undefined) {
    lines.push(`- Total Employees: ${data.total_employees.toLocaleString()}`);
  }
  if (data.total_revenue !== undefined) {
    lines.push(`- Total Revenue: EUR ${Number(data.total_revenue).toLocaleString()}`);
  }
  lines.push("");

  lines.push("## Data Freshness");
  if (data.latest_employment_date) {
    lines.push(`- Latest Employment Data: ${data.latest_employment_date}`);
  }
  if (data.latest_fiscal_year) {
    lines.push(`- Latest Fiscal Year: ${data.latest_fiscal_year}`);
  }

  return lines.join("\n");
}

/**
 * Format industry statistics
 */
function formatIndustryStats(data: IndustryStats[]): string {
  const lines: string[] = [];

  lines.push("# Statistics by Industry");
  lines.push("");
  lines.push(`Top ${data.length} industries by company count:`);
  lines.push("");

  lines.push("| Code | Industry | Companies | Employees | Revenue |");
  lines.push("|------|----------|-----------|-----------|---------|");

  for (const row of data) {
    const name =
      row.activity_name.length > 30
        ? row.activity_name.substring(0, 27) + "..."
        : row.activity_name;
    const companies = row.company_count.toLocaleString();
    const employees =
      row.total_employees !== undefined
        ? row.total_employees.toLocaleString()
        : "-";
    const revenue =
      row.total_revenue !== undefined
        ? `EUR ${(Number(row.total_revenue) / 1e6).toFixed(0)}M`
        : "-";

    lines.push(`| ${row.activity_code} | ${name} | ${companies} | ${employees} | ${revenue} |`);
  }

  return lines.join("\n");
}

/**
 * Format municipality statistics
 */
function formatMunicipalityStats(data: MunicipalityStats[]): string {
  const lines: string[] = [];

  lines.push("# Statistics by Municipality");
  lines.push("");
  lines.push(`Top ${data.length} municipalities by company count:`);
  lines.push("");

  lines.push("| Municipality | Companies | Employees | Avg Revenue |");
  lines.push("|--------------|-----------|-----------|-------------|");

  for (const row of data) {
    const name =
      row.municipality.length > 25
        ? row.municipality.substring(0, 22) + "..."
        : row.municipality;
    const companies = row.company_count.toLocaleString();
    const employees =
      row.total_employees !== undefined
        ? row.total_employees.toLocaleString()
        : "-";
    const avgRevenue =
      row.avg_revenue !== undefined
        ? `EUR ${Math.round(row.avg_revenue).toLocaleString()}`
        : "-";

    lines.push(`| ${name} | ${companies} | ${employees} | ${avgRevenue} |`);
  }

  return lines.join("\n");
}

/**
 * Format legal form statistics
 */
function formatLegalFormStats(data: LegalFormStats[]): string {
  const lines: string[] = [];

  lines.push("# Statistics by Legal Form");
  lines.push("");

  lines.push("| Legal Form | Companies | Employees | Avg Revenue |");
  lines.push("|------------|-----------|-----------|-------------|");

  for (const row of data) {
    const name = row.legal_form || "Unknown";
    const companies = row.company_count.toLocaleString();
    const employees =
      row.total_employees !== undefined
        ? row.total_employees.toLocaleString()
        : "-";
    const avgRevenue =
      row.avg_revenue !== undefined
        ? `EUR ${Math.round(row.avg_revenue).toLocaleString()}`
        : "-";

    lines.push(`| ${name} | ${companies} | ${employees} | ${avgRevenue} |`);
  }

  lines.push("");
  lines.push("## Legal Form Key");
  lines.push("- **UAB**: Uždaroji akcinė bendrovė (Private Limited Company)");
  lines.push("- **MB**: Mažoji bendrija (Small Partnership)");
  lines.push("- **AB**: Akcinė bendrovė (Public Company)");
  lines.push("- **IĮ**: Individuali įmonė (Sole Proprietorship)");
  lines.push("- **VšĮ**: Viešoji įstaiga (Public Institution)");

  return lines.join("\n");
}

/**
 * Format size band statistics
 */
function formatSizeBandStats(data: SizeBandStats[]): string {
  const lines: string[] = [];

  lines.push("# Statistics by Company Size");
  lines.push("");
  lines.push("Breakdown by employee count:");
  lines.push("");

  lines.push("| Size Band | Companies | Total Employees |");
  lines.push("|-----------|-----------|-----------------|");

  for (const row of data) {
    const companies = row.company_count.toLocaleString();
    const employees =
      row.total_employees !== undefined
        ? row.total_employees.toLocaleString()
        : "-";

    lines.push(`| ${row.size_band} | ${companies} | ${employees} |`);
  }

  lines.push("");
  lines.push("## EU SME Classification");
  lines.push("- **Micro**: 1-9 employees");
  lines.push("- **Small**: 10-49 employees");
  lines.push("- **Medium**: 50-249 employees");
  lines.push("- **Large**: 250+ employees");

  return lines.join("\n");
}

/**
 * Format revenue band statistics
 */
function formatRevenueBandStats(data: RevenueBandStats[]): string {
  const lines: string[] = [];

  lines.push("# Statistics by Revenue Band");
  lines.push("");
  lines.push("Breakdown by annual revenue:");
  lines.push("");

  lines.push("| Revenue Band | Companies | Total Revenue |");
  lines.push("|--------------|-----------|---------------|");

  for (const row of data) {
    const companies = row.company_count.toLocaleString();
    const revenue =
      row.total_revenue !== undefined
        ? `EUR ${(Number(row.total_revenue) / 1e9).toFixed(1)}B`
        : "-";

    lines.push(`| ${row.revenue_band} | ${companies} | ${revenue} |`);
  }

  return lines.join("\n");
}

/**
 * Format error for response
 */
function formatError(error: unknown): { content: Array<{ type: "text"; text: string }>; isError: true } {
  if (error instanceof ApiClientError) {
    return {
      content: [{ type: "text", text: `Error: ${error.message} (${error.code})` }],
      isError: true,
    };
  }

  return {
    content: [{ type: "text", text: `Unexpected error: ${String(error)}` }],
    isError: true,
  };
}

export function registerGetStatistics(server: McpServer): void {
  server.tool(
    "leads_get_statistics",
    TOOL_DESCRIPTION,
    GetStatisticsSchema.shape,
    async (input: z.infer<typeof GetStatisticsSchema>) => {
      try {
        let text: string;

        switch (input.segment) {
          case "summary": {
            const response = await apiClient.getStatsSummary();
            text = formatSummary(response.data);
            break;
          }
          case "industry": {
            const response = await apiClient.getStatsByIndustry(input.top, input.level);
            text = formatIndustryStats(response.data);
            break;
          }
          case "municipality": {
            const response = await apiClient.getStatsByMunicipality(input.top);
            text = formatMunicipalityStats(response.data);
            break;
          }
          case "legal_form": {
            const response = await apiClient.getStatsByLegalForm();
            text = formatLegalFormStats(response.data);
            break;
          }
          case "size_band": {
            const response = await apiClient.getStatsBySizeBand();
            text = formatSizeBandStats(response.data);
            break;
          }
          case "revenue_band": {
            const response = await apiClient.getStatsByRevenueBand();
            text = formatRevenueBandStats(response.data);
            break;
          }
          default:
            text = `Unknown segment: ${input.segment}`;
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
