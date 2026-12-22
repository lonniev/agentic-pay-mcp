import { describe, expect, it } from "vitest";
import { visibleReceipts } from "./receipts.ts";
import type { PaymentRequestRow } from "./mcp.ts";

const rows: PaymentRequestRow[] = [
  {
    request_id: "a",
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
  },
  {
    request_id: "b",
    payment_hash: "22",
    bolt11: "lnbc2",
    amount_sats: 10,
    description: "api fee",
    payee_pubkey: "03",
    expires_at: 1,
    origin_mcp: "cypher-mcp",
    agent_note: "lookup",
    status: "pending",
    created_at: 1_700_000_300,
  },
];

describe("visibleReceipts", () => {
  it("filters by search text", () => {
    const view = visibleReceipts(rows, { search: "coffee" }, "when", "desc", 0, 20);
    expect(view.filtered.map((r) => r.request_id)).toEqual(["a"]);
  });

  it("sorts by amount descending", () => {
    const view = visibleReceipts(rows, {}, "amount", "desc", 0, 20);
    expect(view.pageRows.map((r) => r.amount_sats)).toEqual([50, 10]);
  });

  it("pages the filtered set", () => {
    const view = visibleReceipts(rows, {}, "amount", "desc", 1, 1);
    expect(view.pageRows).toHaveLength(1);
    expect(view.pageRows[0]?.amount_sats).toBe(10);
  });
});
