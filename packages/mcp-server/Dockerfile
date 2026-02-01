FROM node:20-alpine AS builder

WORKDIR /app

# Copy workspace root package.json
COPY package.json package-lock.json* ./

# Copy mcp-server package files
COPY packages/mcp-server/package*.json ./packages/mcp-server/

# Install dependencies
WORKDIR /app/packages/mcp-server
RUN npm ci

# Copy source code
COPY packages/mcp-server ./

# Build TypeScript
RUN npm run build

# Production image
FROM node:20-alpine

WORKDIR /app

# Copy package files
COPY packages/mcp-server/package*.json ./

# Install production dependencies only
RUN npm ci --only=production

# Copy built files from builder
COPY --from=builder /app/packages/mcp-server/dist ./dist

# Environment variables
ENV MCP_TRANSPORT=http
ENV MCP_PORT=3001
ENV NODE_ENV=production

# Expose port
EXPOSE 3001

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
  CMD wget --no-verbose --tries=1 --spider http://localhost:3001/health || exit 1

# Run the server
CMD ["node", "dist/index.js"]
