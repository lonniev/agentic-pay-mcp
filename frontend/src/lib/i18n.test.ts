import { describe, expect, it } from "vitest";
import { LANGUAGES, localeProblems, setLanguage, translate } from "@tollbooth-dpyc/web";
import english from "../i18n/en.ts";
import { registerAgenticPay, WORDS } from "../i18n/index.ts";
import { PAIRING_QUOTE_COUNT, PENDING_QUOTE_COUNT, QUOTE_COUNT } from "./quotes.ts";

describe("i18n parity", () => {
  for (const { code } of LANGUAGES.filter((l) => l.code !== "en")) {
    it(`${code}: every message is there, with English's {{places}} and <tags/>`, async () => {
      const locale = (await import(`../i18n/${code}.ts`)).default;
      expect(localeProblems(english, locale)).toEqual([]);
    });
  }

  it("no message keeps a single-brace {place} or a raw ${…}", () => {
    for (const [key, text] of Object.entries(english)) {
      expect(text, key).not.toMatch(/(^|[^{])\{\w+\}(?!\})|\$\{/);
    }
  });

  it("words are read through the package, in the chosen language", async () => {
    await registerAgenticPay();
    const key = "pending.title";
    expect(translate(key, undefined, WORDS)).toBe(english[key]);
    await setLanguage("fr");
    const fr = (await import("../i18n/fr.ts")).default as Record<string, string>;
    expect(translate(key, undefined, WORDS)).toBe(fr[key]);
    await setLanguage("en");
  });

  it("every quote has English text and author", () => {
    for (let i = 0; i < QUOTE_COUNT; i++) {
      expect(english[`quotes.${i}.text` as keyof typeof english]).toBeTruthy();
      expect(english[`quotes.${i}.author` as keyof typeof english]).toBeTruthy();
    }
  });

  it("pairing quotes are unattributed Austrian-style lines", () => {
    for (let i = 0; i < PAIRING_QUOTE_COUNT; i++) {
      expect(english[`pairingQuotes.${i}.text` as keyof typeof english]).toBeTruthy();
      expect(english[`pairingQuotes.${i}.author` as keyof typeof english]).toBe("Austrian proverb");
    }
  });

  it("pending quotes are attributed lines covering the five loading themes", () => {
    const authors = new Set<string>();
    for (let i = 0; i < PENDING_QUOTE_COUNT; i++) {
      const text = english[`pendingQuotes.${i}.text` as keyof typeof english];
      const author = english[`pendingQuotes.${i}.author` as keyof typeof english];
      expect(text).toBeTruthy();
      expect(author).toBeTruthy();
      expect(author).not.toBe("Austrian proverb");
      authors.add(author);
    }
    expect(authors.has("Ludwig von Mises")).toBe(true);
    expect(authors.has("Murray Rothbard")).toBe(true);
    expect(authors.has("Henry Hazlitt")).toBe(true);
    expect(authors.has("Cicero")).toBe(true);
    expect(authors.has("Confucius")).toBe(true);
    expect(authors.has("G. K. Chesterton")).toBe(true);
    expect(authors.has("Benjamin Franklin")).toBe(true);
    expect(authors.has("Aristotle")).toBe(true);
    expect(authors.has("Thomas Aquinas")).toBe(true);
    expect(authors.has("F. A. Hayek")).toBe(true);
  });
});
