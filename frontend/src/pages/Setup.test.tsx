import { fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { TourProvider } from "@tollbooth-dpyc/web/react";
import { registerAgenticPay } from "../i18n/index.ts";
import Setup from "./Setup.tsx";
import { tours } from "../lib/tours.ts";

vi.mock("../lib/mcp.ts", () => ({
  testWatchPing: vi.fn(),
  listAllNwcEntries: vi.fn(),
  savePairing: vi.fn(),
}));

import { listAllNwcEntries } from "../lib/mcp.ts";

await registerAgenticPay();

describe("Setup", () => {
  it("walks a signed-in patron through the wizard and ends on pairings", async () => {
    vi.mocked(listAllNwcEntries).mockResolvedValue({
      success: true,
      total: 1,
      limit: 100,
      offset: 0,
      rows: [{ id: "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa", name: "Agent wallet", updated_at: 1 }],
      removed_ids: [],
    });
    render(
      <MemoryRouter>
        <TourProvider tours={tours()}>
          <Setup />
        </TourProvider>
      </MemoryRouter>,
    );
    expect(screen.getByRole("heading", { name: "Setup" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Fund Tollbooth credits" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Next" }));
    expect(screen.getByRole("heading", { name: "Pricing Studio Watch app" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Test the Pricing Studio Watch app ping" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Next" }));
    expect(screen.getByRole("heading", { name: "NWC Connections" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Next" }));
    expect(screen.getByRole("heading", { name: "Pair an MCP with an NWC entry" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Save pairing" })).toBeInTheDocument();
  });
});
