import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { TourProvider } from "@tollbooth-dpyc/web/react";
import { registerAgenticPay } from "../i18n/index.ts";
import { tours } from "../lib/tours.ts";
import Receipts from "./Receipts.tsx";

vi.mock("../lib/mcp.ts", () => ({
  listReceipts: vi.fn(),
}));

import { listReceipts } from "../lib/mcp.ts";

await registerAgenticPay();

const paid = {
  request_id: "r1",
  payment_hash: "11",
  bolt11: "lnbc1",
  amount_sats: 50,
  description: "coffee",
  payee_pubkey: "02",
  expires_at: 1,
  origin_mcp: "schwab-mcp",
  agent_note: "",
  status: "paid",
  created_at: 1_700_000_100,
  paid_at: 1_700_000_200,
};

function show(path = "/receipts") {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <TourProvider tours={tours()}>
        <Receipts />
      </TourProvider>
    </MemoryRouter>,
  );
}

describe("Receipts", () => {
  it("asks the server for one page and filters by outcome", async () => {
    vi.mocked(listReceipts).mockResolvedValue({
      success: true,
      total: 1,
      limit: 20,
      offset: 0,
      rows: [paid],
    });
    show();
    expect(await screen.findByText("coffee")).toBeInTheDocument();
    expect(listReceipts).toHaveBeenCalledWith(
      expect.objectContaining({ limit: 20, offset: 0, sort: "when", direction: "desc" }),
    );
    expect(screen.getAllByText("Paid").length).toBeGreaterThan(0);
    fireEvent.click(screen.getByRole("button", { name: "Denied" }));
    await waitFor(() =>
      expect(listReceipts).toHaveBeenCalledWith(expect.objectContaining({ status: "denied", offset: 0 })),
    );
  });

  it("reads the MCP filter from the query string and pages on the server", async () => {
    vi.mocked(listReceipts).mockImplementation(async (args) => {
      const offset = typeof args === "object" ? (args.offset ?? 0) : 0;
      return {
        success: true,
        total: 21,
        limit: 20,
        offset,
        rows: offset === 20 ? [{ ...paid, request_id: "r2", description: "tea" }] : [paid],
      };
    });
    show("/receipts?mcp=schwab-mcp");
    expect(await screen.findByText("Receipts for schwab-mcp.")).toBeInTheDocument();
    expect(listReceipts).toHaveBeenCalledWith(expect.objectContaining({ origin_mcp: "schwab-mcp", offset: 0 }));
    fireEvent.click(screen.getByRole("button", { name: /next/i }));
    expect(await screen.findByText("tea")).toBeInTheDocument();
    expect(listReceipts).toHaveBeenCalledWith(expect.objectContaining({ origin_mcp: "schwab-mcp", offset: 20 }));
  });
});
