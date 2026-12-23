import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Link2 } from "lucide-react";
import { tourTarget, useTour } from "@tollbooth-dpyc/web/react";
import { readNwcEntryChoices, savePairing, testWatchPing, type NwcEntryRow } from "../lib/mcp.ts";
import { useT } from "../i18n/index.ts";

const STEPS = ["credits", "watch", "nwc", "pair"] as const;

export default function Setup() {
  useTour("setup");
  const t = useT();
  const [step, setStep] = useState(0);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [entries, setEntries] = useState<NwcEntryRow[]>([]);
  const [origin, setOrigin] = useState("");
  const [entryId, setEntryId] = useState("");
  const [waitSeconds, setWaitSeconds] = useState(120);

  const loadEntries = useCallback(async () => {
    try {
      const choices = await readNwcEntryChoices();
      setEntries(choices);
      setEntryId((current) => current || choices[0]?.id || "");
    } catch (e) {
      setError((e as Error).message);
    }
  }, []);

  useEffect(() => {
    void loadEntries();
  }, [loadEntries]);

  async function ping() {
    setBusy(true);
    setError("");
    setMessage("");
    try {
      const result = await testWatchPing();
      setMessage(t("setup.pingOk", { id: result.request_id }));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function pair() {
    setBusy(true);
    setError("");
    setMessage("");
    try {
      await savePairing({
        origin_mcp: origin.trim(),
        nwc_entry_id: entryId,
        approval_wait_seconds: waitSeconds,
      });
      setMessage(t("setup.pairOk"));
      setOrigin("");
      setWaitSeconds(120);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  const current = STEPS[step];

  return (
    <div className="page grid max-w-3xl gap-4">
      <h1 className="text-2xl font-semibold">{t("setup.title")}</h1>
      <p className="text-sm text-[var(--tb-muted)]">{t("setup.intro")}</p>
      <ol className="flex flex-wrap gap-2" {...tourTarget("setup.guide")}>
        {STEPS.map((id, index) => (
          <li key={id}>
            <button
              type="button"
              className={index === step ? "chip chip-on" : "chip"}
              onClick={() => setStep(index)}
            >
              {index + 1}. {t(`setup.step.${id}`)}
            </button>
          </li>
        ))}
      </ol>
      <section className="card grid gap-3 p-5">
        <h2 className="text-lg font-medium">{t(`setup.${current}.title`)}</h2>
        <p className="text-sm leading-relaxed">{t(`setup.${current}.body`)}</p>
        {current === "credits" && (
          <a className="chip w-fit" href="https://pricing.tollbooth-dpyc.com" target="_blank" rel="noreferrer">
            {t("setup.studioLink")}
          </a>
        )}
        {current === "watch" && (
          <div {...tourTarget("setup.ping")}>
            <button type="button" className="chip chip-accent" disabled={busy} onClick={() => void ping()}>
              {busy ? t("setup.pinging") : t("setup.ping")}
            </button>
          </div>
        )}
        {current === "nwc" && (
          <div className="flex flex-wrap gap-2">
            <Link to="/nwc" className="chip">
              {t("nav.nwc")}
            </Link>
          </div>
        )}
        {current === "pair" && (
          <form
            className="grid gap-3"
            onSubmit={(e) => {
              e.preventDefault();
              void pair();
            }}
          >
            <label className="grid gap-1 text-sm">
              {t("pairings.origin")}
              <input
                className="field"
                value={origin}
                onChange={(e) => setOrigin(e.target.value)}
                placeholder={t("pairings.originPlaceholder")}
                autoComplete="off"
                spellCheck={false}
              />
              <span className="text-xs text-[var(--tb-muted)]">{t("pairings.originHint")}</span>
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
            <label className="grid gap-1 text-sm">
              {t("pairings.wait")}
              <input
                className="field"
                type="number"
                min={10}
                max={600}
                value={waitSeconds}
                onChange={(e) => setWaitSeconds(Number(e.target.value))}
              />
            </label>
            <button type="submit" className="chip chip-accent w-fit" disabled={busy || !origin.trim() || !entryId}>
              <Link2 size={16} aria-hidden />
              {t("setup.pairSave")}
            </button>
            <Link to="/pairings" className="chip w-fit">
              {t("nav.pairings")}
            </Link>
          </form>
        )}
      </section>
      <div className="flex flex-wrap gap-2">
        <button type="button" className="chip" disabled={step === 0} onClick={() => setStep((n) => n - 1)}>
          {t("setup.back")}
        </button>
        <button
          type="button"
          className="chip chip-accent"
          disabled={step === STEPS.length - 1}
          onClick={() => setStep((n) => n + 1)}
        >
          {t("setup.next")}
        </button>
      </div>
      <p className="text-sm">{t("setup.zero")}</p>
      {message && <p className="text-sm text-[var(--tb-ok)]">{message}</p>}
      {error && <p className="text-sm text-[var(--tb-err-ink)]">{error}</p>}
    </div>
  );
}
