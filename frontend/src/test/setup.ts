import "@testing-library/jest-dom/vitest";
import { configureTollbooth } from "@tollbooth-dpyc/web";

configureTollbooth({
  slug: "agentic_pay",
  appName: "Agentic Pay",
  mcpUrl: "/mcp",
  operatorUrl: "https://agentic-pay-mcp.fastmcp.app",
});
