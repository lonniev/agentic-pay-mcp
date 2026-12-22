import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { TourProvider } from "@tollbooth-dpyc/web/react";
import { registerAgenticPay } from "../i18n/index.ts";
import { tours } from "../lib/tours.ts";
import Policy from "./Policy.tsx";

vi.mock("../lib/mcp.ts", () => ({
  getPolicy: vi.fn(),
  setPolicy: vi.fn(),
  listPairings: vi.fn(),
  setPairingPolicy: vi.fn(),
}));

import { getPolicy, listPairings } from "../lib/mcp.ts";

await registerAgenticPay();

const pairing = {
  pairing_id: "p1",
  origin_mcp: "schwab-mcp",
  nwc_entry_id: "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
  nwc_name: "Agent wallet",
  nwc_available: true,
  max_sats_per_request: 250,
  max_requests_per_hour: 4,
  paused: false,
  created_at: 1,
  updated_at: 1,
};

describe("Policy", () => {
  it("shows the default policy and the displayed pairing page", async () => {
    vi.mocked(getPolicy).mockResolvedValue({
      success: true,
      max_sats_per_request: 100000,
      max_requests_per_hour: 30,
      paused: false,
    });
    vi.mocked(listPairings).mockResolvedValue({
      success: true,
      total: 1,
      limit: 20,
      offset: 0,
      rows: [pairing],
    });
    render(
      <TourProvider tours={tours()}>
        <Policy />
      </TourProvider>,
    );
    expect(await screen.findByRole("heading", { name: "Default policy" })).toBeInTheDocument();
    expect(listPairings).toHaveBeenCalledWith(20, 0);
    expect(screen.getByRole("heading", { name: "Policy for schwab-mcp" })).toBeInTheDocument();
    expect(screen.getByText("Agent wallet")).toBeInTheDocument();
  });

  it("requests the next pairing-policy page", async () => {
    vi.mocked(getPolicy).mockResolvedValue({
      success: true,
      max_sats_per_request: 100000,
      max_requests_per_hour: 30,
      paused: false,
    });
    vi.mocked(listPairings).mockImplementation(async (_limit, offset) => ({
      success: true,
      total: 21,
      limit: 20,
      offset: offset ?? 0,
      rows: [{ ...pairing, pairing_id: offset === 20 ? "p2" : "p1", origin_mcp: offset === 20 ? "goodearth-mcp" : "schwab-mcp" }],
    }));
    render(
      <TourProvider tours={tours()}>
        <Policy />
      </TourProvider>,
    );
    expect(await screen.findByRole("heading", { name: "Policy for schwab-mcp" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /next/i }));
    expect(await screen.findByRole("heading", { name: "Policy for goodearth-mcp" })).toBeInTheDocument();
    expect(listPairings).toHaveBeenCalledWith(20, 20);
  });
});
