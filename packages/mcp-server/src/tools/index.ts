/**
 * Tool Registration
 *
 * Registers all MCP tools with the server.
 */

import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import { registerSearchCompanies } from "./search-companies.js";
import { registerGetCompany } from "./get-company.js";
import { registerGetFinancials } from "./get-financials.js";
import { registerGetEmployment } from "./get-employment.js";
import { registerBatchLookup } from "./batch-lookup.js";
import { registerListIndustries } from "./list-industries.js";
import { registerListMunicipalities } from "./list-municipalities.js";
import { registerGetStatistics } from "./get-statistics.js";

/**
 * Register all tools with the MCP server
 */
export function registerTools(server: McpServer): void {
  // Data access tools
  registerSearchCompanies(server);
  registerGetCompany(server);
  registerGetFinancials(server);
  registerGetEmployment(server);
  registerBatchLookup(server);

  // Discovery tools
  registerListIndustries(server);
  registerListMunicipalities(server);
  registerGetStatistics(server);
}
