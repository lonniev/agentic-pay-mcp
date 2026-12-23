import { describe, expect, it } from "vitest";
import { dateEndUnix, dateStartUnix, formatPolicySummary, formatSatsPreset } from "./policy.ts";

describe("policy helpers", () => {
  it("formats preset chips and the compact policy summary", () => {
    expect(formatSatsPreset(1000)).toBe("1k");
    expect(formatSatsPreset(10_000)).toBe("10k");
    expect(formatSatsPreset(100_000)).toBe("100k");
    expect(formatPolicySummary(100_000, 30, 120)).toBe("≤ 100,000 sats/req · 30/hr · 120s");
  });

  it("turns a date input into inclusive unix bounds", () => {
    expect(dateStartUnix("2026-01-02")).toBe(Date.parse("2026-01-02T00:00:00.000Z") / 1000);
    expect(dateEndUnix("2026-01-02")).toBe(Math.floor(Date.parse("2026-01-02T23:59:59.999Z") / 1000));
    expect(dateStartUnix("")).toBeUndefined();
  });
});
