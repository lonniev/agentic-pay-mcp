import { useState } from "react";
import { tourTarget, useTour } from "@tollbooth-dpyc/web/react";
import { testWatchPing } from "../lib/mcp.ts";
import { useT } from "../i18n/index.ts";

export default function Setup() {
  useTour("setup");
  const t = useT();
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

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

  return (
    <div className="page grid max-w-3xl gap-4">
      <h1 className="text-2xl font-semibold">{t("setup.title")}</h1>
      <p className="text-sm text-[var(--tb-muted)]">{t("setup.intro")}</p>
      <div className="grid gap-3" {...tourTarget("setup.guide")}>
        <section className="card p-5">
          <h2 className="text-lg font-medium">{t("setup.studio.title")}</h2>
          <p className="mt-2 text-sm leading-relaxed">{t("setup.studio.body")}</p>
          <a className="chip mt-3" href="https://pricing.tollbooth-dpyc.com" target="_blank" rel="noreferrer">
            {t("setup.studioLink")}
          </a>
        </section>
        <section className="card p-5">
          <h2 className="text-lg font-medium">{t("setup.watch.title")}</h2>
          <p className="mt-2 text-sm leading-relaxed">{t("setup.watch.body")}</p>
        </section>
        <section className="card p-5">
          <h2 className="text-lg font-medium">{t("setup.nwc.title")}</h2>
          <p className="mt-2 text-sm leading-relaxed">{t("setup.nwc.body")}</p>
        </section>
      </div>
      <p className="text-sm">{t("setup.zero")}</p>
      <div {...tourTarget("setup.ping")}>
        <button type="button" className="chip chip-accent" disabled={busy} onClick={() => void ping()}>
          {busy ? t("setup.pinging") : t("setup.ping")}
        </button>
      </div>
      {message && <p className="text-sm text-[var(--tb-ok)]">{message}</p>}
      {error && <p className="text-sm text-[var(--tb-err-ink)]">{error}</p>}
    </div>
  );
}
