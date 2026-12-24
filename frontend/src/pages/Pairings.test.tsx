import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { TourProvider } from "@tollbooth-dpyc/web/react";
import { registerAgenticPay } from "../i18n/index.ts";
import { pairingQuotes } from "../lib/quotes.ts";
import { tours } from "../lib/tours.ts";
import Pairings from "./Pairings.tsx";

vi.mock("../lib/mcp.ts", () => ({
  listPairings: vi.fn(),
  readNwcEntryChoices: vi.fn(),
  savePairing: vi.fn(),
  removePairing: vi.fn(),
  getPolicy: vi.fn(),
  setPolicy: vi.fn(),
  setPairingPolicy: vi.fn(),
}));

import { getPolicy, listPairings, readNwcEntryChoices, removePairing, savePairing, setPairingPolicy, setPolicy } from "../lib/mcp.ts";

await registerAgenticPay();

const first = {
  pairing_id: "p1",
  origin_mcp: "schwab-mcp",
  nwc_entry_id: "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
  nwc_name: "Agent wallet",
  nwc_available: true,
  max_sats_per_request: 100,
  max_requests_per_hour: 5,
  paused: false,
  approval_wait_seconds: 120,
  created_at: 1,
  updated_at: 1,
  last_used: 1_700_000_100,
};

const second = {
  ...first,
  pairing_id: "p2",
  origin_mcp: "goodearth-mcp",
  nwc_entry_id: "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb",
  nwc_name: "",
  nwc_available: false,
  max_sats_per_request: 50,
  max_requests_per_hour: 2,
  paused: true,
  approval_wait_seconds: 45,
  last_used: null,
};

function policy() {
  return {
    success: true,
    max_sats_per_request: 100000,
    max_requests_per_hour: 30,
    paused: false,
  };
}

function show() {
  return render(
    <MemoryRouter>
      <TourProvider tours={tours()}>
        <Pairings />
      </TourProvider>
    </MemoryRouter>,
  );
}

async function openMenu() {
  fireEvent.click(screen.getAllByRole("button", { name: "Pairing actions" })[0]);
}

describe("Pairings", () => {
  it("lists the MCP, the NWC connection, an unavailable connection, and the default policy below the list", async () => {
    vi.mocked(readNwcEntryChoices).mockResolvedValue([
      { id: "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa", name: "Agent wallet", updated_at: 1 },
    ]);
    vi.mocked(getPolicy).mockResolvedValue(policy());
    vi.mocked(listPairings).mockResolvedValue({
      success: true,
      total: 2,
      limit: 20,
      offset: 0,
      rows: [first, second],
    });
    show();
    expect(await screen.findByRole("heading", { name: "Pairings" })).toBeInTheDocument();
    expect(
      screen.getByText(
        "Pairings couple your Patron's NWC configurations in PricingStudio with your Patron's tranches at specific MCPs.",
      ),
    ).toBeInTheDocument();
    expect(
      screen.getByText(
        "Adding a Pairing lets an agent that is your proxy with an MCP use the wallet your Patron allocated for agent purchases in PricingStudio.",
      ),
    ).toBeInTheDocument();
    expect(
      screen.getByText(
        "You can pair any Tollbooth MCP with any NWC and NWCs can be shared by different agents with different MCPs.",
      ),
    ).toBeInTheDocument();
    expect(listPairings).toHaveBeenCalledWith(20, 0);
    expect(screen.getAllByText("schwab-mcp").length).toBeGreaterThan(0);
    expect(screen.getAllByText("Agent wallet").length).toBeGreaterThan(0);
    expect(screen.getAllByText("NWC connection unavailable").length).toBeGreaterThan(0);
    expect(screen.getAllByText("≤ 100 sats/req · 5/hr · 120s").length).toBeGreaterThan(0);
    expect(screen.getAllByText("≤ 50 sats/req · 2/hr · 45s").length).toBeGreaterThan(0);
    expect(screen.getAllByText("Paused").length).toBeGreaterThan(0);
    expect(screen.getByLabelText("Wait (s)")).toHaveValue(120);
    expect(screen.getByLabelText("Tollbooth DPYC MCP")).toBeInTheDocument();
    expect(screen.getByLabelText("NWC connection")).toBeInTheDocument();
    expect(
      screen.queryByText("Time in seconds to allow you to notice and respond. This is not the invoice expiration duration."),
    ).not.toBeInTheDocument();
    expect(screen.queryByText("An npub, a NIP-05 address, a frontend URL, or an MCP URL.")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "More info about Wait (s)" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "More info about Tollbooth DPYC MCP" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Default policy" })).toBeInTheDocument();
    expect(screen.getByText("≤ 100,000 sats/req · 30/hr · 120s")).toBeInTheDocument();
    expect(screen.getAllByRole("link", { name: "Receipts" })[0]).toHaveAttribute(
      "href",
      "/receipts?mcp=schwab-mcp",
    );
    expect(screen.queryByRole("button", { name: "Save default policy" })).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /Default policy/ }));
    expect(screen.getByRole("button", { name: "Save default policy" })).toBeInTheDocument();
    expect(screen.getByRole("switch", { name: "Pause" })).toBeInTheDocument();
    const pair = screen.getByRole("button", { name: "Pair" });
    expect(pair.querySelector("svg")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Save pairing" })).not.toBeInTheDocument();
    expect(screen.getByPlaceholderText("npub, NIP-05, site URL, or MCP URL")).toBeInTheDocument();
  });

  it("keeps default policy collapsed until the summary row is opened", async () => {
    vi.mocked(readNwcEntryChoices).mockResolvedValue([]);
    vi.mocked(getPolicy).mockResolvedValue(policy());
    vi.mocked(listPairings).mockResolvedValue({
      success: true,
      total: 0,
      limit: 20,
      offset: 0,
      rows: [],
    });
    show();
    expect(await screen.findByRole("heading", { name: "No pairings yet" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Pair an MCP" })).toBeInTheDocument();
    const toggle = screen.getByRole("button", { name: /Default policy/ });
    expect(toggle).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByLabelText("Max per request")).not.toBeInTheDocument();
    fireEvent.click(toggle);
    expect(toggle).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByLabelText("Max per request")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "10k" }));
    expect(screen.getByLabelText("Max per request")).toHaveValue(10000);
    fireEvent.click(toggle);
    expect(toggle).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByRole("button", { name: "Save default policy" })).not.toBeInTheDocument();
  });

  it("shows a quote scroller while pairings load", async () => {
    let release: (value: {
      success: boolean;
      total: number;
      limit: number;
      offset: number;
      rows: typeof first[];
    }) => void = () => undefined;
    vi.mocked(readNwcEntryChoices).mockResolvedValue([]);
    vi.mocked(getPolicy).mockResolvedValue(policy());
    vi.mocked(listPairings).mockImplementation(
      () =>
        new Promise((resolve) => {
          release = resolve;
        }),
    );
    show();
    expect(await screen.findByText("Reading pairings")).toBeInTheDocument();
    const quotes = pairingQuotes();
    const live = document.querySelector('[aria-live="polite"]');
    expect(live).toBeTruthy();
    expect(
      quotes.some(
        (quote) =>
          Boolean(live?.textContent?.includes(quote.text)) &&
          screen.queryAllByText(quote.text).length > 0,
      ),
    ).toBe(true);
    expect(screen.queryAllByText("Austrian proverb").length).toBeGreaterThan(0);
    expect(screen.queryByText("Satoshi Nakamoto")).not.toBeInTheDocument();
    release({ success: true, total: 0, limit: 20, offset: 0, rows: [] });
    expect(await screen.findByRole("heading", { name: "No pairings yet" })).toBeInTheDocument();
  });

  it("requests the next pairings page from the service", async () => {
    vi.mocked(readNwcEntryChoices).mockResolvedValue([]);
    vi.mocked(getPolicy).mockResolvedValue(policy());
    vi.mocked(listPairings).mockImplementation(async (_limit, offset) => ({
      success: true,
      total: 21,
      limit: 20,
      offset: offset ?? 0,
      rows: offset === 20 ? [second] : [first],
    }));
    show();
    expect(await screen.findAllByText("schwab-mcp")).not.toHaveLength(0);
    fireEvent.click(screen.getByRole("button", { name: /next/i }));
    expect(await screen.findAllByText("goodearth-mcp")).not.toHaveLength(0);
    expect(listPairings).toHaveBeenCalledWith(20, 20);
  });

  it("saves a pairing from the typed MCP identifier and saves the default policy", async () => {
    vi.mocked(readNwcEntryChoices).mockResolvedValue([
      { id: "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa", name: "Agent wallet", updated_at: 1 },
    ]);
    vi.mocked(getPolicy).mockResolvedValue(policy());
    vi.mocked(listPairings).mockResolvedValue({
      success: true,
      total: 0,
      limit: 20,
      offset: 0,
      rows: [],
    });
    vi.mocked(savePairing).mockResolvedValue({ success: true, ...first });
    vi.mocked(setPolicy).mockResolvedValue(policy());
    show();
    expect(await screen.findByRole("heading", { name: "No pairings yet" })).toBeInTheDocument();
    fireEvent.change(screen.getByPlaceholderText("npub, NIP-05, site URL, or MCP URL"), {
      target: { value: "https://goodearth.tollbooth-dpyc.com" },
    });
    fireEvent.click(screen.getByRole("button", { name: "60" }));
    fireEvent.click(screen.getByRole("button", { name: "Pair" }));
    await waitFor(() =>
      expect(savePairing).toHaveBeenCalledWith({
        origin_mcp: "https://goodearth.tollbooth-dpyc.com",
        nwc_entry_id: "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
        approval_wait_seconds: 60,
      }),
    );
    fireEvent.click(screen.getByRole("button", { name: /Default policy/ }));
    fireEvent.click(screen.getByRole("switch", { name: "Pause" }));
    fireEvent.click(screen.getByRole("button", { name: "Save default policy" }));
    await waitFor(() => expect(setPolicy).toHaveBeenCalledWith(100000, 30, true));
  });

  it("saves a custom wait when pairing and edits wait on an existing pairing", async () => {
    vi.mocked(readNwcEntryChoices).mockResolvedValue([
      { id: "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa", name: "Agent wallet", updated_at: 1 },
    ]);
    vi.mocked(getPolicy).mockResolvedValue(policy());
    vi.mocked(listPairings).mockResolvedValue({
      success: true,
      total: 1,
      limit: 20,
      offset: 0,
      rows: [first],
    });
    vi.mocked(savePairing).mockResolvedValue({ success: true, ...first, approval_wait_seconds: 180 });
    vi.mocked(setPairingPolicy).mockResolvedValue({ success: true, ...first, approval_wait_seconds: 90 });
    show();
    expect(await screen.findAllByText("schwab-mcp")).not.toHaveLength(0);
    fireEvent.change(screen.getByPlaceholderText("npub, NIP-05, site URL, or MCP URL"), {
      target: { value: "goodearth-mcp" },
    });
    fireEvent.change(screen.getByLabelText("Wait (s)"), { target: { value: "180" } });
    fireEvent.click(screen.getByRole("button", { name: "Pair" }));
    await waitFor(() =>
      expect(savePairing).toHaveBeenCalledWith({
        origin_mcp: "goodearth-mcp",
        nwc_entry_id: "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
        approval_wait_seconds: 180,
      }),
    );
    await openMenu();
    fireEvent.click(screen.getByRole("menuitem", { name: "Edit" }));
    const waitFields = screen.getAllByLabelText("Wait (s)");
    fireEvent.change(waitFields[waitFields.length - 1], { target: { value: "90" } });
    fireEvent.click(screen.getByRole("button", { name: "Save pairing policy" }));
    await waitFor(() => expect(setPairingPolicy).toHaveBeenCalledWith("p1", 100, 5, false, 90));
  });

  it("opens field InfoTips beside the Pairings labels and keeps the helper copy off the form footer", async () => {
    vi.mocked(readNwcEntryChoices).mockResolvedValue([
      { id: "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa", name: "Agent wallet", updated_at: 1 },
    ]);
    vi.mocked(getPolicy).mockResolvedValue(policy());
    vi.mocked(listPairings).mockResolvedValue({
      success: true,
      total: 1,
      limit: 20,
      offset: 0,
      rows: [first],
    });
    show();
    expect(await screen.findByRole("heading", { name: "Pairings" })).toBeInTheDocument();
    const form = document.getElementById("pair-form");
    expect(form).toBeTruthy();
    expect(form?.querySelectorAll("p.text-xs")).toHaveLength(0);
    const waitTip = screen.getByRole("button", { name: "More info about Wait (s)" });
    const originTip = screen.getByRole("button", { name: "More info about Tollbooth DPYC MCP" });
    expect(waitTip).toHaveAttribute("type", "button");
    expect(originTip).toHaveAttribute("type", "button");
    expect(waitTip.closest(".field-label")).toBeTruthy();
    expect(originTip.closest(".field-label")).toBeTruthy();
    fireEvent.click(waitTip);
    expect(
      await screen.findByRole("tooltip", {
        name: "Time in seconds to allow you to notice and respond. This is not the invoice expiration duration.",
      }),
    ).toBeInTheDocument();
    fireEvent.click(waitTip);
    fireEvent.click(originTip);
    expect(
      await screen.findByRole("tooltip", { name: "An npub, a NIP-05 address, a frontend URL, or an MCP URL." }),
    ).toBeInTheDocument();
    fireEvent.click(originTip);
    await openMenu();
    fireEvent.click(screen.getByRole("menuitem", { name: "Edit" }));
    const editWaitTips = screen.getAllByRole("button", { name: "More info about Wait (s)" });
    expect(editWaitTips.length).toBeGreaterThan(1);
    fireEvent.click(editWaitTips[editWaitTips.length - 1]);
    expect(
      await screen.findByRole("tooltip", {
        name: "Time in seconds to allow you to notice and respond. This is not the invoice expiration duration.",
      }),
    ).toBeInTheDocument();
  });

  it("asks before removing a pairing", async () => {
    vi.mocked(readNwcEntryChoices).mockResolvedValue([
      { id: "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa", name: "Agent wallet", updated_at: 1 },
    ]);
    vi.mocked(getPolicy).mockResolvedValue(policy());
    vi.mocked(listPairings).mockResolvedValue({
      success: true,
      total: 1,
      limit: 20,
      offset: 0,
      rows: [first],
    });
    vi.mocked(removePairing).mockResolvedValue({ success: true, pairing_id: "p1" });
    show();
    expect(await screen.findAllByText("schwab-mcp")).not.toHaveLength(0);
    await openMenu();
    fireEvent.click(screen.getByRole("menuitem", { name: "Remove" }));
    expect(screen.getByRole("heading", { name: "Remove this pairing?" })).toBeInTheDocument();
    expect(removePairing).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "Remove pairing" }));
    await waitFor(() => expect(removePairing).toHaveBeenCalledWith("p1"));
  });
});
