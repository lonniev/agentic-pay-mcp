/** Tours: the package sign-in and account tours, plus Agentic Pay tabs. */

import { accountTour, signInTour, type Tour, type TourStep } from "@tollbooth-dpyc/web";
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
    account: accountTour("account", [step(t, "account.tutorial", { side: "top" })]),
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
    policy: {
      page: "policy",
      steps: [step(t, "policy.caps"), step(t, "policy.pause", { side: "top" })],
    },
  };
}

export const TOUR_PAGES = ["signin", "account", "pending", "receipts", "setup", "policy"] as const;
