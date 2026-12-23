import { useCallback, useEffect, useState } from "react";
import { useLocation } from "react-router-dom";
import { formatSats } from "@tollbooth-dpyc/web";
import { ChevronDown, Link2 } from "lucide-react";
import { PageControls, QuoteScroller, RefreshButton, TableShell, tourTarget, useTour } from "@tollbooth-dpyc/web/react";
import {
  getPolicy,
  listPairings,
  readNwcEntryChoices,
  removePairing,
  savePairing,
  setPairingPolicy,
  setPolicy,
  type NwcEntryRow,
  type PairingRow,
} from "../lib/mcp.ts";
import { shuffledPairingQuotes } from "../lib/quotes.ts";
import { useT } from "../i18n/index.ts";

const PAGE = 20;
const DEFAULT_POLICY_HASH = "#default-policy";
const DEFAULT_WAIT = 120;
const MIN_WAIT = 10;
const MAX_WAIT = 600;

const QUOTE_CLASS = {
  root: "card px-4 py-5 text-center",
  heading: "text-xs uppercase leading-snug tracking-[0.12em] text-[var(--tb-muted)] sm:tracking-[0.16em]",
  figure: "mx-auto flex min-h-[6.5rem] max-w-xl flex-col justify-center gap-2",
  text: "text-[15px] italic leading-relaxed",
  mark: "text-[var(--tb-accent)]",
  author: "text-[11px] uppercase tracking-[0.18em] text-[var(--tb-muted)]",
};

export default function Pairings() {
  useTour("pairings");
  const t = useT();
  const location = useLocation();
  const [rows, setRows] = useState<PairingRow[]>([]);
  const [total, setTotal] = useState(0);
  const [entries, setEntries] = useState<NwcEntryRow[]>([]);
  const [origin, setOrigin] = useState("");
  const [entryId, setEntryId] = useState("");
  const [waitSeconds, setWaitSeconds] = useState(DEFAULT_WAIT);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [page, setPage] = useState(0);
  const [maxSats, setMaxSats] = useState(100000);
  const [maxHour, setMaxHour] = useState(30);
  const [paused, setPaused] = useState(false);
  const [saved, setSaved] = useState("");
  const [editing, setEditing] = useState<string | null>(null);
  const [defaultOpen, setDefaultOpen] = useState(() => location.hash === DEFAULT_POLICY_HASH);

  const load = useCallback(async () => {
    setBusy(true);
    setError("");
    try {
      const [pairings, choices, policy] = await Promise.all([
        listPairings(PAGE, page * PAGE),
        readNwcEntryChoices(),
        getPolicy(),
      ]);
      if (!pairings.rows.length && pairings.total > 0 && page > 0) {
        setPage(page - 1);
        return;
      }
      setRows(pairings.rows);
      setTotal(pairings.total);
      setEntries(choices);
      setEntryId((current) => current || choices[0]?.id || "");
      setMaxSats(policy.max_sats_per_request);
      setMaxHour(policy.max_requests_per_hour);
      setPaused(policy.paused);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }, [page]);

  useEffect(() => {
    void load();
  }, [load]);

  useEffect(() => {
    if (location.hash !== DEFAULT_POLICY_HASH) return;
    setDefaultOpen(true);
    document.getElementById("default-policy")?.scrollIntoView({ block: "start" });
  }, [location.hash]);

  async function create() {
    setBusy(true);
    setError("");
    setSaved("");
    try {
      await savePairing({
        origin_mcp: origin.trim(),
        nwc_entry_id: entryId,
        approval_wait_seconds: waitSeconds,
      });
      setOrigin("");
      setWaitSeconds(DEFAULT_WAIT);
      await load();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function drop(pairingId: string) {
    setBusy(true);
    setError("");
    try {
      await removePairing(pairingId);
      if (editing === pairingId) setEditing(null);
      await load();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function saveDefault() {
    setBusy(true);
    setError("");
    setSaved("");
    try {
      const policy = await setPolicy(maxSats, maxHour, paused);
      setMaxSats(policy.max_sats_per_request);
      setMaxHour(policy.max_requests_per_hour);
      setPaused(policy.paused);
      setSaved(t("policy.saved"));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function savePairingCaps(row: PairingRow) {
    setBusy(true);
    setError("");
    setSaved("");
    try {
      const updated = await setPairingPolicy(
        row.pairing_id,
        row.max_sats_per_request,
        row.max_requests_per_hour,
        row.paused,
        row.approval_wait_seconds,
      );
      setRows((current) => current.map((item) => (item.pairing_id === updated.pairing_id ? { ...item, ...updated } : item)));
      setSaved(t("policy.pairingSaved"));
      setEditing(null);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  function patch(pairingId: string, next: Partial<PairingRow>) {
    setRows((current) => current.map((row) => (row.pairing_id === pairingId ? { ...row, ...next } : row)));
  }

  const editingRow = rows.find((row) => row.pairing_id === editing) ?? null;
  const defaultSummary = t("policy.defaultSummary", {
    sats: formatSats(maxSats),
    hour: String(maxHour),
    state: paused ? t("pairings.paused") : t("policy.live"),
  });

  return (
    <div className="page grid gap-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0 flex-1">
          <h1 className="text-2xl font-semibold">{t("pairings.title")}</h1>
          <p className="mt-1 text-sm text-[var(--tb-muted)]">{t("pairings.intro")}</p>
        </div>
        <RefreshButton onRefresh={load} busy={busy} label={t("pairings.refresh")} classNames={{ root: "chip" }} />
      </div>
      <form
        className="card grid gap-2 p-5"
        {...tourTarget("pairings.form")}
        onSubmit={(e) => {
          e.preventDefault();
          void create();
        }}
      >
        <div className="grid gap-3 sm:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)_5.75rem_auto] sm:items-end">
          <label className="grid gap-1 text-sm sm:col-start-1 sm:row-start-1">
            {t("pairings.origin")}
            <input
              className="field"
              value={origin}
              onChange={(e) => setOrigin(e.target.value)}
              placeholder={t("pairings.originPlaceholder")}
              autoComplete="off"
              spellCheck={false}
            />
          </label>
          <label className="grid gap-1 text-sm sm:col-start-2 sm:row-start-1">
            {t("pairings.nwc")}
            <select className="field" value={entryId} onChange={(e) => setEntryId(e.target.value)}>
              {entries.map((entry) => (
                <option key={entry.id} value={entry.id}>
                  {entry.name}
                </option>
              ))}
            </select>
          </label>
          <label className="grid gap-1 text-sm sm:col-start-3 sm:row-start-1">
            {t("pairings.wait")}
            <input
              className="field"
              type="number"
              min={MIN_WAIT}
              max={MAX_WAIT}
              value={waitSeconds}
              onChange={(e) => setWaitSeconds(Number(e.target.value))}
            />
          </label>
          <p className="text-xs text-[var(--tb-muted)] sm:col-span-4 sm:row-start-2">{t("pairings.originHint")}</p>
          <button
            type="submit"
            className="chip chip-accent sm:col-start-4 sm:row-start-1"
            disabled={busy || !origin.trim() || !entryId}
          >
            <Link2 size={16} aria-hidden />
            {t("pairings.save")}
          </button>
        </div>
      </form>
      {error && <p className="text-sm text-[var(--tb-err-ink)]">{error}</p>}
      {saved && <p className="text-sm text-[var(--tb-ok)]">{saved}</p>}
      {busy && !rows.length ? (
        <QuoteScroller
          quotes={shuffledPairingQuotes(t)}
          heading={t("pairings.loading")}
          spinner
          intervalMs={7000}
          classNames={QUOTE_CLASS}
        />
      ) : rows.length ? (
        <>
          <div className="card overflow-hidden" {...tourTarget("pairings.table")}>
            <TableShell classNames={{ root: "overflow-x-auto", table: "w-full min-w-[44rem] text-left text-sm" }}>
              <thead>
                <tr className="border-b border-[var(--tb-line)] bg-[var(--tb-surface-2)] text-[var(--tb-muted)]">
                  <th className="px-4 py-3 font-medium">{t("pairings.col.mcp")}</th>
                  <th className="px-4 py-3 font-medium">{t("pairings.col.nwc")}</th>
                  <th className="px-4 py-3 font-medium">{t("pairings.col.policy")}</th>
                  <th className="px-4 py-3 font-medium">{t("pairings.col.actions")}</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((row) => (
                  <tr
                    key={row.pairing_id}
                    className="border-b border-[var(--tb-line)] last:border-b-0 hover:bg-[var(--tb-surface-2)]"
                  >
                    <td className="px-4 py-3 align-top">{row.origin_mcp}</td>
                    <td className="px-4 py-3 align-top">
                      {row.nwc_available ? row.nwc_name : t("pairings.unavailable")}
                      <div className="font-mono text-xs text-[var(--tb-muted)]">{row.nwc_entry_id}</div>
                    </td>
                    <td className="px-4 py-3 align-top">
                      {t("pairings.policySummary", {
                        sats: String(row.max_sats_per_request),
                        hour: String(row.max_requests_per_hour),
                        wait: String(row.approval_wait_seconds ?? DEFAULT_WAIT),
                      })}
                      {row.paused ? ` · ${t("pairings.paused")}` : ""}
                    </td>
                    <td className="px-4 py-3 align-top">
                      <div className="flex flex-wrap gap-2">
                        <button type="button" className="chip" disabled={busy} onClick={() => setEditing(row.pairing_id)}>
                          {t("nav.policy")}
                        </button>
                        <button type="button" className="chip" disabled={busy} onClick={() => void drop(row.pairing_id)}>
                          {t("pairings.remove")}
                        </button>
                      </div>
                    </td>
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
        <p className="muted text-sm">{t("pairings.empty")}</p>
      )}
      {editingRow && (
        <form
          className="card grid gap-4 p-5"
          onSubmit={(e) => {
            e.preventDefault();
            void savePairingCaps(editingRow);
          }}
        >
          <h2 className="text-lg font-medium">{t("policy.pairingTitle", { mcp: editingRow.origin_mcp })}</h2>
          <p className="text-sm text-[var(--tb-muted)]">
            {editingRow.nwc_available ? editingRow.nwc_name : t("pairings.unavailable")}
          </p>
          <label className="grid gap-1 text-sm">
            {t("policy.maxSats")}
            <input
              className="field"
              type="number"
              min={1}
              max={10_000_000}
              value={editingRow.max_sats_per_request}
              onChange={(e) => patch(editingRow.pairing_id, { max_sats_per_request: Number(e.target.value) })}
            />
          </label>
          <label className="grid gap-1 text-sm">
            {t("policy.maxHour")}
            <input
              className="field"
              type="number"
              min={1}
              max={1000}
              value={editingRow.max_requests_per_hour}
              onChange={(e) => patch(editingRow.pairing_id, { max_requests_per_hour: Number(e.target.value) })}
            />
          </label>
          <label className="grid gap-1 text-sm">
            {t("pairings.wait")}
            <input
              className="field"
              type="number"
              min={MIN_WAIT}
              max={MAX_WAIT}
              value={editingRow.approval_wait_seconds ?? DEFAULT_WAIT}
              onChange={(e) => patch(editingRow.pairing_id, { approval_wait_seconds: Number(e.target.value) })}
            />
          </label>
          <label className="flex items-center gap-3 text-sm">
            <input
              type="checkbox"
              className="h-5 w-5 accent-[var(--tb-accent)]"
              checked={editingRow.paused}
              onChange={(e) => patch(editingRow.pairing_id, { paused: e.target.checked })}
            />
            {t("policy.paused")}
          </label>
          <div className="flex flex-wrap gap-2">
            <button type="submit" className="chip chip-accent w-fit" disabled={busy}>
              {t("policy.savePairing")}
            </button>
            <button type="button" className="chip" disabled={busy} onClick={() => setEditing(null)}>
              {t("nwc.cancel")}
            </button>
          </div>
        </form>
      )}
      <section
        id="default-policy"
        className="card overflow-hidden"
        {...tourTarget("policy.caps")}
      >
        <button
          type="button"
          className="flex w-full items-center gap-3 px-5 py-4 text-left"
          aria-expanded={defaultOpen}
          aria-controls="default-policy-form"
          onClick={() => setDefaultOpen((open) => !open)}
        >
          <span className="min-w-0 flex-1">
            <h2 className="text-lg font-medium">{t("policy.defaultTitle")}</h2>
            <span className="mt-0.5 block text-sm text-[var(--tb-muted)]">{defaultSummary}</span>
          </span>
          <ChevronDown
            size={18}
            aria-hidden
            className={`shrink-0 text-[var(--tb-muted)] transition-transform ${defaultOpen ? "rotate-180" : ""}`}
          />
        </button>
        {defaultOpen && (
          <form
            id="default-policy-form"
            className="grid gap-4 border-t border-[var(--tb-line)] p-5"
            onSubmit={(e) => {
              e.preventDefault();
              void saveDefault();
            }}
          >
            <p className="text-sm text-[var(--tb-muted)]">{t("policy.defaultIntro")}</p>
            <label className="grid gap-1 text-sm">
              {t("policy.maxSats")}
              <input
                className="field"
                type="number"
                min={1}
                max={10_000_000}
                value={maxSats}
                onChange={(e) => setMaxSats(Number(e.target.value))}
              />
            </label>
            <label className="grid gap-1 text-sm">
              {t("policy.maxHour")}
              <input
                className="field"
                type="number"
                min={1}
                max={1000}
                value={maxHour}
                onChange={(e) => setMaxHour(Number(e.target.value))}
              />
            </label>
            <label className="flex items-center gap-3 text-sm" {...tourTarget("policy.pause")}>
              <input
                type="checkbox"
                className="h-5 w-5 accent-[var(--tb-accent)]"
                checked={paused}
                onChange={(e) => setPaused(e.target.checked)}
              />
              {t("policy.paused")}
            </label>
            <p className="text-sm text-[var(--tb-muted)]">{paused ? t("policy.pausedOn") : t("policy.pausedOff")}</p>
            <button type="submit" className="chip chip-accent w-fit" disabled={busy}>
              {t("policy.save")}
            </button>
          </form>
        )}
      </section>
    </div>
  );
}
