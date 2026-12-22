import { describe, expect, it } from "vitest";
import { formatCountdown, isPreimageHex, remainingSeconds, unixToIso } from "./time.ts";

describe("countdown", () => {
  it("formats minutes and seconds", () => {
    expect(formatCountdown(75)).toBe("1:15");
  });
  it("formats hours", () => {
    expect(formatCountdown(3661)).toBe("1:01:01");
  });
  it("never goes negative", () => {
    expect(remainingSeconds(10, 20_000)).toBe(0);
  });
});

describe("preimage", () => {
  it("accepts 64 hex characters", () => {
    expect(isPreimageHex("a".repeat(64))).toBe(true);
  });
  it("rejects short or non-hex values", () => {
    expect(isPreimageHex("abc")).toBe(false);
    expect(isPreimageHex("g".repeat(64))).toBe(false);
  });
});

describe("unixToIso", () => {
  it("writes a UTC stamp", () => {
    expect(unixToIso(0)).toBe("");
    expect(unixToIso(1_700_000_000)).toBe("2023-11-14T22:13:20.000Z");
  });
});
