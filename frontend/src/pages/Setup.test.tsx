import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { TourProvider } from "@tollbooth-dpyc/web/react";
import { registerAgenticPay } from "../i18n/index.ts";
import Setup from "./Setup.tsx";
import { tours } from "../lib/tours.ts";

vi.mock("../lib/mcp.ts", () => ({
  testWatchPing: vi.fn(),
}));

await registerAgenticPay();

describe("Setup", () => {
  it("explains zero-custody setup and offers a Pricing Studio Watch app ping", () => {
    render(
      <TourProvider tours={tours()}>
        <Setup />
      </TourProvider>,
    );
    expect(screen.getByRole("heading", { name: "Setup" })).toBeInTheDocument();
    expect(screen.getByText(/never stores a wallet secret/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Test the Pricing Studio Watch app ping" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "2. Pricing Studio on iPhone & Apple Watch" })).toBeInTheDocument();
  });
});
