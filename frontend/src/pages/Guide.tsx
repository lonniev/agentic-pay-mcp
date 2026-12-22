/** How a payment request goes, from the agent's invoice to a receipt. */

import { Link } from "react-router-dom";
import { tourTarget, useTour } from "@tollbooth-dpyc/web/react";
import { useT } from "../i18n/index.ts";

const STEPS = ["ask", "decode", "approve", "settle", "receipt"] as const;

export default function Guide() {
  useTour("guide");
  const t = useT();
  return (
    <div className="page grid max-w-3xl gap-4">
      <div>
        <h1 className="text-2xl font-semibold">{t("guide.title")}</h1>
        <p className="mt-1 text-sm leading-relaxed text-[var(--tb-muted)]">{t("guide.intro")}</p>
      </div>
      <ol className="grid gap-3" {...tourTarget("guide.steps")}>
        {STEPS.map((step, i) => (
          <li key={step} className="card grid gap-1 p-4 sm:grid-cols-[2.5rem_minmax(0,1fr)] sm:gap-3">
            <span className="text-lg font-semibold text-[var(--tb-accent)]">{i + 1}</span>
            <div>
              <h2 className="font-medium">{t(`guide.step.${step}.title`)}</h2>
              <p className="mt-1 text-sm leading-relaxed text-[var(--tb-muted)]">{t(`guide.step.${step}.says`)}</p>
            </div>
          </li>
        ))}
      </ol>
      <section className="card grid gap-2 p-5" {...tourTarget("guide.next")}>
        <h2 className="font-medium">{t("guide.next.title")}</h2>
        <p className="text-sm leading-relaxed">{t("guide.next.says")}</p>
        <div className="flex flex-wrap gap-2">
          <Link to="/setup" className="chip">
            {t("nav.setup")}
          </Link>
          <Link to="/terminology" className="chip">
            {t("nav.terminology")}
          </Link>
          <Link to="/sources" className="chip">
            {t("nav.sources")}
          </Link>
          <Link to="/prices" className="chip">
            {t("nav.prices")}
          </Link>
        </div>
      </section>
    </div>
  );
}
