import { render, screen } from "@testing-library/react";
import type { ReactNode } from "react";
import { describe, expect, it, vi } from "vitest";
import { registerAgenticPay } from "../i18n/index.ts";

const session = {
  signedIn: true,
  npub: "npub1test",
  signOut: vi.fn(),
};

vi.mock("@tollbooth-dpyc/web/react", async () => {
  const actual = await vi.importActual<typeof import("@tollbooth-dpyc/web/react")>("@tollbooth-dpyc/web/react");
  return {
    ...actual,
    AppShell: ({ children }: { children: (shell: unknown) => ReactNode }) => {
      const shell = { session, gate: null, status: null };
      return children(shell);
    },
    useAppShell: () => ({ session, gate: null, status: null }),
    useDebugLog: () => undefined,
  };
});

vi.mock("../lib/mcp.ts", () => ({
  listPairings: vi.fn().mockResolvedValue({ success: true, total: 0, limit: 20, offset: 0, rows: [] }),
  readNwcEntryChoices: vi.fn().mockResolvedValue([]),
  savePairing: vi.fn(),
  removePairing: vi.fn(),
  getPolicy: vi.fn().mockResolvedValue({
    success: true,
    max_sats_per_request: 100000,
    max_requests_per_hour: 30,
    paused: false,
  }),
  setPolicy: vi.fn(),
  setPairingPolicy: vi.fn(),
}));

vi.stubGlobal("__APP_VERSION__", "0.1.0");
vi.stubGlobal("__BUILD_COMMIT__", "test");
vi.stubGlobal("__BUILD_TIME__", "now");

await registerAgenticPay();

describe("policy route", () => {
  it("sends /policy to Pairings and keeps Default policy on that page", async () => {
    window.history.pushState({}, "", "/policy");
    const { default: App } = await import("../App.tsx");
    render(<App />);
    expect(await screen.findByRole("heading", { name: "Pairings" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Default policy" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Default policy/ })).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByRole("button", { name: "Save default policy" })).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Policy" })).not.toBeInTheDocument();
  });
});
