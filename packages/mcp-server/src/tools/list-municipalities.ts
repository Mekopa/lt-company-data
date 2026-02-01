/**
 * List Municipalities Tool
 *
 * List Lithuanian municipalities with company statistics.
 */

import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import { z } from "zod";
import { apiClient, ApiClientError } from "../services/api-client.js";
import { ListMunicipalitiesSchema } from "../schemas/tools.js";
import type { Municipality } from "../types/api.js";

const TOOL_DESCRIPTION = `List Lithuanian municipalities (cities/regions) with company statistics.

Returns all 60 Lithuanian municipalities with:
- company_count: Number of registered companies
- total_employees: Sum of all employees
- total_revenue: Sum of all company revenues
- avg_revenue: Average revenue per company
- avg_employees: Average employees per company

MAJOR CITIES (use exact spelling for filtering):
- Vilniaus m. sav. (Vilnius city municipality)
- Kauno m. sav. (Kaunas city)
- Klaipėdos m. sav. (Klaipeda city)
- Šiaulių m. sav. (Siauliai city)
- Panevėžio m. sav. (Panevezys city)

NOTE: Lithuanian names use diacritics (ė, ū, š, č, etc.)
The database accepts both forms but exact matching requires correct spelling.

Use this to:
- Discover valid municipality names for filtering
- Compare regions by business activity
- Find the correct spelling for city names
- Understand geographic distribution of companies

Results are sorted by company_count descending.`;

/**
 * Format municipalities for display
 */
function formatMunicipalities(municipalities: Municipality[]): string {
  const lines: string[] = [];

  lines.push("# Lithuanian Municipalities");
  lines.push("");
  lines.push(`Found ${municipalities.length} municipalities.`);
  lines.push("");

  // Summary table
  lines.push("| Municipality | Companies | Employees | Avg Revenue |");
  lines.push("|--------------|-----------|-----------|-------------|");

  for (const mun of municipalities) {
    const companies = mun.company_count.toLocaleString();
    const employees =
      mun.total_employees !== undefined
        ? mun.total_employees.toLocaleString()
        : "-";
    const avgRevenue =
      mun.avg_revenue !== undefined
        ? `EUR ${Math.round(mun.avg_revenue).toLocaleString()}`
        : "-";

    // Truncate long names for table
    const name =
      mun.name.length > 25 ? mun.name.substring(0, 22) + "..." : mun.name;

    lines.push(`| ${name} | ${companies} | ${employees} | ${avgRevenue} |`);
  }
  lines.push("");

  // Top 5 detailed
  lines.push("## Top 5 by Company Count");
  lines.push("");

  const top5 = municipalities.slice(0, 5);
  for (const mun of top5) {
    lines.push(`### ${mun.name}`);
    lines.push(`- Companies: ${mun.company_count.toLocaleString()}`);
    if (mun.total_employees !== undefined) {
      lines.push(`- Total Employees: ${mun.total_employees.toLocaleString()}`);
    }
    if (mun.total_revenue !== undefined) {
      lines.push(`- Total Revenue: EUR ${Number(mun.total_revenue).toLocaleString()}`);
    }
    if (mun.avg_revenue !== undefined) {
      lines.push(`- Avg Revenue/Company: EUR ${Math.round(mun.avg_revenue).toLocaleString()}`);
    }
    if (mun.avg_employees !== undefined) {
      lines.push(`- Avg Employees/Company: ${mun.avg_employees.toFixed(1)}`);
    }
    lines.push("");
  }

  // Usage hints
  lines.push("## Usage");
  lines.push("");
  lines.push("To filter companies by municipality in leads_search_companies:");
  lines.push('- Single city: filter.municipality = "Vilniaus m. sav."');
  lines.push('- Multiple cities: filter.municipality_in = "Vilniaus m. sav.,Kauno m. sav."');
  lines.push("");
  lines.push("NOTE: Use exact spelling as shown in the table above.");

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

export function registerListMunicipalities(server: McpServer): void {
  server.tool(
    "leads_list_municipalities",
    TOOL_DESCRIPTION,
    ListMunicipalitiesSchema.shape,
    async (_input: z.infer<typeof ListMunicipalitiesSchema>) => {
      try {
        const response = await apiClient.listMunicipalities();
        const municipalities = response.data;
        const text = formatMunicipalities(municipalities);

        return {
          content: [{ type: "text", text }],
        };
      } catch (error) {
        return formatError(error);
      }
    }
  );
}
