/** The front door: what Agentic Pay is, and where to read before signing in. */

import { Link } from "react-router-dom";
import { LanguageChooser, QuoteScroller, ThemeToggle, tourTarget, useTour } from "@tollbooth-dpyc/web/react";
import bridgeWide from "../assets/bridge-1264.webp";
import bridgeNarrow from "../assets/bridge-760.webp";
import { shuffledQuotes } from "../lib/quotes.ts";
import { useT } from "../i18n/index.ts";

export default function Welcome({ signedIn }: { signedIn?: boolean }) {
  useTour("welcome", { ready: !signedIn });
  const t = useT();
  return (
    <div className="page grid gap-5">
      <section className="hero hero-art card" {...tourTarget("welcome.door")}>
        <img
          className="hero-img"
          src={bridgeWide}
          srcSet={`${bridgeNarrow} 760w, ${bridgeWide} 1264w`}
          sizes="(max-width: 90rem) 100vw, 90rem"
          alt={t("welcome.artAlt")}
          width={1264}
          height={848}
          fetchPriority="high"
        />
        <div className="hero-words grid gap-3">
          <div>
            <h1 className="hero-title">{t("app.brand")}</h1>
            <p className="hero-tagline">{t("app.tagline")}</p>
            <p className="hero-lead">{t("welcome.lead")}</p>
          </div>
          <div className="flex flex-wrap gap-2">
            {!signedIn && (
              <Link to="/signin" className="chip chip-accent">
                {t("nav.signIn")}
              </Link>
            )}
            {signedIn && (
              <Link to="/pending" className="chip chip-accent">
                {t("nav.pending")}
              </Link>
            )}
            <Link to="/guide" className="chip">
              {t("nav.guide")}
            </Link>
            <Link to="/terminology" className="chip">
              {t("nav.terminology")}
            </Link>
            <Link to="/sources" className="chip">
              {t("nav.sources")}
            </Link>
          </div>
        </div>
      </section>
      {!signedIn && (
        <div className="flex flex-col gap-2">
          <LanguageChooser classNames={{ root: "flex flex-wrap gap-1.5", chip: "chip", active: "chip chip-on" }} />
          <ThemeToggle fallback="system" classNames={{ root: "flex flex-wrap gap-1.5", chip: "chip", active: "chip chip-on" }} />
        </div>
      )}
      <QuoteScroller
        quotes={shuffledQuotes(t)}
        heading={t("app.quotes")}
        intervalMs={7000}
        classNames={{
          root: "px-2 text-center",
          heading: "text-xs uppercase leading-snug tracking-[0.12em] text-[var(--tb-muted)] sm:tracking-[0.16em]",
          figure: "mx-auto flex min-h-[6.5rem] max-w-xl flex-col justify-center gap-2",
          text: "text-[15px] italic leading-relaxed",
          mark: "text-[var(--tb-accent)]",
          author: "text-[11px] uppercase tracking-[0.18em] text-[var(--tb-muted)]",
        }}
      />
      <section className="grid gap-3 md:grid-cols-2 lg:grid-cols-3" {...tourTarget("welcome.read")}>
        <article className="card p-4">
          <h2 className="font-medium">{t("welcome.card.ask.title")}</h2>
          <p className="mt-2 text-sm leading-relaxed text-[var(--tb-muted)]">{t("welcome.card.ask.says")}</p>
        </article>
        <article className="card p-4">
          <h2 className="font-medium">{t("welcome.card.approve.title")}</h2>
          <p className="mt-2 text-sm leading-relaxed text-[var(--tb-muted)]">{t("welcome.card.approve.says")}</p>
        </article>
        <article className="card p-4">
          <h2 className="font-medium">{t("welcome.card.pay.title")}</h2>
          <p className="mt-2 text-sm leading-relaxed text-[var(--tb-muted)]">{t("welcome.card.pay.says")}</p>
        </article>
      </section>
    </div>
  );
}
