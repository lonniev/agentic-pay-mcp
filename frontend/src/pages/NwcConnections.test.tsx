import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { TourProvider } from "@tollbooth-dpyc/web/react";
import { registerAgenticPay } from "../i18n/index.ts";
import { tours } from "../lib/tours.ts";
import NwcConnections from "./NwcConnections.tsx";

vi.mock("../lib/mcp.ts", () => ({
  listAllNwcEntries: vi.fn(),
  renameNwcEntry: vi.fn(),
  removeNwcEntry: vi.fn(),
}));

import { listAllNwcEntries, removeNwcEntry, renameNwcEntry } from "../lib/mcp.ts";

const listed = vi.mocked(listAllNwcEntries);
const renamed = vi.mocked(renameNwcEntry);
const removed = vi.mocked(removeNwcEntry);

await registerAgenticPay();

const row = { id: "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa", name: "Agent wallet", updated_at: 1 };

function show() {
  return render(
    <TourProvider tours={tours()}>
      <NwcConnections />
    </TourProvider>,
  );
}

describe("NWC Connections", () => {
  it("shows a table of names and IDs with rename and remove, and no add button", async () => {
    listed.mockResolvedValue({
      success: true,
      total: 1,
      limit: 100,
      offset: 0,
      rows: [row],
      removed_ids: [],
    });
    renamed.mockResolvedValue({ success: true, ...row, name: "Renamed wallet" });
    removed.mockResolvedValue({ success: true, id: row.id, removed: true });
    show();
    expect(await screen.findByRole("heading", { name: "NWC Connections" })).toBeInTheDocument();
    expect(screen.getByText("New NWC connections are added in Pricing Studio on iPhone or iPad.")).toBeInTheDocument();
    expect(screen.getByText("Agent wallet")).toBeInTheDocument();
    expect(screen.getByText(row.id)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /add/i })).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Rename" }));
    const field = screen.getByLabelText("NWC entry name");
    fireEvent.change(field, { target: { value: "Renamed wallet" } });
    listed.mockResolvedValue({
      success: true,
      total: 1,
      limit: 100,
      offset: 0,
      rows: [{ ...row, name: "Renamed wallet" }],
      removed_ids: [],
    });
    fireEvent.click(screen.getByRole("button", { name: "Save" }));
    await waitFor(() => expect(renamed).toHaveBeenCalledWith(row.id, "Renamed wallet"));

    fireEvent.click(await screen.findByRole("button", { name: "Remove" }));
    expect(screen.getByText(/Pricing Studio will delete that connection from the iOS Keychain/i)).toBeInTheDocument();
    listed.mockResolvedValue({
      success: true,
      total: 0,
      limit: 100,
      offset: 0,
      rows: [],
      removed_ids: [row.id],
    });
    fireEvent.click(screen.getByRole("button", { name: "Remove entry" }));
    await waitFor(() => expect(removed).toHaveBeenCalledWith(row.id));
  });
});
