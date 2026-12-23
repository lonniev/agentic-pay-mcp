import { useCallback, useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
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
import { StatusBadge } from "../components/StatusBadge.tsx";
import { listReceipts, type PaymentRequestRow } from "../lib/mcp.ts";
import { dateEndUnix, dateStartUnix } from "../lib/policy.ts";
import { unixToIso } from "../lib/time.ts";
import { useT, type MessageKey } from "../i18n/index.ts";

const PAGE = 20;
const OUTCOMES = ["", "pending", "paid", "denied", "expired", "failed", "cancelled"] as const;

const COLUMNS: { key: ReceiptSort; label: MessageKey; right?: boolean }[] = [
  { key: "when", label: "receipts.col.when" },
  { key: "amount", label: "receipts.col.amount", right: true },
  { key: "status", label: "receipts.col.status" },
  { key: "origin", label: "receipts.col.origin" },
  { key: "description", label: "receipts.col.description" },
];

type ReceiptSort = "when" | "amount" | "status" | "origin" | "description";

export default function Receipts() {
  useTour("receipts");
  const t = useT();
  const [, zone] = useTimezone();
  const [params, setParams] = useSearchParams();
  const originMcp = params.get("mcp") ?? "";
  const [rows, setRows] = useState<PaymentRequestRow[]>([]);
  const [total, setTotal] = useState(0);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [page, setPage] = useState(0);
  const [sort, setSort] = useState<ReceiptSort>("when");
  const [dir, setDir] = useState<SortDir>("desc");
  const [filter, setFilter] = useState<RowFilter>(NO_FILTER);
  const [outcome, setOutcome] = useState("");

  const load = useCallback(async () => {
    setBusy(true);
    setError("");
    try {
      const listed = await listReceipts({
        limit: PAGE,
        offset: page * PAGE,
        status: outcome || undefined,
        origin_mcp: originMcp || undefined,
        search: filter.search || undefined,
        created_from: dateStartUnix(filter.dateFrom),
        created_to: dateEndUnix(filter.dateTo),
        sort,
        direction: dir,
      });
      if (!listed.rows.length && listed.total > 0 && page > 0) {
        setPage(page - 1);
        return;
      }
      setRows(listed.rows);
      setTotal(listed.total);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }, [page, outcome, originMcp, filter.search, filter.dateFrom, filter.dateTo, sort, dir]);

  useEffect(() => {
    void load();
  }, [load]);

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
          {originMcp ? (
            <p className="mt-1 text-sm">
              {t("receipts.mcpFilter", { mcp: originMcp })}{" "}
              <button
                type="button"
                className="underline"
                onClick={() => {
                  params.delete("mcp");
                  setParams(params);
                  setPage(0);
                }}
              >
                {t("receipts.clearMcp")}
              </button>
            </p>
          ) : null}
        </div>
        <RefreshButton onRefresh={load} busy={busy} label={t("receipts.refresh")} classNames={{ root: "chip" }} />
      </div>
      <div className="flex flex-wrap gap-1.5" {...tourTarget("receipts.filter")}>
        {OUTCOMES.map((value) => (
          <button
            key={value || "all"}
            type="button"
            className={outcome === value ? "chip chip-on" : "chip"}
            onClick={() => {
              setOutcome(value);
              setPage(0);
            }}
          >
            {value ? t(`receipts.status.${value}` as MessageKey) : t("receipts.filter.all")}
          </button>
        ))}
      </div>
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
          setOutcome("");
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
      {error && <p className="text-sm text-[var(--tb-err-ink)]">{error}</p>}
      {rows.length ? (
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
                {rows.map((row) => (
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
                    <td className="py-2 pr-3">
                      <StatusBadge status={row.status} label={statusLabel(t, row.status)} />
                    </td>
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
            total={total}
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
