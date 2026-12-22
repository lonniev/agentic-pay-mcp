import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import type { ReactNode } from "react";
import { describe, expect, it } from "vitest";
import { TourProvider } from "@tollbooth-dpyc/web/react";
import { registerAgenticPay } from "../i18n/index.ts";
import { tours } from "../lib/tours.ts";
import Welcome from "./Welcome.tsx";
import Guide from "./Guide.tsx";
import Terminology from "./Terminology.tsx";
import Sources from "./Sources.tsx";

await registerAgenticPay();

function show(node: ReactNode) {
  return render(
    <MemoryRouter>
      <TourProvider tours={tours()}>{node}</TourProvider>
    </MemoryRouter>,
  );
}

describe("public pages", () => {
  it("welcomes a visitor without stacking the sign-in gate on the same view", () => {
    show(<Welcome />);
    expect(screen.getByRole("heading", { name: "Agentic Pay" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Sign in" })).toHaveAttribute("href", "/signin");
    expect(screen.getByRole("link", { name: "Guide" })).toHaveAttribute("href", "/guide");
    expect(screen.queryByText(/Sign in to Agentic Pay/i)).not.toBeInTheDocument();
  });

  it("explains approval in the Pricing Studio Watch app", () => {
    show(<Guide />);
    expect(screen.getByRole("heading", { name: "Guide" })).toBeInTheDocument();
    expect(screen.getByText(/Pricing Studio Watch app shows the decoded request/i)).toBeInTheDocument();
    expect(screen.queryByText(/Pricing Studio on iPad/i)).not.toBeInTheDocument();
  });

  it("lists terminology and sources as their own pages", () => {
    const { unmount } = show(<Terminology />);
    expect(screen.getByRole("heading", { name: "Terminology" })).toBeInTheDocument();
    expect(screen.getByText("Pricing Studio Watch app")).toBeInTheDocument();
    unmount();
    show(<Sources />);
    expect(screen.getByRole("heading", { name: "Sources" })).toBeInTheDocument();
    expect(screen.getByText(/PricingStudio Watch is an application that people may use to conveniently approve npub grants and agent's wallet payments/i)).toBeInTheDocument();
    expect(screen.queryByText(/Pricing Studio on iPad/i)).not.toBeInTheDocument();
  });
});
