import { describe, expect, it } from "vitest";
import { invoicePayLink } from "./invoice.ts";

describe("invoicePayLink", () => {
  it("builds a lightning: wallet link from a BOLT11", () => {
    expect(invoicePayLink("req", "lnbc10n1pxyz", 10)).toBe("lightning:lnbc10n1pxyz");
  });
  it("returns null when the invoice is not BOLT11", () => {
    expect(invoicePayLink("req", "javascript:alert(1)", 10)).toBeNull();
  });
});
