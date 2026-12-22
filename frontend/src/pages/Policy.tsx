import { useCallback, useEffect, useState } from "react";
import { PageControls, RefreshButton, tourTarget, useTour } from "@tollbooth-dpyc/web/react";
import { getPolicy, listPairings, setPairingPolicy, setPolicy, type PairingRow } from "../lib/mcp.ts";

const PAGE = 20;
import { useT } from "../i18n/index.ts";

export default function Policy() {
  useTour("policy");
  const t = useT();
  const [maxSats, setMaxSats] = useState(100000);
  const [maxHour, setMaxHour] = useState(30);
  const [paused, setPaused] = useState(false);
  const [pairings, setPairings] = useState<PairingRow[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(0);
  const [busy, setBusy] = useState(false);
  const [saved, setSaved] = useState("");
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    setBusy(true);
    setError("");
    try {
      const [policy, listed] = await Promise.all([getPolicy(), listPairings(PAGE, page * PAGE)]);
      setMaxSats(policy.max_sats_per_request);
      setMaxHour(policy.max_requests_per_hour);
      setPaused(policy.paused);
      setPairings(listed.rows);
      setTotal(listed.total);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }, [page]);

  useEffect(() => {
    void load();
  }, [load]);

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

  async function savePairing(row: PairingRow) {
    setBusy(true);
    setError("");
    setSaved("");
    try {
      const updated = await setPairingPolicy(
        row.pairing_id,
        row.max_sats_per_request,
        row.max_requests_per_hour,
        row.paused,
      );
      setPairings((current) => current.map((item) => (item.pairing_id === updated.pairing_id ? { ...item, ...updated } : item)));
      setSaved(t("policy.pairingSaved"));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  function patch(pairingId: string, next: Partial<PairingRow>) {
    setPairings((current) => current.map((row) => (row.pairing_id === pairingId ? { ...row, ...next } : row)));
  }

  return (
    <div className="page grid max-w-3xl gap-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold">{t("policy.title")}</h1>
          <p className="mt-1 text-sm text-[var(--tb-muted)]">{t("policy.intro")}</p>
        </div>
        <RefreshButton onRefresh={load} busy={busy} label={t("policy.refresh")} classNames={{ root: "chip" }} />
      </div>
      <form
        className="card grid gap-4 p-5"
        onSubmit={(e) => {
          e.preventDefault();
          void saveDefault();
        }}
      >
        <h2 className="text-lg font-medium">{t("policy.defaultTitle")}</h2>
        <p className="text-sm text-[var(--tb-muted)]">{t("policy.defaultIntro")}</p>
        <label className="grid gap-1 text-sm" {...tourTarget("policy.caps")}>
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
      {pairings.map((row) => (
        <form
          key={row.pairing_id}
          className="card grid gap-4 p-5"
          onSubmit={(e) => {
            e.preventDefault();
            void savePairing(row);
          }}
        >
          <h2 className="text-lg font-medium">{t("policy.pairingTitle", { mcp: row.origin_mcp })}</h2>
          <p className="text-sm text-[var(--tb-muted)]">
            {row.nwc_available ? row.nwc_name : t("pairings.unavailable")}
          </p>
          <label className="grid gap-1 text-sm">
            {t("policy.maxSats")}
            <input
              className="field"
              type="number"
              min={1}
              max={10_000_000}
              value={row.max_sats_per_request}
              onChange={(e) => patch(row.pairing_id, { max_sats_per_request: Number(e.target.value) })}
            />
          </label>
          <label className="grid gap-1 text-sm">
            {t("policy.maxHour")}
            <input
              className="field"
              type="number"
              min={1}
              max={1000}
              value={row.max_requests_per_hour}
              onChange={(e) => patch(row.pairing_id, { max_requests_per_hour: Number(e.target.value) })}
            />
          </label>
          <label className="flex items-center gap-3 text-sm">
            <input
              type="checkbox"
              className="h-5 w-5 accent-[var(--tb-accent)]"
              checked={row.paused}
              onChange={(e) => patch(row.pairing_id, { paused: e.target.checked })}
            />
            {t("policy.paused")}
          </label>
          <button type="submit" className="chip chip-accent w-fit" disabled={busy}>
            {t("policy.savePairing")}
          </button>
        </form>
      ))}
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
      {saved && <p className="text-sm text-[var(--tb-ok)]">{saved}</p>}
      {error && <p className="text-sm text-[var(--tb-err-ink)]">{error}</p>}
    </div>
  );
}
