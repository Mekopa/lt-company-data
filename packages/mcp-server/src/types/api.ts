/**
 * API Response Types for Lithuanian Company Data Service
 */

// Base response wrapper
export interface ApiResponse<T> {
  data: T;
  meta: ApiMeta;
  pagination?: PaginationInfo;
  links?: PaginationLinks;
}

export interface ApiMeta {
  timestamp: string;
  request_id?: string;
  version: string;
  fields?: string;
  company_code?: string;
  count?: number;
  requested?: number;
  found?: number;
}

export interface PaginationInfo {
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
  has_next: boolean;
  has_prev: boolean;
}

export interface PaginationLinks {
  self: string;
  next: string | null;
  prev: string | null;
  first: string;
  last: string | null;
}

// Company types
export interface Company {
  id?: number;
  country_code?: string;
  company_code: string;
  name: string;
  address?: string;
  municipality?: string;
  status?: string;
  status_code?: string;
  registration_date?: string;
  vat_code?: string;
  legal_form?: string;
  legal_form_code?: string;
  employee_count?: number;
  employment_date?: string;
  activity_code?: string;
  activity_name?: string;
  sodra_debt?: number;
  fiscal_year?: number;
  revenue?: number;
  gross_profit?: number;
  operating_profit?: number;
  net_profit?: number;
  total_assets?: number;
  total_equity?: number;
  total_liabilities?: number;
  // Derived metrics
  profit_margin?: number;
  gross_margin?: number;
  operating_margin?: number;
  roa?: number;
  roe?: number;
  debt_ratio?: number;
  equity_ratio?: number;
  debt_to_equity?: number;
  revenue_per_employee?: number;
  profit_per_employee?: number;
  assets_per_employee?: number;
  // Capital
  share_capital?: number;
  total_shareholders?: number;
  // Contact info
  contact_email?: string;
  contact_website?: string;
  contact_phones?: string[];
  manager_name?: string;
  facebook?: string;
  linkedin?: string;
  instagram?: string;
  rekvizitai_rating?: number;
  scrape_status?: string;
}

export interface FinancialStatement {
  fiscal_year: number;
  period_start?: string;
  period_end?: string;
  revenue?: number;
  cost_of_sales?: number;
  gross_profit?: number;
  operating_profit?: number;
  net_profit?: number;
  total_assets?: number;
  non_current_assets?: number;
  current_assets?: number;
  total_equity?: number;
  total_liabilities?: number;
}

export interface EmploymentSnapshot {
  snapshot_date: string;
  employee_count: number;
  activity_code?: string;
  activity_name?: string;
  sodra_debt?: number;
  sodra_deferred_debt?: number;
}

// Reference data types
export interface Industry {
  code: string;
  name: string;
  level?: number;
  parent_code?: string;
  company_count?: number;
}

export interface Municipality {
  name: string;
  company_count: number;
  total_employees?: number;
  total_revenue?: number;
  avg_revenue?: number;
  avg_employees?: number;
}

export interface LegalForm {
  code: string;
  name: string;
  country_code: string;
  company_count?: number;
}

// Statistics types
export interface DatasetSummary {
  total_companies: number;
  active_companies: number;
  with_employees: number;
  with_financials: number;
  with_revenue: number;
  total_employees: number;
  total_revenue: number;
  latest_employment_date: string;
  latest_fiscal_year: number;
}

export interface IndustryStats {
  activity_code: string;
  activity_name: string;
  company_count: number;
  total_employees?: number;
  total_revenue?: number;
  avg_revenue?: number;
  total_profit?: number;
}

export interface MunicipalityStats {
  municipality: string;
  company_count: number;
  total_employees?: number;
  total_revenue?: number;
  avg_revenue?: number;
  avg_employees?: number;
}

export interface LegalFormStats {
  legal_form: string;
  company_count: number;
  total_employees?: number;
  total_revenue?: number;
  avg_revenue?: number;
}

export interface SizeBandStats {
  size_band: string;
  company_count: number;
  total_employees?: number;
  total_revenue?: number;
}

export interface RevenueBandStats {
  revenue_band: string;
  company_count: number;
  total_employees?: number;
  total_revenue?: number;
}

// Batch lookup response
export interface BatchLookupData {
  companies: Company[];
  not_found: string[];
}

// Error response
export interface ApiError {
  error: {
    code: string;
    message: string;
    details?: Array<{ field?: string; issue?: string }>;
    request_id?: string;
  };
  meta?: ApiMeta;
}
