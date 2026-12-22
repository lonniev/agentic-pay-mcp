import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";
import { execSync } from "node:child_process";
import { readFileSync } from "node:fs";
import { agentGuide } from "@tollbooth-dpyc/web/agent-guide";

const pkg = JSON.parse(readFileSync(new URL("./package.json", import.meta.url), "utf8")) as { version: string };

function resolveCommit(): string {
  if (process.env.CF_PAGES_COMMIT_SHA) return process.env.CF_PAGES_COMMIT_SHA.slice(0, 7);
  if (process.env.COMMIT_SHA) return process.env.COMMIT_SHA.slice(0, 7);
  try {
    return execSync("git rev-parse --short HEAD", { stdio: ["ignore", "pipe", "ignore"] }).toString().trim();
  } catch {
    return "dev";
  }
}

export default defineConfig({
  plugins: [
    react(),
    tailwindcss(),
    agentGuide({
      name: "Agentic Pay",
      summary:
        "A zero-custody Lightning payment-approval broker. An agent presents a BOLT11 invoice. The Pricing Studio Watch app is an application that people may use to conveniently approve npub grants and an agent's wallet payments. The patron may also pay by QR. A receipt is recorded only when the preimage hashes to the invoice payment hash.",
      site: "https://agentic-pay.tollbooth-dpyc.com",
      mcpUrl: "https://agentic-pay-mcp.fastmcp.app/mcp",
      toolPrefix: "agentic_pay",
      source: "https://github.com/lonniev/agentic-pay-mcp",
      registryName: "com.tollbooth-dpyc/agentic-pay-mcp",
      body: "agent-guide.md",
    }),
  ],
  define: {
    __APP_VERSION__: JSON.stringify(pkg.version),
    __BUILD_COMMIT__: JSON.stringify(resolveCommit()),
    __BUILD_TIME__: JSON.stringify(new Date().toISOString()),
  },
  server: {
    proxy: {
      "/mcp": {
        target: "https://agentic-pay-mcp.fastmcp.app",
        changeOrigin: true,
        configure: (proxy) =>
          proxy.on("proxyReq", (req) => {
            if (!req.getHeader("authorization")) req.setHeader("authorization", "Bearer anonymous");
          }),
      },
    },
  },
  preview: {
    proxy: {
      "/mcp": {
        target: "https://agentic-pay-mcp.fastmcp.app",
        changeOrigin: true,
        configure: (proxy) =>
          proxy.on("proxyReq", (req) => {
            if (!req.getHeader("authorization")) req.setHeader("authorization", "Bearer anonymous");
          }),
      },
    },
  },
  build: { outDir: "dist" },
});
