import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { PageControls, RefreshButton, TableShell, tourTarget, useTour } from "@tollbooth-dpyc/web/react";
import {
  listPairings,
  readNwcEntryChoices,
  removePairing,
  savePairing,
  type NwcEntryRow,
  type PairingRow,
} from "../lib/mcp.ts";
import { useT } from "../i18n/index.ts";

const PAGE = 20;

export default function Pairings() {
  useTour("pairings");
  const t = useT();
  const [rows, setRows] = useState<PairingRow[]>([]);
  const [total, setTotal] = useState(0);
  const [entries, setEntries] = useState<NwcEntryRow[]>([]);
  const [origin, setOrigin] = useState("");
  const [entryId, setEntryId] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [page, setPage] = useState(0);

  const load = useCallback(async () => {
    setBusy(true);
    setError("");
    try {
      const [pairings, choices] = await Promise.all([listPairings(PAGE, page * PAGE), readNwcEntryChoices()]);
      if (!pairings.rows.length && pairings.total > 0 && page > 0) {
        setPage(page - 1);
        return;
      }
      setRows(pairings.rows);
      setTotal(pairings.total);
      setEntries(choices);
      setEntryId((current) => current || choices[0]?.id || "");
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }, [page]);

  useEffect(() => {
    void load();
  }, [load]);

  async function create() {
    setBusy(true);
    setError("");
    try {
      await savePairing({ origin_mcp: origin.trim(), nwc_entry_id: entryId });
      setOrigin("");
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
      await load();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="page grid gap-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold">{t("pairings.title")}</h1>
          <p className="mt-1 max-w-2xl text-sm text-[var(--tb-muted)]">{t("pairings.intro")}</p>
        </div>
        <RefreshButton onRefresh={load} busy={busy} label={t("pairings.refresh")} classNames={{ root: "chip" }} />
      </div>
      <form
        className="card grid gap-3 p-5 sm:grid-cols-[minmax(0,1fr)_minmax(0,1fr)_auto] sm:items-end"
        {...tourTarget("pairings.form")}
        onSubmit={(e) => {
          e.preventDefault();
          void create();
        }}
      >
        <label className="grid gap-1 text-sm">
          {t("pairings.origin")}
          <input className="field" value={origin} onChange={(e) => setOrigin(e.target.value)} />
        </label>
        <label className="grid gap-1 text-sm">
          {t("pairings.nwc")}
          <select className="field" value={entryId} onChange={(e) => setEntryId(e.target.value)}>
            {entries.map((entry) => (
              <option key={entry.id} value={entry.id}>
                {entry.name}
              </option>
            ))}
          </select>
        </label>
        <button type="submit" className="chip chip-accent" disabled={busy || !origin.trim() || !entryId}>
          {t("pairings.save")}
        </button>
      </form>
      {error && <p className="text-sm text-[var(--tb-err-ink)]">{error}</p>}
      {rows.length ? (
        <>
          <div {...tourTarget("pairings.table")}>
            <TableShell classNames={{ root: "overflow-x-auto", table: "w-full min-w-[40rem] text-left text-sm" }}>
              <thead>
                <tr>
                  <th className="py-2 pr-3 font-medium">{t("pairings.col.mcp")}</th>
                  <th className="py-2 pr-3 font-medium">{t("pairings.col.nwc")}</th>
                  <th className="py-2 pr-3 font-medium">{t("pairings.col.policy")}</th>
                  <th className="py-2 font-medium">{t("pairings.col.actions")}</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--tb-line)]">
                {rows.map((row) => (
                  <tr key={row.pairing_id}>
                    <td className="py-2 pr-3">{row.origin_mcp}</td>
                    <td className="py-2 pr-3">
                      {row.nwc_available ? row.nwc_name : t("pairings.unavailable")}
                      <div className="font-mono text-xs text-[var(--tb-muted)]">{row.nwc_entry_id}</div>
                    </td>
                    <td className="py-2 pr-3">
                      {t("pairings.policySummary", {
                        sats: String(row.max_sats_per_request),
                        hour: String(row.max_requests_per_hour),
                      })}
                      {row.paused ? ` · ${t("pairings.paused")}` : ""}
                    </td>
                    <td className="py-2">
                      <div className="flex flex-wrap gap-2">
                        <Link to="/policy" className="chip">
                          {t("nav.policy")}
                        </Link>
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
        <p className="muted text-sm">{busy ? t("app.loading") : t("pairings.empty")}</p>
      )}
    </div>
  );
}
