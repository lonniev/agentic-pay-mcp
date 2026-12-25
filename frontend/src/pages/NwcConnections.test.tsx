import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { TourProvider } from "@tollbooth-dpyc/web/react";
import { registerAgenticPay } from "../i18n/index.ts";
import { tours } from "../lib/tours.ts";
import NwcConnections from "./NwcConnections.tsx";

vi.mock("../lib/mcp.ts", () => ({
  listNwcEntries: vi.fn(),
  renameNwcEntry: vi.fn(),
  removeNwcEntry: vi.fn(),
  setNwcLud16: vi.fn(),
}));

import { listNwcEntries, removeNwcEntry, renameNwcEntry, setNwcLud16 } from "../lib/mcp.ts";

const listed = vi.mocked(listNwcEntries);
const renamed = vi.mocked(renameNwcEntry);
const removed = vi.mocked(removeNwcEntry);
const lud16Set = vi.mocked(setNwcLud16);

await registerAgenticPay();

const row = { id: "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa", name: "Agent wallet", updated_at: 1, last_used: 1_700_000_100 };
const later = { id: "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb", name: "Spare wallet", updated_at: 1, last_used: null };

function page(rows: typeof row[], total: number, offset: number) {
  return {
    success: true,
    total,
    limit: 20,
    offset,
    rows,
    removed_ids: [],
    removed_total: 0,
    removed_limit: 20,
    removed_offset: 0,
  };
}

function show() {
  return render(
    <TourProvider tours={tours()}>
      <NwcConnections />
    </TourProvider>,
  );
}

describe("NWC Connections", () => {
  it("shows names and IDs with a row menu, last used, and no add button", async () => {
    listed.mockResolvedValue(page([row], 1, 0));
    renamed.mockResolvedValue({ success: true, ...row, name: "Renamed wallet" });
    removed.mockResolvedValue({ success: true, id: row.id, removed: true });
    show();
    expect(await screen.findByRole("heading", { name: "NWC Connections" })).toBeInTheDocument();
    expect(listed).toHaveBeenCalledWith(20, 0);
    expect(screen.getByText("New NWC connections are added in Pricing Studio on iPhone or iPad.")).toBeInTheDocument();
    expect(screen.getByText("Agent wallet")).toBeInTheDocument();
    expect(screen.getByText(row.id)).toBeInTheDocument();
    expect(screen.getByText(/Last used:/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /add/i })).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "NWC connection actions" }));
    fireEvent.click(screen.getByRole("menuitem", { name: "Rename" }));
    const field = screen.getByLabelText("NWC connection name");
    fireEvent.change(field, { target: { value: "Renamed wallet" } });
    listed.mockResolvedValue(page([{ ...row, name: "Renamed wallet" }], 1, 0));
    fireEvent.click(screen.getByRole("button", { name: "Save" }));
    await waitFor(() => expect(renamed).toHaveBeenCalledWith(row.id, "Renamed wallet"));

    fireEvent.click(await screen.findByRole("button", { name: "NWC connection actions" }));
    fireEvent.click(screen.getByRole("menuitem", { name: "Remove" }));
    expect(screen.getByText(/Pricing Studio on iPhone or iPad will delete that connection from the iOS Keychain/i)).toBeInTheDocument();
    listed.mockResolvedValue(page([], 0, 0));
    fireEvent.click(screen.getByRole("button", { name: "Remove connection" }));
    await waitFor(() => expect(removed).toHaveBeenCalledWith(row.id));
  });

  it("shows the Lightning address and lets the patron set or clear it", async () => {
    listed.mockResolvedValue(page([{ ...row, lud16: "me@coinos.io" }, later], 2, 0));
    lud16Set.mockResolvedValue({ success: true, ...row, lud16: "you@getalby.com" });
    show();
    expect(await screen.findByText(/me@coinos.io/)).toBeInTheDocument();
    expect(screen.getByText("Not set")).toBeInTheDocument();

    fireEvent.click(screen.getAllByRole("button", { name: "NWC connection actions" })[0]);
    fireEvent.click(screen.getByRole("menuitem", { name: "Lightning address" }));
    const field = screen.getByLabelText("Lightning address for receiving zaps");
    expect(field).toHaveValue("me@coinos.io");
    fireEvent.change(field, { target: { value: " you@getalby.com " } });
    listed.mockResolvedValue(page([{ ...row, lud16: "you@getalby.com" }, later], 2, 0));
    fireEvent.click(screen.getByRole("button", { name: "Save" }));
    await waitFor(() => expect(lud16Set).toHaveBeenCalledWith(row.id, "you@getalby.com"));
    expect(await screen.findByText(/you@getalby.com/)).toBeInTheDocument();

    fireEvent.click(screen.getAllByRole("button", { name: "NWC connection actions" })[0]);
    fireEvent.click(screen.getByRole("menuitem", { name: "Lightning address" }));
    fireEvent.change(screen.getByLabelText("Lightning address for receiving zaps"), { target: { value: "" } });
    fireEvent.click(screen.getByRole("button", { name: "Save" }));
    await waitFor(() => expect(lud16Set).toHaveBeenLastCalledWith(row.id, ""));
  });

  it("shows an empty state that points to Pricing Studio on iPhone or iPad", async () => {
    listed.mockResolvedValue(page([], 0, 0));
    show();
    expect(await screen.findByRole("heading", { name: "No NWC connections yet" })).toBeInTheDocument();
    expect(screen.getByText(/Add an NWC connection in Pricing Studio on iPhone or iPad/)).toBeInTheDocument();
  });

  it("requests the displayed page and moves to the next page", async () => {
    listed.mockImplementation(async (_limit, offset) => {
      if (offset === 20) return page([later], 21, 20);
      return page([row], 21, 0);
    });
    show();
    expect(await screen.findByText("Agent wallet")).toBeInTheDocument();
    expect(listed).toHaveBeenCalledWith(20, 0);
    fireEvent.click(screen.getByRole("button", { name: /next/i }));
    expect(await screen.findByText("Spare wallet")).toBeInTheDocument();
    expect(listed).toHaveBeenCalledWith(20, 20);
    expect(screen.queryByText("Agent wallet")).not.toBeInTheDocument();
  });
});
