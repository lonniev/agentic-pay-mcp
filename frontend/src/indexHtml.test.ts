import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";

const html = readFileSync(resolve(__dirname, "../index.html"), "utf8");

describe("index.html social cards", () => {
  it("publishes a 1200×630 Open Graph image and a large Twitter card", () => {
    expect(html).toContain('property="og:type" content="website"');
    expect(html).toContain('property="og:site_name" content="Agentic Pay"');
    expect(html).toContain('property="og:title" content="Agentic Pay"');
    expect(html).toContain('property="og:url" content="https://agentic-pay.tollbooth-dpyc.com"');
    expect(html).toContain('property="og:image" content="https://agentic-pay.tollbooth-dpyc.com/og-agentic-pay.jpg"');
    expect(html).toContain('property="og:image:width" content="1200"');
    expect(html).toContain('property="og:image:height" content="630"');
    expect(html).toContain("Three men on an old stone bridge above an Austrian lakeside village");
    expect(html).toContain('name="twitter:card" content="summary_large_image"');
    expect(html).toContain('name="twitter:image" content="https://agentic-pay.tollbooth-dpyc.com/og-agentic-pay.jpg"');
  });
});
