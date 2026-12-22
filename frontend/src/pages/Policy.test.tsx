import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { TourProvider } from "@tollbooth-dpyc/web/react";
import { registerAgenticPay } from "../i18n/index.ts";
import { tours } from "../lib/tours.ts";
import Policy from "./Policy.tsx";

vi.mock("../lib/mcp.ts", () => ({
  getPolicy: vi.fn(),
  setPolicy: vi.fn(),
  listAllPairings: vi.fn(),
  setPairingPolicy: vi.fn(),
}));

import { getPolicy, listAllPairings } from "../lib/mcp.ts";

await registerAgenticPay();

describe("Policy", () => {
  it("shows the default policy and each pairing policy", async () => {
    vi.mocked(getPolicy).mockResolvedValue({
      success: true,
      max_sats_per_request: 100000,
      max_requests_per_hour: 30,
      paused: false,
    });
    vi.mocked(listAllPairings).mockResolvedValue([
      {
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
      },
    ]);
    render(
      <TourProvider tours={tours()}>
        <Policy />
      </TourProvider>,
    );
    expect(await screen.findByRole("heading", { name: "Default policy" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Policy for schwab-mcp" })).toBeInTheDocument();
    expect(screen.getByText("Agent wallet")).toBeInTheDocument();
  });
});
