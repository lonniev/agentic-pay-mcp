import { QuoteScroller, LanguageChooser, ThemeToggle, useTour } from "@tollbooth-dpyc/web/react";
import { shuffledQuotes } from "../lib/quotes.ts";
import { useT } from "../i18n/index.ts";
import type { ReactNode } from "react";

export default function SignedOut({ gate }: { gate: ReactNode }) {
  const t = useT();
  useTour("signin");
  return (
    <div className="mx-auto flex w-full max-w-2xl flex-col gap-6 px-3 py-8 pb-20 sm:px-4">
      <header className="flex flex-col gap-3">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">{t("app.brand")}</h1>
          <p className="mt-1 text-sm text-[var(--tb-muted)]">{t("app.tagline")}</p>
        </div>
        <div className="flex flex-col gap-2">
          <LanguageChooser classNames={{ root: "flex flex-wrap gap-1.5", chip: "chip", active: "chip chip-on" }} />
          <ThemeToggle fallback="system" classNames={{ root: "flex flex-wrap gap-1.5", chip: "chip", active: "chip chip-on" }} />
        </div>
      </header>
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
      <div className="w-full min-w-0">{gate}</div>
    </div>
  );
}
