/** The words Agentic Pay cannot avoid, and what they mean. */

import { tr, type MessageKey, type Translate } from "../i18n/index.ts";

export const GLOSSARY_GROUPS = ["identity", "payment", "service"] as const;
export type GlossaryGroup = (typeof GLOSSARY_GROUPS)[number];

export const GLOSSARY_IDS = [
  "npub",
  "nostr",
  "mcp",
  "dpyc",
  "apiSats",
  "bolt11",
  "lightning",
  "sats",
  "paymentHash",
  "preimage",
  "nwc",
  "nwcConnection",
  "connectionSecret",
  "isolatedSubWallet",
  "pairing",
  "approvalWait",
  "invoiceExpiry",
  "courier",
  "watchApp",
  "qr",
  "zeroCustody",
  "pending",
  "receipt",
  "policy",
  "pause",
  "ping",
] as const;

export type GlossaryId = (typeof GLOSSARY_IDS)[number];

const GROUP_OF: Record<GlossaryId, GlossaryGroup> = {
  npub: "identity",
  nostr: "identity",
  mcp: "identity",
  dpyc: "identity",
  apiSats: "identity",
  bolt11: "payment",
  lightning: "payment",
  sats: "payment",
  paymentHash: "payment",
  preimage: "payment",
  nwc: "payment",
  nwcConnection: "payment",
  connectionSecret: "payment",
  isolatedSubWallet: "payment",
  pairing: "service",
  approvalWait: "service",
  invoiceExpiry: "payment",
  courier: "payment",
  watchApp: "payment",
  qr: "payment",
  zeroCustody: "service",
  pending: "service",
  receipt: "service",
  policy: "service",
  pause: "service",
  ping: "service",
};

export interface GlossaryEntry {
  id: GlossaryId;
  group: GlossaryGroup;
  term: string;
  said: string;
}

export function glossary(t: Translate = tr): GlossaryEntry[] {
  return GLOSSARY_IDS.map((id) => ({
    id,
    group: GROUP_OF[id],
    term: t(`glossary.${id}.term` as MessageKey),
    said: t(`glossary.${id}.said` as MessageKey),
  }));
}

export function searchGlossary(query: string, t: Translate = tr): GlossaryEntry[] {
  const q = query.trim().toLowerCase();
  const rows = glossary(t);
  if (!q) return rows;
  return rows.filter((row) => `${row.term} ${row.said}`.toLowerCase().includes(q));
}
