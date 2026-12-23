import { beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("@tollbooth-dpyc/web", async () => {
  const actual = await vi.importActual<typeof import("@tollbooth-dpyc/web")>("@tollbooth-dpyc/web");
  return { ...actual, callTool: vi.fn() };
});

import { callTool } from "@tollbooth-dpyc/web";
import { listNwcEntries, listPairings, listPendingRequests, listReceipts, setPairingPolicy, setPolicy } from "./mcp.ts";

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

  it("pages NWC entries and pairings with limit and offset", async () => {
    mocked.mockResolvedValue({
      success: true,
      total: 0,
      limit: 20,
      offset: 20,
      rows: [],
      removed_ids: [],
      removed_total: 0,
      removed_limit: 20,
      removed_offset: 0,
    });
    await listNwcEntries(20, 20);
    expect(mocked).toHaveBeenCalledWith("list_nwc_entries", { limit: 20, offset: 20 });
    mocked.mockResolvedValue({ success: true, total: 0, limit: 20, offset: 40, rows: [] });
    await listPairings(20, 40);
    expect(mocked).toHaveBeenCalledWith("list_pairings", { limit: 20, offset: 40 });
  });

  it("pages receipts with limit and offset", async () => {
    mocked.mockResolvedValue({ success: true, total: 0, limit: 20, offset: 0, rows: [] });
    await listReceipts(20, 40, "paid");
    expect(mocked).toHaveBeenCalledWith("list_receipts", { limit: 20, offset: 40, status: "paid" });
    mocked.mockResolvedValue({ success: true, total: 0, limit: 20, offset: 20, rows: [] });
    await listReceipts({
      limit: 20,
      offset: 20,
      status: "denied",
      origin_mcp: "schwab-mcp",
      search: "coffee",
      sort: "amount",
      direction: "asc",
    });
    expect(mocked).toHaveBeenCalledWith("list_receipts", {
      limit: 20,
      offset: 20,
      status: "denied",
      origin_mcp: "schwab-mcp",
      search: "coffee",
      sort: "amount",
      direction: "asc",
    });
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

  it("writes pairing policy with the approval wait", async () => {
    mocked.mockResolvedValue({
      success: true,
      pairing_id: "p1",
      origin_mcp: "schwab-mcp",
      nwc_entry_id: "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
      nwc_name: "Agent wallet",
      nwc_available: true,
      max_sats_per_request: 100,
      max_requests_per_hour: 5,
      paused: false,
      approval_wait_seconds: 90,
      created_at: 1,
      updated_at: 1,
    });
    await setPairingPolicy("p1", 100, 5, false, 90);
    expect(mocked).toHaveBeenCalledWith("set_pairing_policy", {
      pairing_id: "p1",
      max_sats_per_request: 100,
      max_requests_per_hour: 5,
      paused: false,
      approval_wait_seconds: 90,
    });
  });

  it("throws when the operator refuses", async () => {
    mocked.mockResolvedValue({ success: false, error: "paused", rows: [], total: 0 });
    await expect(listPendingRequests()).rejects.toThrow("paused");
  });
});
