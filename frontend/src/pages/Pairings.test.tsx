import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { TourProvider } from "@tollbooth-dpyc/web/react";
import { registerAgenticPay } from "../i18n/index.ts";
import { tours } from "../lib/tours.ts";
import Pairings from "./Pairings.tsx";

vi.mock("../lib/mcp.ts", () => ({
  listAllPairings: vi.fn(),
  listAllNwcEntries: vi.fn(),
  savePairing: vi.fn(),
  removePairing: vi.fn(),
}));

import { listAllNwcEntries, listAllPairings } from "../lib/mcp.ts";

await registerAgenticPay();

describe("Pairings", () => {
  it("lists the MCP, the NWC name, and an unavailable entry", async () => {
    vi.mocked(listAllNwcEntries).mockResolvedValue({
      success: true,
      total: 1,
      limit: 100,
      offset: 0,
      rows: [{ id: "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa", name: "Agent wallet", updated_at: 1 }],
      removed_ids: [],
    });
    vi.mocked(listAllPairings).mockResolvedValue([
      {
        pairing_id: "p1",
        origin_mcp: "schwab-mcp",
        nwc_entry_id: "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
        nwc_name: "Agent wallet",
        nwc_available: true,
        max_sats_per_request: 100,
        max_requests_per_hour: 5,
        paused: false,
        created_at: 1,
        updated_at: 1,
      },
      {
        pairing_id: "p2",
        origin_mcp: "goodearth-mcp",
        nwc_entry_id: "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb",
        nwc_name: "",
        nwc_available: false,
        max_sats_per_request: 50,
        max_requests_per_hour: 2,
        paused: true,
        created_at: 1,
        updated_at: 1,
      },
    ]);
    render(
      <MemoryRouter>
        <TourProvider tours={tours()}>
          <Pairings />
        </TourProvider>
      </MemoryRouter>,
    );
    expect(await screen.findByRole("heading", { name: "Pairings" })).toBeInTheDocument();
    expect(screen.getByText("schwab-mcp")).toBeInTheDocument();
    expect(screen.getAllByText("Agent wallet").length).toBeGreaterThan(0);
    expect(screen.getByText("NWC entry unavailable")).toBeInTheDocument();
  });
});
