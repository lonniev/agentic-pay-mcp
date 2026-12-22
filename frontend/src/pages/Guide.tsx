/** How a patron prepares, tests tranche payment by hand, then sets up Agentic Pay. */

import { Link } from "react-router-dom";
import {
  BadgeCheck,
  BookOpen,
  Bot,
  CircleDollarSign,
  KeyRound,
  Landmark,
  Link2,
  Wallet,
} from "lucide-react";
import { tourTarget, useTour } from "@tollbooth-dpyc/web/react";
import { useT, type MessageKey } from "../i18n/index.ts";

const PREPARE = [
  { id: "wallet", icon: Wallet },
  { id: "npub", icon: KeyRound },
  { id: "mcps", icon: Landmark },
  { id: "invoice", icon: Bot },
  { id: "pay", icon: CircleDollarSign },
  { id: "balance", icon: BadgeCheck },
] as const;

const AGENT = [
  { id: "nwc", icon: Link2 },
  { id: "agentic", icon: BookOpen },
] as const;

export default function Guide() {
  useTour("guide");
  const t = useT();
  return (
    <div className="page grid max-w-3xl gap-5">
      <div>
        <h1 className="text-2xl font-semibold">{t("guide.title")}</h1>
        <p className="mt-1 text-sm leading-relaxed text-[var(--tb-muted)]">{t("guide.intro")}</p>
      </div>
      <section className="grid gap-3" {...tourTarget("guide.steps")}>
        <h2 className="text-lg font-medium">{t("guide.group.prepare")}</h2>
        <ol className="grid gap-3">
          {PREPARE.map((step, i) => (
            <GuideStep key={step.id} n={i + 1} id={step.id} Icon={step.icon} t={t} />
          ))}
        </ol>
      </section>
      <section className="grid gap-3">
        <h2 className="text-lg font-medium">{t("guide.group.agent")}</h2>
        <ol className="grid gap-3" start={7}>
          {AGENT.map((step, i) => (
            <GuideStep key={step.id} n={i + 7} id={step.id} Icon={step.icon} t={t} />
          ))}
        </ol>
      </section>
      <section className="card grid gap-2 p-5" {...tourTarget("guide.next")}>
        <h2 className="font-medium">{t("guide.next.title")}</h2>
        <p className="text-sm leading-relaxed">{t("guide.next.says")}</p>
        <div className="flex flex-wrap gap-2">
          <Link to="/setup" className="chip">
            {t("nav.setup")}
          </Link>
          <Link to="/nwc" className="chip">
            {t("nav.nwc")}
          </Link>
          <Link to="/pairings" className="chip">
            {t("nav.pairings")}
          </Link>
          <Link to="/terminology" className="chip">
            {t("nav.terminology")}
          </Link>
        </div>
      </section>
    </div>
  );
}

function GuideStep({
  n,
  id,
  Icon,
  t,
}: {
  n: number;
  id: string;
  Icon: typeof Wallet;
  t: ReturnType<typeof useT>;
}) {
  return (
    <li className="card grid grid-cols-[auto_auto_minmax(0,1fr)] items-start gap-x-3 gap-y-1 p-4">
      <span className="flex h-10 shrink-0 items-center text-lg font-semibold text-[var(--tb-accent)]">{n}</span>
      <span className="inline-flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-[var(--tb-surface-2)] text-[var(--tb-accent)]">
        <Icon size={20} aria-hidden />
      </span>
      <div className="min-w-0">
        <h3 className="flex min-h-10 items-center font-medium leading-snug">{t(`guide.step.${id}.title` as MessageKey)}</h3>
        <p className="mt-1 text-sm leading-relaxed text-[var(--tb-muted)]">{t(`guide.step.${id}.says` as MessageKey)}</p>
      </div>
    </li>
  );
}
