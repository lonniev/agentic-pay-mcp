/** The words this desk uses, in one place a visitor can search. */

import { useMemo, useState } from "react";
import { tourTarget, useTour } from "@tollbooth-dpyc/web/react";
import { GLOSSARY_GROUPS, glossary, searchGlossary } from "../lib/glossary.ts";
import { useT, type MessageKey } from "../i18n/index.ts";

export default function Terminology() {
  useTour("terminology");
  const t = useT();
  const [q, setQ] = useState("");
  const hits = useMemo(() => searchGlossary(q, t), [q, t]);
  const searching = q.trim().length > 0;
  const all = glossary(t);

  return (
    <div className="page grid gap-4">
      <div>
        <h1 className="text-2xl font-semibold">{t("terminology.title")}</h1>
        <p className="mt-1 max-w-2xl text-sm leading-relaxed text-[var(--tb-muted)]">{t("terminology.intro")}</p>
      </div>
      <label className="grid gap-1 text-sm" {...tourTarget("terminology.search")}>
        {t("terminology.search")}
        <input
          className="field"
          value={q}
          onChange={(e) => setQ(e.target.value)}
          placeholder={t("terminology.placeholder")}
        />
      </label>
      {searching && (
        <p className="text-sm text-[var(--tb-muted)]">
          {hits.length ? t("terminology.hits", { n: hits.length, total: all.length }) : t("terminology.nothing")}
        </p>
      )}
      {searching ? (
        <dl className="grid items-start gap-3 md:grid-cols-2 xl:grid-cols-3">
          {hits.map((row) => (
            <Definition key={row.id} term={row.term} said={row.said} />
          ))}
        </dl>
      ) : (
        GLOSSARY_GROUPS.map((group) => (
          <section key={group} className="grid gap-3">
            <h2 className="text-lg font-medium">{t(`terminology.group.${group}` as MessageKey)}</h2>
            <dl className="grid items-start gap-3 md:grid-cols-2 xl:grid-cols-3">
              {all
                .filter((row) => row.group === group)
                .map((row) => (
                  <Definition key={row.id} term={row.term} said={row.said} />
                ))}
            </dl>
          </section>
        ))
      )}
    </div>
  );
}

function Definition({ term, said }: { term: string; said: string }) {
  return (
    <div className="card p-4">
      <dt className="font-medium">{term}</dt>
      <dd className="mt-1 text-sm leading-relaxed text-[var(--tb-muted)]">{said}</dd>
    </div>
  );
}
