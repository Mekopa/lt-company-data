#!/usr/bin/env node
/**
 * Lithuanian Company Data MCP Server
 *
 * Provides tools to search and analyze 222K+ Lithuanian companies
 * with financial data, employment records, and contact information.
 *
 * Supports two transport modes:
 * - stdio: For local CLI usage (default)
 * - http: For Docker/remote deployment (set MCP_TRANSPORT=http)
 */

import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import { StdioServerTransport } from "@modelcontextprotocol/sdk/server/stdio.js";
import { StreamableHTTPServerTransport } from "@modelcontextprotocol/sdk/server/streamableHttp.js";
import { registerTools } from "./tools/index.js";
import { config } from "./config.js";
import { createServer } from "http";

const SERVER_NAME = "lt-leads-mcp-server";
const SERVER_VERSION = "1.0.0";

async function runStdio(): Promise<void> {
  const server = new McpServer({
    name: SERVER_NAME,
    version: SERVER_VERSION,
  });

  registerTools(server);

  process.on("SIGINT", async () => {
    console.error("[MCP Server] Received SIGINT, shutting down...");
    await server.close();
    process.exit(0);
  });

  process.on("SIGTERM", async () => {
    console.error("[MCP Server] Received SIGTERM, shutting down...");
    await server.close();
    process.exit(0);
  });

  const transport = new StdioServerTransport();
  await server.connect(transport);

  console.error(`[${SERVER_NAME}] Started (stdio)`);
  console.error(`[${SERVER_NAME}] API: ${config.apiBaseUrl}`);
  console.error(`[${SERVER_NAME}] Tools: 8 registered`);
}

async function runHttp(): Promise<void> {
  const port = parseInt(process.env.MCP_PORT || "3001", 10);

  const httpServer = createServer(async (req, res) => {
    // Health check endpoint
    if (req.method === "GET" && req.url === "/health") {
      res.writeHead(200, { "Content-Type": "application/json" });
      res.end(JSON.stringify({ status: "ok", server: SERVER_NAME, version: SERVER_VERSION }));
      return;
    }

    // MCP endpoint
    if (req.method === "POST" && req.url === "/mcp") {
      const server = new McpServer({
        name: SERVER_NAME,
        version: SERVER_VERSION,
      });

      registerTools(server);

      const transport = new StreamableHTTPServerTransport({
        sessionIdGenerator: undefined,
        enableJsonResponse: true,
      });

      res.on("close", () => transport.close());

      await server.connect(transport);

      // Read request body
      const chunks: Buffer[] = [];
      for await (const chunk of req) {
        chunks.push(chunk);
      }
      const body = JSON.parse(Buffer.concat(chunks).toString());

      await transport.handleRequest(req, res, body);
      return;
    }

    // 404 for other routes
    res.writeHead(404, { "Content-Type": "application/json" });
    res.end(JSON.stringify({ error: "Not found" }));
  });

  httpServer.listen(port, "0.0.0.0", () => {
    console.log(`[${SERVER_NAME}] Started (http)`);
    console.log(`[${SERVER_NAME}] Listening on http://0.0.0.0:${port}/mcp`);
    console.log(`[${SERVER_NAME}] Health check: http://0.0.0.0:${port}/health`);
    console.log(`[${SERVER_NAME}] API: ${config.apiBaseUrl}`);
    console.log(`[${SERVER_NAME}] Tools: 8 registered`);
  });

  process.on("SIGINT", () => {
    console.log("[MCP Server] Received SIGINT, shutting down...");
    httpServer.close();
    process.exit(0);
  });

  process.on("SIGTERM", () => {
    console.log("[MCP Server] Received SIGTERM, shutting down...");
    httpServer.close();
    process.exit(0);
  });
}

// Choose transport based on environment
const transport = process.env.MCP_TRANSPORT || "stdio";

if (transport === "http") {
  runHttp().catch((error) => {
    console.error("Fatal error:", error);
    process.exit(1);
  });
} else {
  runStdio().catch((error) => {
    console.error("Fatal error:", error);
    process.exit(1);
  });
}
