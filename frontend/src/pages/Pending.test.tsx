import { act, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { TourProvider } from "@tollbooth-dpyc/web/react";
import { registerAgenticPay } from "../i18n/index.ts";
import { pendingQuotes } from "../lib/quotes.ts";
import { tours } from "../lib/tours.ts";
import Pending from "./Pending.tsx";

vi.mock("../lib/mcp.ts", () => ({
  listPendingRequests: vi.fn(),
  checkPaymentStatus: vi.fn(),
  cancelRequest: vi.fn(),
  submitManualPreimage: vi.fn(),
}));

import { checkPaymentStatus, listPendingRequests } from "../lib/mcp.ts";

const listed = vi.mocked(listPendingRequests);
const checked = vi.mocked(checkPaymentStatus);

await registerAgenticPay();

function show() {
  return render(
    <TourProvider tours={tours()}>
      <Pending />
    </TourProvider>,
  );
}

function deferred<T>() {
  let resolve!: (value: T) => void;
  let reject!: (reason?: unknown) => void;
  const promise = new Promise<T>((res, rej) => {
    resolve = res;
    reject = rej;
  });
  return { promise, resolve, reject };
}

const empty = { success: true, rows: [], total: 0 };
const loadError = "Agentic Pay couldn't load your pending payment requests. Press Refresh to try again.";
const emptyCopy = "No invoices are waiting. When an agent requests payment, it appears here.";

describe("Pending", () => {
  beforeEach(() => {
    listed.mockReset();
    checked.mockReset();
    checked.mockResolvedValue({ success: true, request_id: "r1", status: "pending" });
    vi.useFakeTimers();
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  it("shows a quote scroller while pending requests load, then the loaded state", async () => {
    const first = deferred<typeof empty>();
    listed.mockReturnValue(first.promise);
    show();
    expect(screen.getByText("Reading pending requests")).toBeInTheDocument();
    expect(screen.queryByText("Loading…")).not.toBeInTheDocument();
    const quotes = pendingQuotes();
    const live = document.querySelector('[aria-live="polite"]');
    expect(live).toBeTruthy();
    expect(
      quotes.some(
        (quote) =>
          Boolean(live?.textContent?.includes(quote.text)) &&
          screen.queryAllByText(quote.text).length > 0,
      ),
    ).toBe(true);
    expect(screen.queryByText("Austrian proverb")).not.toBeInTheDocument();
    expect(screen.queryByText(emptyCopy)).not.toBeInTheDocument();

    await act(async () => {
      first.resolve(empty);
      await first.promise;
    });
    expect(screen.queryByText("Reading pending requests")).not.toBeInTheDocument();
    expect(screen.getByText(emptyCopy)).toBeInTheDocument();
  });

  it("keeps the empty sentence on screen while a background poll is in flight", async () => {
    listed.mockResolvedValue(empty);
    show();
    await act(async () => {
      await Promise.resolve();
    });
    expect(screen.getByText(emptyCopy)).toBeInTheDocument();

    const next = deferred<typeof empty>();
    listed.mockReturnValueOnce(next.promise);
    await act(async () => {
      vi.advanceTimersByTime(8000);
    });
    expect(screen.getByText(emptyCopy)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Refresh pending requests" })).not.toHaveAttribute("aria-busy", "true");

    await act(async () => {
      next.resolve(empty);
      await next.promise;
    });
    expect(screen.getByText(emptyCopy)).toBeInTheDocument();
  });

  it("does not start a second poll while the previous list request is still running", async () => {
    const first = deferred<typeof empty>();
    listed.mockReturnValue(first.promise);
    show();
    await act(async () => {
      vi.advanceTimersByTime(8000);
      vi.advanceTimersByTime(8000);
    });
    expect(listed).toHaveBeenCalledTimes(1);
    await act(async () => {
      first.resolve(empty);
      await first.promise;
    });
  });

  it("shows a patron-facing error and hides the empty sentence when the list fails", async () => {
    listed.mockRejectedValue(new Error("Tool execution failed. Check operator logs."));
    show();
    await act(async () => {
      await Promise.resolve();
    });
    expect(screen.getByRole("alert")).toHaveTextContent(loadError);
    expect(screen.queryByText(emptyCopy)).not.toBeInTheDocument();
    expect(screen.queryByText("Tool execution failed. Check operator logs.")).not.toBeInTheDocument();
  });

  it("leaves a load error on screen during the next background poll", async () => {
    listed.mockRejectedValueOnce(new Error("Tool execution failed. Check operator logs."));
    show();
    await act(async () => {
      await Promise.resolve();
    });
    expect(screen.getByRole("alert")).toHaveTextContent(loadError);

    const next = deferred<typeof empty>();
    listed.mockReturnValueOnce(next.promise);
    await act(async () => {
      vi.advanceTimersByTime(8000);
    });
    expect(screen.getByRole("alert")).toHaveTextContent(loadError);
    expect(screen.queryByText(emptyCopy)).not.toBeInTheDocument();

    listed.mockResolvedValue(empty);
    await act(async () => {
      next.resolve(empty);
      await next.promise;
    });
  });

  it("marks the refresh button busy only for a refresh the patron starts", async () => {
    listed.mockResolvedValue(empty);
    show();
    await act(async () => {
      await Promise.resolve();
    });

    const manual = deferred<typeof empty>();
    listed.mockReturnValueOnce(manual.promise);
    await act(async () => {
      screen.getByRole("button", { name: "Refresh pending requests" }).click();
    });
    expect(screen.getByRole("button", { name: "Refresh pending requests" })).toHaveAttribute("aria-busy", "true");
    expect(screen.getByText(emptyCopy)).toBeInTheDocument();

    await act(async () => {
      manual.resolve(empty);
      await manual.promise;
    });
    expect(screen.getByRole("button", { name: "Refresh pending requests" })).not.toHaveAttribute("aria-busy", "true");
  });
});
