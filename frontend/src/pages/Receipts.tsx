import { useCallback, useEffect, useMemo, useState } from "react";
import { formatDateTime, formatSats, NO_FILTER, type RowFilter, type SortDir } from "@tollbooth-dpyc/web";
import {
  PageControls,
  RefreshButton,
  SortHeader,
  TableFilter,
  TableShell,
  tourTarget,
  useTimezone,
  useTour,
} from "@tollbooth-dpyc/web/react";
import { listAllReceipts, type PaymentRequestRow } from "../lib/mcp.ts";
import { visibleReceipts, type ReceiptSort } from "../lib/receipts.ts";
import { unixToIso } from "../lib/time.ts";
import { useT, type MessageKey } from "../i18n/index.ts";

const PAGE = 20;

const COLUMNS: { key: ReceiptSort; label: MessageKey; right?: boolean }[] = [
  { key: "when", label: "receipts.col.when" },
  { key: "amount", label: "receipts.col.amount", right: true },
  { key: "status", label: "receipts.col.status" },
  { key: "origin", label: "receipts.col.origin" },
  { key: "description", label: "receipts.col.description" },
];

export default function Receipts() {
  useTour("receipts");
  const t = useT();
  const [, zone] = useTimezone();
  const [rows, setRows] = useState<PaymentRequestRow[]>([]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [page, setPage] = useState(0);
  const [sort, setSort] = useState<ReceiptSort>("when");
  const [dir, setDir] = useState<SortDir>("desc");
  const [filter, setFilter] = useState<RowFilter>(NO_FILTER);

  const load = useCallback(async () => {
    setBusy(true);
    setError("");
    try {
      setRows(await listAllReceipts());
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const view = useMemo(
    () => visibleReceipts(rows, filter, sort, dir, page, PAGE),
    [rows, filter, sort, dir, page],
  );

  function sortBy(col: string, nextDir: SortDir) {
    setSort(col as ReceiptSort);
    setDir(nextDir);
    setPage(0);
  }

  return (
    <div className="page grid gap-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold">{t("receipts.title")}</h1>
          <p className="mt-1 max-w-2xl text-sm text-[var(--tb-muted)]">{t("receipts.intro")}</p>
        </div>
        <RefreshButton onRefresh={load} busy={busy} label={t("receipts.refresh")} classNames={{ root: "chip" }} />
      </div>
      <div {...tourTarget("receipts.filter")}>
        <TableFilter
          search={{
            value: filter.search,
            onSearch: (search) => {
              setFilter((f) => ({ ...f, search }));
              setPage(0);
            },
            placeholder: t("receipts.search"),
          }}
          dates={{
            from: filter.dateFrom,
            to: filter.dateTo,
            onFrom: (dateFrom) => {
              setFilter((f) => ({ ...f, dateFrom }));
              setPage(0);
            },
            onTo: (dateTo) => {
              setFilter((f) => ({ ...f, dateTo }));
              setPage(0);
            },
          }}
          onClear={() => {
            setFilter(NO_FILTER);
            setPage(0);
          }}
          classNames={{
            root: "flex flex-col gap-2 sm:flex-row sm:flex-wrap sm:items-center",
            search: "flex min-w-0 flex-1 flex-wrap items-center gap-2",
            input: "field min-w-0 flex-1 sm:max-w-xs",
            chip: "chip",
            dates: "flex flex-wrap items-center gap-2",
            date: "field w-auto min-w-0",
          }}
        />
      </div>
      {error && <p className="text-sm text-[var(--tb-err-ink)]">{error}</p>}
      {view.pageRows.length ? (
        <>
          <div {...tourTarget("receipts.table")}>
            <TableShell classNames={{ root: "overflow-x-auto", table: "w-full min-w-[40rem] text-left text-sm" }}>
              <thead>
                <tr>
                  {COLUMNS.map((c) => (
                    <SortHeader
                      key={c.key}
                      label={t(c.label)}
                      col={c.key}
                      activeCol={sort}
                      dir={dir}
                      onSort={sortBy}
                      initialDir={c.key === "description" || c.key === "origin" || c.key === "status" ? "asc" : "desc"}
                      classNames={{
                        cell: `py-2 font-medium ${c.right ? "text-right" : ""} pr-3`,
                        button: "inline-flex items-center gap-1",
                        active: "text-[var(--tb-accent)]",
                      }}
                    />
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--tb-line)]">
                {view.pageRows.map((row) => (
                  <tr key={row.request_id}>
                    <td className="whitespace-nowrap py-2 pr-3 text-[var(--tb-muted)]">
                      {formatDateTime(unixToIso(row.paid_at ?? row.created_at), zone, {
                        year: "numeric",
                        month: "2-digit",
                        day: "2-digit",
                        hour: "2-digit",
                        minute: "2-digit",
                      })}
                    </td>
                    <td className="py-2 pr-3 text-right tabular-nums">{formatSats(row.amount_sats)}</td>
                    <td className="py-2 pr-3">{statusLabel(t, row.status)}</td>
                    <td className="py-2 pr-3">{row.origin_mcp || "—"}</td>
                    <td className="py-2">{row.description || "—"}</td>
                  </tr>
                ))}
              </tbody>
            </TableShell>
          </div>
          <PageControls
            page={page}
            pageSize={PAGE}
            total={view.filtered.length}
            onPage={setPage}
            hideSinglePage
            classNames={{
              root: "flex flex-wrap items-center justify-between gap-2 text-sm",
              chip: "chip",
              label: "text-[var(--tb-muted)]",
            }}
          />
        </>
      ) : (
        <p className="muted text-sm">{busy ? t("app.loading") : t("receipts.empty")}</p>
      )}
    </div>
  );
}

function statusLabel(t: ReturnType<typeof useT>, status: string): string {
  const key = `receipts.status.${status}` as MessageKey;
  try {
    return t(key);
  } catch {
    return status;
  }
}
