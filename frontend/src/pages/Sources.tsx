/** Where the answers come from, so a visitor can check them. */

import { Link } from "react-router-dom";
import { tourTarget, useTour } from "@tollbooth-dpyc/web/react";
import { useT } from "../i18n/index.ts";

const SOURCES = [
  {
    key: "operator",
    href: "https://agentic-pay-mcp.fastmcp.app/mcp",
  },
  {
    key: "protocol",
    href: "https://github.com/lonniev/agentic-pay-mcp/blob/main/docs/payment-approval-protocol.md",
  },
  {
    key: "studio",
    href: "https://pricing.tollbooth-dpyc.com",
  },
  {
    key: "tollbooth",
    href: "https://tollbooth-dpyc.com",
  },
  {
    key: "catalog",
    href: "https://cafe.tollbooth-dpyc.com/collections/mcps",
  },
  {
    key: "source",
    href: "https://github.com/lonniev/agentic-pay-mcp",
  },
] as const;

export default function Sources() {
  useTour("sources");
  const t = useT();
  return (
    <div className="page grid max-w-3xl gap-4">
      <div>
        <h1 className="text-2xl font-semibold">{t("sources.title")}</h1>
        <p className="mt-1 text-sm leading-relaxed text-[var(--tb-muted)]">{t("sources.intro")}</p>
      </div>
      <ul className="grid gap-3" {...tourTarget("sources.list")}>
        {SOURCES.map((row) => (
          <li key={row.key} className="card p-4">
            <h2 className="font-medium">{t(`sources.${row.key}.name`)}</h2>
            <p className="mt-1 text-sm leading-relaxed text-[var(--tb-muted)]">{t(`sources.${row.key}.says`)}</p>
            <a className="chip mt-3" href={row.href} target="_blank" rel="noreferrer">
              {t("sources.open")}
            </a>
          </li>
        ))}
        <li className="card p-4">
          <h2 className="font-medium">{t("sources.watch.name")}</h2>
          <p className="mt-1 text-sm leading-relaxed text-[var(--tb-muted)]">{t("sources.watch.says")}</p>
        </li>
      </ul>
      <p className="text-sm">
        <Link to="/prices" className="underline">
          {t("sources.prices")}
        </Link>
      </p>
    </div>
  );
}
