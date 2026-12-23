import { fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { TourProvider } from "@tollbooth-dpyc/web/react";
import { registerAgenticPay } from "../i18n/index.ts";
import Setup from "./Setup.tsx";
import { tours } from "../lib/tours.ts";

vi.mock("../lib/mcp.ts", () => ({
  testWatchPing: vi.fn(),
  readNwcEntryChoices: vi.fn(),
  savePairing: vi.fn(),
}));

import { readNwcEntryChoices } from "../lib/mcp.ts";

await registerAgenticPay();

describe("Setup", () => {
  it("walks a signed-in patron through the wizard and ends on pairings", async () => {
    vi.mocked(readNwcEntryChoices).mockResolvedValue([
      { id: "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa", name: "Agent wallet", updated_at: 1 },
    ]);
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
    expect(screen.getByRole("heading", { name: "Pair an MCP with an NWC connection" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Pair" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "120" })).toBeInTheDocument();
    expect(screen.getByLabelText("Wait (s)")).toHaveValue(120);
  });
});
