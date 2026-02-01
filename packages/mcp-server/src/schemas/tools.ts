/**
 * Zod Schemas for MCP Tool Inputs
 *
 * These schemas define the input parameters for each tool with comprehensive
 * descriptions to guide Claude's reasoning.
 */

import { z } from "zod";

// Field presets available in the API
export const FieldPreset = z.enum([
  "minimal",
  "basic",
  "standard",
  "metrics",
  "contacts",
  "leads",
  "full",
]);
export type FieldPresetType = z.infer<typeof FieldPreset>;

// ==========================================
// Search Companies Schema
// ==========================================

export const SearchCompaniesFilterSchema = z
  .object({
    // Text exact matches
    company_code: z.string().optional().describe("Exact company code match"),
    municipality: z
      .string()
      .optional()
      .describe("City/region (e.g., 'Vilniaus m. sav.')"),
    municipality_in: z
      .string()
      .optional()
      .describe("Multiple cities, comma-separated"),
    legal_form: z
      .string()
      .optional()
      .describe("Legal form (e.g., 'UAB', 'MB', 'AB')"),
    legal_form_in: z
      .string()
      .optional()
      .describe("Multiple legal forms, comma-separated"),
    activity_code: z
      .string()
      .optional()
      .describe("Exact EVRK/NACE code (e.g., '62.01')"),
    activity_code_startswith: z
      .string()
      .optional()
      .describe("Industry prefix (e.g., '62' for IT)"),
    status: z.string().optional().describe("Company status text"),

    // Text patterns
    name_contains: z
      .string()
      .optional()
      .describe("Company name contains (case-insensitive)"),

    // Revenue filters (EUR)
    revenue_gt: z.number().optional().describe("Revenue > value"),
    revenue_gte: z.number().optional().describe("Revenue >= value"),
    revenue_lt: z.number().optional().describe("Revenue < value"),
    revenue_lte: z.number().optional().describe("Revenue <= value"),
    revenue_between: z
      .string()
      .optional()
      .describe("Revenue range 'min,max' (e.g., '100000,1000000')"),

    // Employee count filters
    employee_count_gt: z.number().int().optional().describe("Employees > value"),
    employee_count_gte: z
      .number()
      .int()
      .optional()
      .describe("Employees >= value"),
    employee_count_lt: z.number().int().optional().describe("Employees < value"),
    employee_count_lte: z
      .number()
      .int()
      .optional()
      .describe("Employees <= value"),
    employee_count_between: z
      .string()
      .optional()
      .describe("Employee range 'min,max' (e.g., '10,50')"),

    // Profit filters
    net_profit_gt: z.number().optional().describe("Net profit > value"),
    net_profit_gte: z.number().optional().describe("Net profit >= value"),

    // Derived metrics filters (percentages stored as decimals)
    profit_margin_gt: z
      .number()
      .optional()
      .describe("Profit margin > value (e.g., 10 for 10%)"),
    profit_margin_gte: z
      .number()
      .optional()
      .describe("Profit margin >= value"),
    debt_ratio_lt: z.number().optional().describe("Debt ratio < value"),
    debt_ratio_lte: z.number().optional().describe("Debt ratio <= value"),

    // Other filters
    total_assets_gte: z.number().optional().describe("Total assets >= value"),
    fiscal_year: z.number().int().optional().describe("Specific fiscal year"),
    registration_date_gte: z
      .string()
      .optional()
      .describe("Registered on or after (YYYY-MM-DD)"),
    registration_date_lte: z
      .string()
      .optional()
      .describe("Registered on or before (YYYY-MM-DD)"),
  })
  .strict();

export const SearchCompaniesSchema = z
  .object({
    // Pagination
    page: z
      .number()
      .int()
      .min(1)
      .max(200)
      .default(1)
      .describe("Page number (1-200)"),
    limit: z
      .number()
      .int()
      .min(1)
      .max(500)
      .default(50)
      .describe("Results per page (1-500)"),

    // Field selection
    fields: FieldPreset.default("standard").describe(
      "Field preset: minimal, basic, standard, metrics, contacts, leads, full"
    ),

    // Sorting
    sort: z
      .string()
      .optional()
      .describe(
        "Sort field (prefix with - for descending). Options: name, revenue, net_profit, employee_count, profit_margin, registration_date"
      ),

    // Text search
    query: z.string().optional().describe("Search company names"),

    // Boolean convenience flags
    has_email: z.boolean().optional().describe("Has email address"),
    has_phone: z.boolean().optional().describe("Has phone number"),
    has_website: z.boolean().optional().describe("Has website"),
    is_profitable: z.boolean().optional().describe("Net profit > 0"),
    is_active: z
      .boolean()
      .optional()
      .describe("Company is operating (not liquidated)"),

    // Advanced filters
    filter: SearchCompaniesFilterSchema.optional().describe(
      "Advanced filters - combine as needed"
    ),
  })
  .strict();

export type SearchCompaniesInput = z.infer<typeof SearchCompaniesSchema>;

// ==========================================
// Get Company Schema
// ==========================================

export const GetCompanySchema = z
  .object({
    company_code: z
      .string()
      .min(1)
      .max(20)
      .describe("Lithuanian company registration code (9 digits)"),
    fields: FieldPreset.default("full").describe("Field preset to return"),
  })
  .strict();

export type GetCompanyInput = z.infer<typeof GetCompanySchema>;

// ==========================================
// Get Financials Schema
// ==========================================

export const GetFinancialsSchema = z
  .object({
    company_code: z.string().min(1).describe("Company registration code"),
    from_year: z
      .number()
      .int()
      .min(2000)
      .optional()
      .describe("Start year (e.g., 2020)"),
    to_year: z
      .number()
      .int()
      .max(2030)
      .optional()
      .describe("End year (e.g., 2024)"),
  })
  .strict();

export type GetFinancialsInput = z.infer<typeof GetFinancialsSchema>;

// ==========================================
// Get Employment Schema
// ==========================================

export const GetEmploymentSchema = z
  .object({
    company_code: z.string().min(1).describe("Company registration code"),
  })
  .strict();

export type GetEmploymentInput = z.infer<typeof GetEmploymentSchema>;

// ==========================================
// Batch Lookup Schema
// ==========================================

export const BatchLookupSchema = z
  .object({
    company_codes: z
      .array(z.string())
      .min(1)
      .max(500)
      .describe("Array of company registration codes (max 500)"),
    fields: FieldPreset.default("standard").describe("Field preset to return"),
  })
  .strict();

export type BatchLookupInput = z.infer<typeof BatchLookupSchema>;

// ==========================================
// List Industries Schema
// ==========================================

export const ListIndustriesSchema = z
  .object({
    parent: z
      .string()
      .optional()
      .describe("Parent code to get sub-categories (e.g., '62' for IT sub-codes)"),
    level: z
      .number()
      .int()
      .min(1)
      .max(5)
      .optional()
      .describe("Hierarchy level: 1=section, 2=division, 3=group, 4=class, 5=subclass"),
  })
  .strict();

export type ListIndustriesInput = z.infer<typeof ListIndustriesSchema>;

// ==========================================
// List Municipalities Schema
// ==========================================

export const ListMunicipalitiesSchema = z.object({}).strict();

export type ListMunicipalitiesInput = z.infer<typeof ListMunicipalitiesSchema>;

// ==========================================
// Get Statistics Schema
// ==========================================

export const StatisticsSegment = z.enum([
  "summary",
  "industry",
  "municipality",
  "legal_form",
  "size_band",
  "revenue_band",
]);

export const GetStatisticsSchema = z
  .object({
    segment: StatisticsSegment.default("summary").describe(
      "Type of statistics: summary (overall), industry, municipality, legal_form, size_band, revenue_band"
    ),
    top: z
      .number()
      .int()
      .min(1)
      .max(100)
      .default(20)
      .describe("Number of top items for segmented stats"),
    level: z
      .number()
      .int()
      .min(1)
      .max(5)
      .default(2)
      .describe("Activity code level for industry stats (2=division recommended)"),
  })
  .strict();

export type GetStatisticsInput = z.infer<typeof GetStatisticsSchema>;
