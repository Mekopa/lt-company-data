/**
 * Batch Lookup Tool
 *
 * Look up multiple companies by their registration codes in a single request.
 */

import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import { z } from "zod";
import { apiClient, ApiClientError } from "../services/api-client.js";
import { config } from "../config.js";
import { BatchLookupSchema } from "../schemas/tools.js";
import type { Company } from "../types/api.js";

const TOOL_DESCRIPTION = `Look up multiple Lithuanian companies by their registration codes in a single request.

More efficient than individual lookups when you have a list of company codes.
Maximum 500 company codes per request.

Use this when:
- You have a list of company codes from another source
- You need to enrich data with company details
- You're comparing multiple specific companies
- You want to validate a list of company codes

RETURNS:
- companies: Array of found companies with requested fields
- not_found: Array of company codes that weren't found

FIELD PRESETS:
- minimal: company_code, name only
- basic: + legal_form, status, municipality
- standard: + employee_count, revenue, profit_margin (DEFAULT)
- contacts: contact information
- leads: contacts + key metrics
- full: all fields`;

/**
 * Format company summary for batch results
 */
function formatCompanySummary(company: Company, index: number): string {
  const parts: string[] = [];

  parts.push(`${index}. ${company.name} (${company.company_code})`);

  const details: string[] = [];
  if (company.municipality) details.push(company.municipality);
  if (company.revenue !== undefined && company.revenue !== null) {
    details.push(`EUR ${Number(company.revenue).toLocaleString()}`);
  }
  if (company.employee_count) details.push(`${company.employee_count} emp`);

  if (details.length > 0) {
    parts.push(`   ${details.join(" | ")}`);
  }

  if (company.contact_email) {
    parts.push(`   Contact: ${company.contact_email}`);
  }

  return parts.join("\n");
}

/**
 * Format error for response
 */
function formatError(error: unknown): { content: Array<{ type: "text"; text: string }>; isError: true } {
  if (error instanceof ApiClientError) {
    let text = `Error: ${error.message} (${error.code})`;

    if (error.code === "VALIDATION_ERROR" && error.details) {
      text += "\n\nValidation issues:";
      for (const detail of error.details) {
        text += `\n- ${detail.field || "unknown"}: ${detail.issue || "invalid"}`;
      }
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

export function registerBatchLookup(server: McpServer): void {
  server.tool(
    "leads_batch_lookup",
    TOOL_DESCRIPTION,
    BatchLookupSchema.shape,
    async (input: z.infer<typeof BatchLookupSchema>) => {
      try {
        const response = await apiClient.batchLookup(
          input.company_codes,
          input.fields
        );

        const { companies, not_found } = response.data;
        const lines: string[] = [];

        lines.push(`# Batch Lookup Results`);
        lines.push("");
        lines.push(`Requested: ${input.company_codes.length} companies`);
        lines.push(`Found: ${companies.length}`);
        lines.push(`Not found: ${not_found.length}`);
        lines.push("");

        // Found companies
        if (companies.length > 0) {
          lines.push("## Found Companies");
          lines.push("");

          const displayCount = Math.min(companies.length, config.maxResultsDisplay);
          for (let i = 0; i < displayCount; i++) {
            lines.push(formatCompanySummary(companies[i], i + 1));
            lines.push("");
          }

          if (companies.length > config.maxResultsDisplay) {
            lines.push(
              `... and ${companies.length - config.maxResultsDisplay} more companies found.`
            );
            lines.push("");
          }
        }

        // Not found codes
        if (not_found.length > 0) {
          lines.push("## Not Found");
          lines.push("");
          lines.push("The following codes were not found in the database:");
          lines.push("");

          // Show codes in chunks
          const displayNotFound = not_found.slice(0, 50);
          lines.push(displayNotFound.join(", "));

          if (not_found.length > 50) {
            lines.push("");
            lines.push(`... and ${not_found.length - 50} more codes not found.`);
          }

          lines.push("");
          lines.push("Possible reasons:");
          lines.push("- Invalid company codes");
          lines.push("- Companies not registered in Lithuania");
          lines.push("- Recently registered (not yet in database)");
        }

        return {
          content: [{ type: "text", text: lines.join("\n") }],
        };
      } catch (error) {
        return formatError(error);
      }
    }
  );
}
