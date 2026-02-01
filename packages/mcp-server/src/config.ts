import { z } from "zod";

const ConfigSchema = z.object({
  apiBaseUrl: z.string().url(),
  apiKey: z.string().min(1),
  requestTimeout: z.number().int().positive(),
  maxResultsDisplay: z.number().int().positive(),
});

export type Config = z.infer<typeof ConfigSchema>;

function loadConfig(): Config {
  const raw = {
    apiBaseUrl: process.env.LT_LEADS_API_URL || "http://localhost:8001/api/v1",
    apiKey: process.env.LT_LEADS_API_KEY || "sk_dev_test_key_12345",
    requestTimeout: parseInt(process.env.LT_LEADS_TIMEOUT || "30000", 10),
    maxResultsDisplay: parseInt(process.env.LT_LEADS_MAX_DISPLAY || "50", 10),
  };

  const result = ConfigSchema.safeParse(raw);

  if (!result.success) {
    console.error("Configuration error:", result.error.format());
    process.exit(1);
  }

  return result.data;
}

export const config = loadConfig();
