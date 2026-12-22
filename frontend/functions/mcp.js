// Cloudflare Pages Function: /mcp → the Agentic Pay operator on Horizon.
import { makeMcpProxy } from "@tollbooth-dpyc/web/pages-proxy";

export const onRequest = makeMcpProxy("https://agentic-pay-mcp.fastmcp.app/mcp");
