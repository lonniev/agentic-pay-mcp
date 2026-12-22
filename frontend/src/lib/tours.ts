/** Tours: the package sign-in, wallet and account tours, plus Agentic Pay pages. */

import { accountTour, signInTour, walletTour, type Tour, type TourStep } from "@tollbooth-dpyc/web";
import { tr, type MessageKey, type Translate } from "../i18n/index.ts";

function step(t: Translate, target: string, extra: Partial<TourStep> = {}): TourStep {
  return {
    target,
    title: t(`tour.${target}.title` as MessageKey),
    says: t(`tour.${target}.says` as MessageKey),
    ...extra,
  };
}

export function tours(t: Translate = tr): Record<string, Tour> {
  return {
    signin: signInTour("signin"),
    wallet: walletTour("wallet"),
    account: accountTour("account", [step(t, "account.tutorial", { side: "top" })]),
    welcome: {
      page: "welcome",
      steps: [step(t, "welcome.door"), step(t, "welcome.read", { side: "top" })],
    },
    guide: {
      page: "guide",
      steps: [step(t, "guide.steps"), step(t, "guide.next", { side: "top" })],
    },
    terminology: {
      page: "terminology",
      steps: [step(t, "terminology.search")],
    },
    sources: {
      page: "sources",
      steps: [step(t, "sources.list")],
    },
    pending: {
      page: "pending",
      steps: [
        step(t, "pending.list"),
        step(t, "pending.qr", { side: "top" }),
        step(t, "pending.preimage", { side: "top" }),
      ],
    },
    receipts: {
      page: "receipts",
      steps: [step(t, "receipts.filter"), step(t, "receipts.table", { side: "top" })],
    },
    setup: {
      page: "setup",
      steps: [step(t, "setup.guide"), step(t, "setup.ping", { side: "top" })],
    },
    nwc: {
      page: "nwc",
      steps: [step(t, "nwc.table", { side: "top" })],
    },
    pairings: {
      page: "pairings",
      steps: [step(t, "pairings.form"), step(t, "pairings.table", { side: "top" })],
    },
    policy: {
      page: "policy",
      steps: [step(t, "policy.caps"), step(t, "policy.pause", { side: "top" })],
    },
  };
}

export const TOUR_PAGES = [
  "signin",
  "wallet",
  "account",
  "welcome",
  "guide",
  "terminology",
  "sources",
  "pending",
  "receipts",
  "setup",
  "nwc",
  "pairings",
  "policy",
] as const;
