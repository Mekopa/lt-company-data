/**
 * List Industries Tool
 *
 * List EVRK/NACE industry codes with company counts.
 */

import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import { z } from "zod";
import { apiClient, ApiClientError } from "../services/api-client.js";
import { ListIndustriesSchema } from "../schemas/tools.js";
import type { Industry } from "../types/api.js";

const TOOL_DESCRIPTION = `List Lithuanian industry codes (EVRK - equivalent to EU NACE classification).

Returns activity codes with company counts to help you:
- Discover what industries exist in the database
- Find the correct activity_code for filtering in leads_search_companies
- Understand industry distribution

HIERARCHY LEVELS:
- Level 1: Section (A-U, single letter)
  Example: "J" = Information and Communication
- Level 2: Division (2 digits)
  Example: "62" = Computer programming, consultancy
- Level 3: Group (3 digits)
  Example: "62.0" = Computer programming activities
- Level 4: Class (4 digits)
  Example: "62.01" = Computer programming
- Level 5: Subclass (5 digits)
  Example: "62.01.1" = Custom software development

COMMON CODES:
- 62.xx = IT / Software
- 47.xx = Retail trade
- 46.xx = Wholesale trade
- 41.xx = Construction of buildings
- 68.xx = Real estate
- 56.xx = Food and beverage service

PARAMETERS:
- parent: Get sub-categories of a code (e.g., parent="62" for IT sub-codes)
- level: Get all codes at a specific level (1-5)

Use this BEFORE searching to find valid activity codes for filtering.`;

/**
 * Format industries for display
 */
function formatIndustries(industries: Industry[], parent?: string, level?: number): string {
  const lines: string[] = [];

  lines.push("# Industry Codes (EVRK/NACE)");
  lines.push("");

  if (parent) {
    lines.push(`Showing sub-categories of: ${parent}`);
  } else if (level) {
    lines.push(`Showing level ${level} codes`);
  } else {
    lines.push("Showing all top-level industry codes");
  }
  lines.push("");

  if (industries.length === 0) {
    lines.push("No industries found matching criteria.");
    return lines.join("\n");
  }

  lines.push(`Found ${industries.length} industry code(s).`);
  lines.push("");

  // Table format
  lines.push("| Code | Name | Companies |");
  lines.push("|------|------|-----------|");

  for (const ind of industries) {
    const count =
      ind.company_count !== undefined
        ? ind.company_count.toLocaleString()
        : "-";
    const name = ind.name.length > 50 ? ind.name.substring(0, 47) + "..." : ind.name;
    lines.push(`| ${ind.code} | ${name} | ${count} |`);
  }
  lines.push("");

  // Usage hints
  lines.push("## Usage");
  lines.push("");
  lines.push("To filter companies by industry in leads_search_companies:");
  lines.push("- Exact match: filter.activity_code = \"62.01\"");
  lines.push("- All sub-codes: filter.activity_code_startswith = \"62\"");
  lines.push("");
  lines.push("To see sub-categories of a code:");
  lines.push("- Use leads_list_industries with parent=\"62\"");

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

export function registerListIndustries(server: McpServer): void {
  server.tool(
    "leads_list_industries",
    TOOL_DESCRIPTION,
    ListIndustriesSchema.shape,
    async (input: z.infer<typeof ListIndustriesSchema>) => {
      try {
        const response = await apiClient.listIndustries(input.parent, input.level);
        const industries = response.data;
        const text = formatIndustries(industries, input.parent, input.level);

        return {
          content: [{ type: "text", text }],
        };
      } catch (error) {
        return formatError(error);
      }
    }
  );
}
