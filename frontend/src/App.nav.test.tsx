import { render, screen, within } from "@testing-library/react";
import type { ReactNode } from "react";
import { describe, expect, it, vi } from "vitest";
import { registerAgenticPay } from "./i18n/index.ts";

const session = {
  signedIn: false,
  npub: "",
  signOut: vi.fn(),
};

vi.mock("@tollbooth-dpyc/web/react", async () => {
  const actual = await vi.importActual<typeof import("@tollbooth-dpyc/web/react")>("@tollbooth-dpyc/web/react");
  return {
    ...actual,
    AppShell: ({
      children,
      signedOut,
    }: {
      children: (shell: unknown) => ReactNode;
      signedOut?: (shell: unknown) => ReactNode;
    }) => {
      const shell = { session, gate: null, status: null };
      return session.signedIn ? children(shell) : signedOut ? signedOut(shell) : children(shell);
    },
    useAppShell: () => ({ session, gate: null, status: null }),
    useDebugLog: () => undefined,
  };
});

vi.stubGlobal("__APP_VERSION__", "0.1.0");
vi.stubGlobal("__BUILD_COMMIT__", "test");
vi.stubGlobal("__BUILD_TIME__", "now");

await registerAgenticPay();

describe("navigation", () => {
  it("puts Guide and Terminology in the signed-out top nav and keeps Welcome as the landing page", async () => {
    session.signedIn = false;
    const { default: App } = await import("./App.tsx");
    render(<App />);
    const nav = screen.getByRole("navigation");
    expect(screen.getByRole("heading", { name: "Agentic Pay" })).toBeInTheDocument();
    expect(within(nav).getByRole("link", { name: "Guide" })).toHaveAttribute("href", "/guide");
    expect(within(nav).getByRole("link", { name: "Terminology" })).toHaveAttribute("href", "/terminology");
    expect(within(nav).getByRole("link", { name: "Sign in" })).toHaveAttribute("href", "/signin");
    expect(within(nav).queryByRole("link", { name: "Welcome" })).not.toBeInTheDocument();
  });

  it("puts payment pages on the left and setup pages on the right of the signed-in nav", async () => {
    session.signedIn = true;
    session.npub = "npub1test";
    vi.resetModules();
    await registerAgenticPay();
    const { default: App } = await import("./App.tsx");
    render(<App />);
    const nav = await screen.findByRole("navigation", { name: "Main" });
    expect(within(nav).getAllByRole("link").map((link) => link.getAttribute("href"))).toEqual([
      "/pairings",
      "/nwc",
      "/receipts",
      "/pending",
      "/guide",
      "/terminology",
      "/setup",
      "/wallet",
    ]);
    expect(within(nav).getByRole("link", { name: "Pending" })).toHaveAttribute("href", "/pending");
    expect(within(nav).getByRole("link", { name: "Setup" })).toHaveAttribute("href", "/setup");
    expect(within(nav).getByRole("link", { name: "NWC Connections" })).toHaveAttribute("href", "/nwc");
    expect(within(nav).getByRole("link", { name: "Pairings" })).toHaveAttribute("href", "/pairings");
    expect(within(nav).getByRole("link", { name: "Credits" })).toHaveAttribute("href", "/wallet");
    expect(within(nav).queryByRole("link", { name: "Wallet" })).not.toBeInTheDocument();
    expect(within(nav).queryByRole("link", { name: "Policy" })).not.toBeInTheDocument();
    expect(within(nav).getByRole("link", { name: "Guide" })).toHaveAttribute("href", "/guide");
    expect(within(nav).getByRole("link", { name: "Terminology" })).toHaveAttribute("href", "/terminology");
    expect(within(nav).queryByRole("link", { name: "Welcome" })).not.toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Welcome" })).not.toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Sources" })).toHaveAttribute("href", "/sources");
    expect(screen.getByRole("button", { name: "Account" })).toBeInTheDocument();
  });
});
