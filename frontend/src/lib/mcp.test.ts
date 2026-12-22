import { beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("@tollbooth-dpyc/web", async () => {
  const actual = await vi.importActual<typeof import("@tollbooth-dpyc/web")>("@tollbooth-dpyc/web");
  return { ...actual, callTool: vi.fn() };
});

import { callTool } from "@tollbooth-dpyc/web";
import { listPendingRequests, listReceipts, setPolicy } from "./mcp.ts";

const mocked = vi.mocked(callTool);

describe("mcp client", () => {
  beforeEach(() => {
    mocked.mockReset();
  });

  it("lists pending requests", async () => {
    mocked.mockResolvedValue({ success: true, rows: [], total: 0 });
    await expect(listPendingRequests()).resolves.toEqual({ success: true, rows: [], total: 0 });
    expect(mocked).toHaveBeenCalledWith("list_pending_requests");
  });

  it("pages receipts with limit and offset", async () => {
    mocked.mockResolvedValue({ success: true, total: 0, limit: 20, offset: 0, rows: [] });
    await listReceipts(20, 40, "paid");
    expect(mocked).toHaveBeenCalledWith("list_receipts", { limit: 20, offset: 40, status: "paid" });
  });

  it("writes policy caps and pause", async () => {
    mocked.mockResolvedValue({
      success: true,
      max_sats_per_request: 1000,
      max_requests_per_hour: 5,
      paused: true,
    });
    await setPolicy(1000, 5, true);
    expect(mocked).toHaveBeenCalledWith("set_policy", {
      max_sats_per_request: 1000,
      max_requests_per_hour: 5,
      paused: true,
    });
  });

  it("throws when the operator refuses", async () => {
    mocked.mockResolvedValue({ success: false, error: "paused", rows: [], total: 0 });
    await expect(listPendingRequests()).rejects.toThrow("paused");
  });
});
