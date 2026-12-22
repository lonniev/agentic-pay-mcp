/** The sign-in page: the package gate, and nothing else stacked on it. */

import type { ReactNode } from "react";
import { LanguageChooser, ThemeToggle, useTour } from "@tollbooth-dpyc/web/react";
import { useT } from "../i18n/index.ts";

export default function SignIn({ gate }: { gate: ReactNode }) {
  useTour("signin");
  const t = useT();
  return (
    <div className="page grid max-w-2xl gap-4">
      <div>
        <h1 className="text-2xl font-semibold">{t("signin.title")}</h1>
        <p className="mt-1 text-sm text-[var(--tb-muted)]">{t("signin.lead")}</p>
      </div>
      <div className="card p-5 sm:p-6">{gate}</div>
      <LanguageChooser classNames={{ root: "flex flex-wrap gap-1.5", chip: "chip", active: "chip chip-on" }} />
      <ThemeToggle fallback="system" classNames={{ root: "flex flex-wrap gap-1.5", chip: "chip", active: "chip chip-on" }} />
    </div>
  );
}
