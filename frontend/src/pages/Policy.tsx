import { useCallback, useEffect, useState } from "react";
import { RefreshButton, tourTarget, useTour } from "@tollbooth-dpyc/web/react";
import { getPolicy, setPolicy } from "../lib/mcp.ts";
import { useT } from "../i18n/index.ts";

export default function Policy() {
  useTour("policy");
  const t = useT();
  const [maxSats, setMaxSats] = useState(100000);
  const [maxHour, setMaxHour] = useState(30);
  const [paused, setPaused] = useState(false);
  const [busy, setBusy] = useState(false);
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    setBusy(true);
    setError("");
    try {
      const policy = await getPolicy();
      setMaxSats(policy.max_sats_per_request);
      setMaxHour(policy.max_requests_per_hour);
      setPaused(policy.paused);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  async function save() {
    setBusy(true);
    setError("");
    setSaved(false);
    try {
      const policy = await setPolicy(maxSats, maxHour, paused);
      setMaxSats(policy.max_sats_per_request);
      setMaxHour(policy.max_requests_per_hour);
      setPaused(policy.paused);
      setSaved(true);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="page grid max-w-xl gap-4">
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
          void save();
        }}
      >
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
        {saved && <p className="text-sm text-[var(--tb-ok)]">{t("policy.saved")}</p>}
        {error && <p className="text-sm text-[var(--tb-err-ink)]">{error}</p>}
      </form>
    </div>
  );
}
