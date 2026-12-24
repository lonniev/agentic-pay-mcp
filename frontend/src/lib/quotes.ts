/** Curated self-custody, sound-money and human-in-the-loop quotes. */

import { loadQuotes, shuffle, type Quote } from "@tollbooth-dpyc/web";
import { tr, type MessageKey, type Translate } from "../i18n/index.ts";

export const QUOTE_COUNT = 12;
export const PAIRING_QUOTE_COUNT = 8;
export const PENDING_QUOTE_COUNT = 12;

export const QUOTES_SOURCE =
  "https://raw.githubusercontent.com/lonniev/dpyc-community/main/quotes.json";

export function quotes(t: Translate = tr): Quote[] {
  return Array.from({ length: QUOTE_COUNT }, (_, i) => ({
    text: t(`quotes.${i}.text` as MessageKey),
    author: t(`quotes.${i}.author` as MessageKey),
  }));
}

/** Shuffle once per page load so the scroller's first line is not always the same. */
export function shuffledQuotes(t: Translate = tr): Quote[] {
  return shuffle(quotes(t));
}

export async function quotesWithRemote(t: Translate = tr): Promise<Quote[]> {
  return loadQuotes(QUOTES_SOURCE, shuffledQuotes(t));
}

/** Unattributed Austrian-style lines about benefactors, stewardship and empowerment. */
export function pairingQuotes(t: Translate = tr): Quote[] {
  return Array.from({ length: PAIRING_QUOTE_COUNT }, (_, i) => ({
    text: t(`pairingQuotes.${i}.text` as MessageKey),
    author: t(`pairingQuotes.${i}.author` as MessageKey),
  }));
}

export function shuffledPairingQuotes(t: Translate = tr): Quote[] {
  return shuffle(pairingQuotes(t));
}

/** Attributed lines on praxeology, trust, responsibility, thrift and governance. */
export function pendingQuotes(t: Translate = tr): Quote[] {
  return Array.from({ length: PENDING_QUOTE_COUNT }, (_, i) => ({
    text: t(`pendingQuotes.${i}.text` as MessageKey),
    author: t(`pendingQuotes.${i}.author` as MessageKey),
  }));
}

export function shuffledPendingQuotes(t: Translate = tr): Quote[] {
  return shuffle(pendingQuotes(t));
}
