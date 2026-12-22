import { describe, expect, it } from "vitest";
import { registerAgenticPay } from "../i18n/index.ts";
import { GLOSSARY_IDS, glossary, searchGlossary } from "./glossary.ts";
import { ALL_PATHS, PUBLIC_PATHS, SIGNED_IN_PATHS } from "./routes.ts";

await registerAgenticPay();

describe("glossary", () => {
  it("defines every term the terminology page lists", () => {
    const rows = glossary();
    expect(rows).toHaveLength(GLOSSARY_IDS.length);
    for (const row of rows) {
      expect(row.term.length).toBeGreaterThan(0);
      expect(row.said.length).toBeGreaterThan(0);
    }
  });

  it("finds the Watch app by name and ignores an empty search", () => {
    expect(searchGlossary("").length).toBe(GLOSSARY_IDS.length);
    const hits = searchGlossary("Watch app");
    expect(hits.some((row) => row.id === "watchApp")).toBe(true);
    expect(searchGlossary("no-such-term")).toEqual([]);
  });
});

describe("routes", () => {
  it("keeps public reading pages apart from signed-in payment pages", () => {
    expect(PUBLIC_PATHS).toContain("/");
    expect(PUBLIC_PATHS).toContain("/signin");
    expect(PUBLIC_PATHS).toContain("/guide");
    expect(PUBLIC_PATHS).toContain("/terminology");
    expect(PUBLIC_PATHS).toContain("/sources");
    expect(SIGNED_IN_PATHS).toContain("/pending");
    expect(SIGNED_IN_PATHS).toContain("/nwc");
    expect(SIGNED_IN_PATHS).toContain("/pairings");
    expect(SIGNED_IN_PATHS).toContain("/wallet");
    expect(SIGNED_IN_PATHS).toContain("/profile");
    expect(new Set(ALL_PATHS).size).toBe(ALL_PATHS.length);
  });
});
