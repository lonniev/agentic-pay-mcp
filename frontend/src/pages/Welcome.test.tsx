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
    const art = screen.getByRole("img", {
      name: "Three men on an old stone bridge above an Austrian lakeside village, with snowy mountains behind them.",
    });
    expect(art).toHaveAttribute("width", "1264");
    expect(art).toHaveAttribute("height", "848");
    expect(art.getAttribute("srcset") ?? "").toContain("760w");
    expect(art.getAttribute("srcset") ?? "").toContain("1264w");
    expect(screen.getByRole("link", { name: "Sign in" })).toHaveAttribute("href", "/signin");
    expect(screen.getByRole("link", { name: "Guide" })).toHaveAttribute("href", "/guide");
    expect(screen.queryByText(/Sign in to Agentic Pay/i)).not.toBeInTheDocument();
  });

  it("starts with the person's hand work and keeps the eight steps in order", () => {
    show(<Guide />);
    expect(screen.getByRole("heading", { name: "Guide" })).toBeInTheDocument();
    const titles = [
      "Get an isolated sub-wallet for your agent",
      "Get a Nostr npub for yourself",
      "Choose one or more Tollbooth DPYC MCPs",
      "Test that your agent can request an L402 top-up invoice",
      "Fund the agent's wallet and pay the invoice by hand",
      "Confirm that your tranche balance increased",
      "Configure your Tollbooth patron with NWC",
      "Configure Agentic Pay for your agent's payment of invoices",
    ];
    const headings = screen.getAllByRole("heading", { level: 3 }).map((node) => node.textContent);
    expect(headings).toEqual(titles);
    expect(screen.getByText("Prepare and test paying for tranches by hand")).toBeInTheDocument();
    expect(screen.getByText("Set up payment by your agent")).toBeInTheDocument();
    const firstCard = screen.getByRole("heading", { level: 3, name: titles[0] }).closest("li");
    expect(firstCard?.className).toContain("grid-cols-[auto_auto_minmax(0,1fr)]");
    expect(firstCard?.className).not.toContain("sm:grid-cols-");
    expect(screen.getAllByText(/Pricing Studio on iPhone or iPad/).length).toBeGreaterThan(0);
    expect(screen.queryByText(/Pricing Studio on iPad approves/i)).not.toBeInTheDocument();
  });

  it("lists terminology and sources as their own pages", () => {
    const { unmount } = show(<Terminology />);
    expect(screen.getByRole("heading", { name: "Terminology" })).toBeInTheDocument();
    expect(screen.getByText("Pricing Studio Watch app")).toBeInTheDocument();
    expect(screen.getByText("Connection secret")).toBeInTheDocument();
    expect(screen.getByText("Isolated sub-wallet")).toBeInTheDocument();
    unmount();
    show(<Sources />);
    expect(screen.getByRole("heading", { name: "Sources" })).toBeInTheDocument();
    expect(screen.getByText(/PricingStudio Watch is an application that people may use to conveniently approve npub grants and agent's wallet payments/i)).toBeInTheDocument();
    expect(screen.queryByText(/Pricing Studio on iPad/i)).not.toBeInTheDocument();
  });
});
