/** Client-side receipt table: filter, sort, then page. */

import { filterRows, pageRows, type RowFilter, type SortDir } from "@tollbooth-dpyc/web";
import type { PaymentRequestRow } from "./mcp.ts";
import { unixToIso } from "./time.ts";

export type ReceiptSort = "when" | "amount" | "status" | "origin" | "description";

export function receiptSearchText(row: PaymentRequestRow): string {
  return [row.description, row.origin_mcp, row.agent_note, row.status, row.request_id, String(row.amount_sats)]
    .filter(Boolean)
    .join(" ");
}

export function sortReceipts(rows: readonly PaymentRequestRow[], col: ReceiptSort, dir: SortDir): PaymentRequestRow[] {
  const copy = [...rows];
  const sign = dir === "asc" ? 1 : -1;
  copy.sort((a, b) => {
    const av = receiptSortValue(a, col);
    const bv = receiptSortValue(b, col);
    if (av < bv) return -1 * sign;
    if (av > bv) return 1 * sign;
    return 0;
  });
  return copy;
}

function receiptSortValue(row: PaymentRequestRow, col: ReceiptSort): string | number {
  switch (col) {
    case "amount":
      return row.amount_sats;
    case "status":
      return row.status;
    case "origin":
      return row.origin_mcp ?? "";
    case "description":
      return row.description ?? "";
    case "when":
    default:
      return row.paid_at ?? row.created_at ?? 0;
  }
}

export function visibleReceipts(
  rows: readonly PaymentRequestRow[],
  filter: Partial<RowFilter>,
  col: ReceiptSort,
  dir: SortDir,
  page: number,
  pageSize: number,
): { filtered: PaymentRequestRow[]; pageRows: PaymentRequestRow[] } {
  const filtered = filterRows(rows, filter, {
    text: receiptSearchText,
    date: (row) => unixToIso(row.paid_at ?? row.created_at),
  });
  const sorted = sortReceipts(filtered, col, dir);
  return { filtered: sorted, pageRows: pageRows(sorted, page, pageSize) };
}
