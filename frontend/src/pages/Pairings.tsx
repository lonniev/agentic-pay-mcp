import { useCallback, useEffect, useId, useState } from "react";
import { Link, useLocation } from "react-router-dom";
import { formatDateTime } from "@tollbooth-dpyc/web";
import { ChevronDown, Link2, Share2, Wallet } from "lucide-react";
import { InfoTip, PageControls, QuoteScroller, RefreshButton, tourTarget, useTimezone, useTour } from "@tollbooth-dpyc/web/react";
import { PauseSwitch } from "../components/PauseSwitch.tsx";
import { SatsPresetNumber, WaitPresetNumber } from "../components/PresetNumber.tsx";
import { RowMenu } from "../components/RowMenu.tsx";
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
import { DEFAULT_WAIT, formatPolicySummary } from "../lib/policy.ts";
import { shuffledPairingQuotes } from "../lib/quotes.ts";
import { unixToIso } from "../lib/time.ts";
import { useT } from "../i18n/index.ts";

const PAGE = 20;
const DEFAULT_POLICY_HASH = "#default-policy";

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
  const [, zone] = useTimezone();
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
  const [pendingRemove, setPendingRemove] = useState<PairingRow | null>(null);
  const [defaultOpen, setDefaultOpen] = useState(() => location.hash === DEFAULT_POLICY_HASH);
  const originId = useId();
  const nwcId = useId();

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

  async function confirmRemove() {
    if (!pendingRemove) return;
    setBusy(true);
    setError("");
    try {
      await removePairing(pendingRemove.pairing_id);
      if (editing === pendingRemove.pairing_id) setEditing(null);
      setPendingRemove(null);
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

  function lastUsedLabel(stamp: number | null | undefined): string {
    if (!stamp) return t("pairings.neverUsed");
    return formatDateTime(unixToIso(stamp), zone, {
      year: "numeric",
      month: "2-digit",
      day: "2-digit",
      hour: "2-digit",
      minute: "2-digit",
    });
  }

  const editingRow = rows.find((row) => row.pairing_id === editing) ?? null;
  const defaultSummary = formatPolicySummary(maxSats, maxHour, DEFAULT_WAIT);

  return (
    <div className="page grid gap-4">
      <div className="grid gap-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h1 className="text-2xl font-semibold">{t("pairings.title")}</h1>
          <RefreshButton onRefresh={load} busy={busy} label={t("pairings.refresh")} classNames={{ root: "chip" }} />
        </div>
        <p className="max-w-3xl text-pretty text-sm leading-relaxed text-[var(--tb-ink)]">{t("pairings.intro")}</p>
        <ul className="grid gap-2 md:grid-cols-2">
          <li className="flex min-w-0 items-start gap-2.5 rounded-xl border border-[var(--tb-line)] bg-[var(--tb-surface)] px-3 py-2.5">
            <span className="mt-0.5 inline-flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-[color-mix(in_srgb,var(--tb-accent)_14%,var(--tb-surface-2))] text-[var(--tb-accent)]">
              <Wallet size={14} aria-hidden />
            </span>
            <p className="min-w-0 text-pretty text-sm leading-snug text-[var(--tb-muted)]">{t("pairings.introUse")}</p>
          </li>
          <li className="flex min-w-0 items-start gap-2.5 rounded-xl border border-[var(--tb-line)] bg-[var(--tb-surface)] px-3 py-2.5">
            <span className="mt-0.5 inline-flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-[color-mix(in_srgb,var(--tb-accent)_14%,var(--tb-surface-2))] text-[var(--tb-accent)]">
              <Share2 size={14} aria-hidden />
            </span>
            <p className="min-w-0 text-pretty text-sm leading-snug text-[var(--tb-muted)]">{t("pairings.introShare")}</p>
          </li>
        </ul>
      </div>
      <form
        id="pair-form"
        className="card grid gap-3 p-5"
        {...tourTarget("pairings.form")}
        onSubmit={(e) => {
          e.preventDefault();
          void create();
        }}
      >
        <div className="grid gap-3 sm:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)_auto] sm:items-end">
          <div className="grid gap-1 text-sm">
            <span className="field-label">
              <label htmlFor={originId}>{t("pairings.origin")}</label>
              <InfoTip text={t("pairings.originHint")} label={t("pairings.infoAbout", { field: t("pairings.origin") })} />
            </span>
            <input
              id={originId}
              className="field"
              value={origin}
              onChange={(e) => setOrigin(e.target.value)}
              placeholder={t("pairings.originPlaceholder")}
              autoComplete="off"
              spellCheck={false}
            />
          </div>
          <div className="grid gap-1 text-sm">
            <label htmlFor={nwcId}>{t("pairings.nwc")}</label>
            <select id={nwcId} className="field" value={entryId} onChange={(e) => setEntryId(e.target.value)}>
              {entries.map((entry) => (
                <option key={entry.id} value={entry.id}>
                  {entry.name}
                </option>
              ))}
            </select>
          </div>
          <button
            type="submit"
            className="chip chip-accent"
            disabled={busy || !origin.trim() || !entryId}
          >
            <Link2 size={16} aria-hidden />
            {t("pairings.save")}
          </button>
        </div>
        <WaitPresetNumber
          label={t("pairings.wait")}
          tip={t("pairings.waitHint")}
          tipLabel={t("pairings.infoAbout", { field: t("pairings.wait") })}
          value={waitSeconds}
          onChange={setWaitSeconds}
        />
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
          <div className="grid gap-3 lg:hidden" {...tourTarget("pairings.table")}>
            {rows.map((row) => (
              <article key={row.pairing_id} className="card grid gap-2 p-4">
                <div className="flex items-start justify-between gap-2">
                  <div className="min-w-0">
                    <div className="font-medium">{row.origin_mcp}</div>
                    <div className="text-sm text-[var(--tb-muted)]">
                      {row.nwc_available ? row.nwc_name : t("pairings.unavailable")}
                    </div>
                  </div>
                  <PairingMenu
                    t={t}
                    busy={busy}
                    onEdit={() => setEditing(row.pairing_id)}
                    onRemove={() => setPendingRemove(row)}
                  />
                </div>
                <PolicyLine row={row} t={t} />
                <div className="text-xs text-[var(--tb-muted)]">
                  {t("pairings.lastUsed")}: {lastUsedLabel(row.last_used)}
                </div>
                <Link className="text-sm underline" to={`/receipts?mcp=${encodeURIComponent(row.origin_mcp)}`}>
                  {t("pairings.receipts")}
                </Link>
              </article>
            ))}
          </div>
          <div className="card hidden overflow-hidden lg:block" {...tourTarget("pairings.table")}>
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-[var(--tb-line)] bg-[var(--tb-surface-2)] text-[var(--tb-muted)]">
                  <th className="px-4 py-3 font-medium">{t("pairings.col.mcp")}</th>
                  <th className="px-4 py-3 font-medium">{t("pairings.col.nwc")}</th>
                  <th className="px-4 py-3 font-medium">{t("pairings.col.policy")}</th>
                  <th className="px-4 py-3 font-medium">{t("pairings.col.lastUsed")}</th>
                  <th className="px-4 py-3 font-medium">{t("pairings.col.actions")}</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((row) => (
                  <tr
                    key={row.pairing_id}
                    className="border-b border-[var(--tb-line)] last:border-b-0 hover:bg-[var(--tb-surface-2)]"
                  >
                    <td className="px-4 py-3 align-top">
                      <div>{row.origin_mcp}</div>
                      <Link className="text-xs underline" to={`/receipts?mcp=${encodeURIComponent(row.origin_mcp)}`}>
                        {t("pairings.receipts")}
                      </Link>
                    </td>
                    <td className="px-4 py-3 align-top">
                      {row.nwc_available ? row.nwc_name : t("pairings.unavailable")}
                      <div className="font-mono text-xs text-[var(--tb-muted)]">{row.nwc_entry_id}</div>
                    </td>
                    <td className="px-4 py-3 align-top">
                      <PolicyLine row={row} t={t} />
                    </td>
                    <td className="whitespace-nowrap px-4 py-3 align-top text-[var(--tb-muted)]">
                      {lastUsedLabel(row.last_used)}
                    </td>
                    <td className="px-4 py-3 align-top">
                      <PairingMenu
                        t={t}
                        busy={busy}
                        onEdit={() => setEditing(row.pairing_id)}
                        onRemove={() => setPendingRemove(row)}
                      />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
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
        <div className="card grid gap-3 p-5">
          <h2 className="text-lg font-medium">{t("pairings.emptyTitle")}</h2>
          <p className="text-sm text-[var(--tb-muted)]">{t("pairings.empty")}</p>
          <button
            type="button"
            className="chip chip-accent w-fit"
            onClick={() => document.getElementById("pair-form")?.scrollIntoView({ block: "start" })}
          >
            {t("pairings.emptyCta")}
          </button>
        </div>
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
          <SatsPresetNumber
            label={t("policy.maxSatsShort")}
            value={editingRow.max_sats_per_request}
            onChange={(max_sats_per_request) => patch(editingRow.pairing_id, { max_sats_per_request })}
          />
          <label className="grid gap-1 text-sm">
            {t("policy.maxHourShort")}
            <input
              className="field"
              type="number"
              min={1}
              max={1000}
              value={editingRow.max_requests_per_hour}
              onChange={(e) => patch(editingRow.pairing_id, { max_requests_per_hour: Number(e.target.value) })}
            />
          </label>
          <WaitPresetNumber
            label={t("pairings.wait")}
            tip={t("pairings.waitHint")}
            tipLabel={t("pairings.infoAbout", { field: t("pairings.wait") })}
            value={editingRow.approval_wait_seconds ?? DEFAULT_WAIT}
            onChange={(approval_wait_seconds) => patch(editingRow.pairing_id, { approval_wait_seconds })}
          />
          <div {...tourTarget("policy.pause")}>
            <PauseSwitch
              paused={editingRow.paused}
              onChange={(next) => patch(editingRow.pairing_id, { paused: next })}
              title={t("policy.pause")}
              detail={t("policy.pauseRefuse")}
            />
          </div>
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
      {pendingRemove && (
        <div className="card grid gap-3 p-5" role="dialog" aria-labelledby="pairing-remove-title">
          <h2 id="pairing-remove-title" className="text-lg font-medium">
            {t("pairings.removeTitle")}
          </h2>
          <p className="text-sm leading-relaxed">{t("pairings.removeBody", { mcp: pendingRemove.origin_mcp })}</p>
          <div className="flex flex-wrap gap-2">
            <button type="button" className="chip chip-accent" disabled={busy} onClick={() => void confirmRemove()}>
              {t("pairings.removeConfirm")}
            </button>
            <button type="button" className="chip" disabled={busy} onClick={() => setPendingRemove(null)}>
              {t("nwc.cancel")}
            </button>
          </div>
        </div>
      )}
      <section id="default-policy" className="card overflow-hidden" {...tourTarget("policy.caps")}>
        <button
          type="button"
          className="flex w-full items-center gap-3 px-5 py-4 text-left"
          aria-expanded={defaultOpen}
          aria-controls="default-policy-form"
          onClick={() => setDefaultOpen((open) => !open)}
        >
          <span className="min-w-0 flex-1">
            <h2 className="text-lg font-medium">{t("policy.defaultTitle")}</h2>
            <span className="mt-0.5 flex flex-wrap items-center gap-2 text-sm text-[var(--tb-muted)]">
              {defaultSummary}
              {paused ? <span className="status-badge badge-paused">{t("pairings.paused")}</span> : null}
            </span>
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
            <SatsPresetNumber label={t("policy.maxSatsShort")} value={maxSats} onChange={setMaxSats} />
            <label className="grid gap-1 text-sm">
              {t("policy.maxHourShort")}
              <input
                className="field"
                type="number"
                min={1}
                max={1000}
                value={maxHour}
                onChange={(e) => setMaxHour(Number(e.target.value))}
              />
            </label>
            <div {...tourTarget("policy.pause")}>
              <PauseSwitch
                paused={paused}
                onChange={setPaused}
                title={t("policy.pause")}
                detail={t("policy.pauseRefuse")}
              />
            </div>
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

function PolicyLine({ row, t }: { row: PairingRow; t: ReturnType<typeof useT> }) {
  return (
    <div className="flex flex-wrap items-center gap-2">
      <span>
        {formatPolicySummary(
          row.max_sats_per_request,
          row.max_requests_per_hour,
          row.approval_wait_seconds ?? DEFAULT_WAIT,
        )}
      </span>
      {row.paused ? <span className="status-badge badge-paused">{t("pairings.paused")}</span> : null}
    </div>
  );
}

function PairingMenu({
  t,
  busy,
  onEdit,
  onRemove,
}: {
  t: ReturnType<typeof useT>;
  busy: boolean;
  onEdit: () => void;
  onRemove: () => void;
}) {
  if (busy) {
    return (
      <button type="button" className="chip px-2" disabled aria-label={t("pairings.more")}>
        …
      </button>
    );
  }
  return (
    <RowMenu
      label={t("pairings.more")}
      items={[
        { label: t("pairings.edit"), onSelect: onEdit },
        { label: t("pairings.remove"), onSelect: onRemove, danger: true },
      ]}
    />
  );
}
