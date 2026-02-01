/**
 * HTTP Client for Lithuanian Company Data Service API
 */

import { config } from "../config.js";
import type {
  ApiResponse,
  Company,
  FinancialStatement,
  EmploymentSnapshot,
  Industry,
  Municipality,
  LegalForm,
  DatasetSummary,
  IndustryStats,
  MunicipalityStats,
  LegalFormStats,
  SizeBandStats,
  RevenueBandStats,
  BatchLookupData,
  ApiError,
} from "../types/api.js";

export class ApiClientError extends Error {
  constructor(
    message: string,
    public code: string,
    public status: number,
    public details?: Array<{ field?: string; issue?: string }>
  ) {
    super(message);
    this.name = "ApiClientError";
  }
}

type QueryParams = Record<string, string | number | boolean | undefined>;

class ApiClient {
  private baseUrl: string;
  private apiKey: string;
  private timeout: number;

  constructor() {
    this.baseUrl = config.apiBaseUrl;
    this.apiKey = config.apiKey;
    this.timeout = config.requestTimeout;
  }

  private buildUrl(path: string, params?: QueryParams): string {
    // Ensure baseUrl ends without slash and path starts with slash
    const base = this.baseUrl.replace(/\/$/, "");
    const cleanPath = path.startsWith("/") ? path : `/${path}`;
    const url = new URL(`${base}${cleanPath}`);

    if (params) {
      for (const [key, value] of Object.entries(params)) {
        if (value !== undefined && value !== null && value !== "") {
          url.searchParams.set(key, String(value));
        }
      }
    }

    return url.toString();
  }

  private async request<T>(
    method: "GET" | "POST",
    path: string,
    options?: {
      params?: QueryParams;
      body?: unknown;
    }
  ): Promise<ApiResponse<T>> {
    const url = this.buildUrl(path, options?.params);

    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), this.timeout);

    try {
      const response = await fetch(url, {
        method,
        headers: {
          "X-API-Key": this.apiKey,
          "Content-Type": "application/json",
          Accept: "application/json",
        },
        body: options?.body ? JSON.stringify(options.body) : undefined,
        signal: controller.signal,
      });

      clearTimeout(timeoutId);

      if (!response.ok) {
        let errorData: ApiError;
        try {
          errorData = (await response.json()) as ApiError;
        } catch {
          errorData = {
            error: {
              code: "UNKNOWN_ERROR",
              message: `HTTP ${response.status}: ${response.statusText}`,
            },
          };
        }

        throw new ApiClientError(
          errorData.error?.message || `HTTP ${response.status}`,
          errorData.error?.code || "API_ERROR",
          response.status,
          errorData.error?.details
        );
      }

      return (await response.json()) as ApiResponse<T>;
    } catch (error) {
      clearTimeout(timeoutId);

      if (error instanceof ApiClientError) {
        throw error;
      }

      if (error instanceof Error && error.name === "AbortError") {
        throw new ApiClientError(
          "Request timeout - try more specific filters to reduce results",
          "TIMEOUT",
          408
        );
      }

      throw new ApiClientError(
        error instanceof Error ? error.message : "Unknown error",
        "NETWORK_ERROR",
        0
      );
    }
  }

  // ==========================================
  // Company endpoints
  // ==========================================

  async listCompanies(params: QueryParams): Promise<ApiResponse<Company[]>> {
    return this.request<Company[]>("GET", "/companies", { params });
  }

  async getCompany(
    companyCode: string,
    fields?: string
  ): Promise<ApiResponse<Company>> {
    return this.request<Company>("GET", `/companies/${companyCode}`, {
      params: fields ? { fields } : undefined,
    });
  }

  async batchLookup(
    companyCodes: string[],
    fields?: string
  ): Promise<ApiResponse<BatchLookupData>> {
    return this.request<BatchLookupData>("POST", "/companies/batch", {
      body: { company_codes: companyCodes, fields },
    });
  }

  async getFinancials(
    companyCode: string,
    fromYear?: number,
    toYear?: number
  ): Promise<ApiResponse<FinancialStatement[]>> {
    return this.request<FinancialStatement[]>(
      "GET",
      `/companies/${companyCode}/financials`,
      {
        params: { from_year: fromYear, to_year: toYear },
      }
    );
  }

  async getEmployment(
    companyCode: string
  ): Promise<ApiResponse<EmploymentSnapshot[]>> {
    return this.request<EmploymentSnapshot[]>(
      "GET",
      `/companies/${companyCode}/employment`
    );
  }

  // ==========================================
  // Reference data endpoints
  // ==========================================

  async listIndustries(
    parent?: string,
    level?: number
  ): Promise<ApiResponse<Industry[]>> {
    return this.request<Industry[]>("GET", "/industries", {
      params: { parent, level },
    });
  }

  async getIndustry(code: string): Promise<ApiResponse<Industry>> {
    return this.request<Industry>("GET", `/industries/${code}`);
  }

  async listMunicipalities(): Promise<ApiResponse<Municipality[]>> {
    return this.request<Municipality[]>("GET", "/municipalities");
  }

  async listLegalForms(countryCode?: string): Promise<ApiResponse<LegalForm[]>> {
    return this.request<LegalForm[]>("GET", "/legal-forms", {
      params: { country_code: countryCode },
    });
  }

  // ==========================================
  // Statistics endpoints
  // ==========================================

  async getStatsSummary(): Promise<ApiResponse<DatasetSummary>> {
    return this.request<DatasetSummary>("GET", "/stats/summary");
  }

  async getStatsByIndustry(
    top: number = 20,
    level: number = 2
  ): Promise<ApiResponse<IndustryStats[]>> {
    return this.request<IndustryStats[]>("GET", "/stats/by-industry", {
      params: { top, level },
    });
  }

  async getStatsByMunicipality(
    top: number = 20
  ): Promise<ApiResponse<MunicipalityStats[]>> {
    return this.request<MunicipalityStats[]>("GET", "/stats/by-municipality", {
      params: { top },
    });
  }

  async getStatsByLegalForm(): Promise<ApiResponse<LegalFormStats[]>> {
    return this.request<LegalFormStats[]>("GET", "/stats/by-legal-form");
  }

  async getStatsBySizeBand(): Promise<ApiResponse<SizeBandStats[]>> {
    return this.request<SizeBandStats[]>("GET", "/stats/by-size-band");
  }

  async getStatsByRevenueBand(): Promise<ApiResponse<RevenueBandStats[]>> {
    return this.request<RevenueBandStats[]>("GET", "/stats/by-revenue-band");
  }
}

// Export singleton instance
export const apiClient = new ApiClient();
