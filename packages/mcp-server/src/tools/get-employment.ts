/**
 * Get Employment Tool
 *
 * Get employment history snapshots for a company.
 */

import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import { z } from "zod";
import { apiClient, ApiClientError } from "../services/api-client.js";
import { GetEmploymentSchema } from "../schemas/tools.js";
import type { EmploymentSnapshot } from "../types/api.js";

const TOOL_DESCRIPTION = `Get employment history for a Lithuanian company from SODRA (social insurance).

Returns employment snapshots with:
- snapshot_date: When the data was recorded
- employee_count: Number of employees at that time
- activity_code/activity_name: Primary business activity
- sodra_debt: Social insurance debt (if any)
- sodra_deferred_debt: Deferred social insurance debt

DATA SOURCE: SODRA (Lithuanian Social Insurance Fund Board)

Use this to:
- Track employment changes over time
- See when company grew or downsized
- Check for social insurance debt issues
- Verify current employee count

NOTE: Currently the database contains limited historical snapshots.
More historical data may be added in future updates.`;

/**
 * Format employment history for display
 */
function formatEmployment(
  companyCode: string,
  snapshots: EmploymentSnapshot[]
): string {
  const lines: string[] = [];

  lines.push(`# Employment History: ${companyCode}`);
  lines.push("");

  if (snapshots.length === 0) {
    lines.push("No employment data found for this company.");
    lines.push("");
    lines.push("This could mean:");
    lines.push("- The company has no registered employees with SODRA");
    lines.push("- The company is newly registered");
    lines.push("- Employment data is not yet available");
    return lines.join("\n");
  }

  lines.push(`Found ${snapshots.length} employment snapshot(s).`);
  lines.push("");

  // Table format
  lines.push("| Date | Employees | Activity | SODRA Debt |");
  lines.push("|------|-----------|----------|------------|");

  for (const snap of snapshots) {
    const employees = snap.employee_count.toString();
    const activity = snap.activity_code
      ? `${snap.activity_code}${snap.activity_name ? ` - ${snap.activity_name.substring(0, 30)}` : ""}`
      : "-";
    const debt =
      snap.sodra_debt !== undefined && snap.sodra_debt > 0
        ? `EUR ${Number(snap.sodra_debt).toLocaleString()}`
        : "-";

    lines.push(`| ${snap.snapshot_date} | ${employees} | ${activity} | ${debt} |`);
  }
  lines.push("");

  // Detailed breakdown
  lines.push("## Details");
  lines.push("");

  for (const snap of snapshots) {
    lines.push(`### ${snap.snapshot_date}`);
    lines.push(`- Employee Count: ${snap.employee_count}`);
    if (snap.activity_code) {
      lines.push(`- Activity Code: ${snap.activity_code}`);
    }
    if (snap.activity_name) {
      lines.push(`- Activity: ${snap.activity_name}`);
    }
    if (snap.sodra_debt !== undefined && snap.sodra_debt > 0) {
      lines.push(`- SODRA Debt: EUR ${Number(snap.sodra_debt).toLocaleString()}`);
    }
    if (snap.sodra_deferred_debt !== undefined && snap.sodra_deferred_debt > 0) {
      lines.push(`- Deferred Debt: EUR ${Number(snap.sodra_deferred_debt).toLocaleString()}`);
    }
    lines.push("");
  }

  // Employment trend if we have multiple snapshots
  if (snapshots.length >= 2) {
    const latest = snapshots[0];
    const oldest = snapshots[snapshots.length - 1];
    const change = latest.employee_count - oldest.employee_count;
    const percentChange =
      oldest.employee_count > 0
        ? ((change / oldest.employee_count) * 100).toFixed(1)
        : "N/A";

    lines.push("## Trend");
    lines.push(`- Period: ${oldest.snapshot_date} to ${latest.snapshot_date}`);
    lines.push(`- Change: ${change >= 0 ? "+" : ""}${change} employees (${percentChange}%)`);
    lines.push(`- Current: ${latest.employee_count} employees`);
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

export function registerGetEmployment(server: McpServer): void {
  server.tool(
    "leads_get_employment",
    TOOL_DESCRIPTION,
    GetEmploymentSchema.shape,
    async (input: z.infer<typeof GetEmploymentSchema>) => {
      try {
        const response = await apiClient.getEmployment(input.company_code);
        const snapshots = response.data;
        const text = formatEmployment(input.company_code, snapshots);

        return {
          content: [{ type: "text", text }],
        };
      } catch (error) {
        return formatError(error);
      }
    }
  );
}
