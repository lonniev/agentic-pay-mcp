import { useCallback, useEffect, useRef, useState } from "react";
import { formatSats } from "@tollbooth-dpyc/web";
import { InvoiceQr, QuoteScroller, RefreshButton, tourTarget, useTour } from "@tollbooth-dpyc/web/react";
import {
  cancelRequest,
  checkPaymentStatus,
  listPendingRequests,
  submitManualPreimage,
  type PaymentRequestRow,
} from "../lib/mcp.ts";
import { invoicePayLink } from "../lib/invoice.ts";
import { shuffledPendingQuotes } from "../lib/quotes.ts";
import { formatCountdown, isPreimageHex, remainingSeconds } from "../lib/time.ts";
import { useT } from "../i18n/index.ts";

const QUOTE_CLASS = {
  root: "card px-4 py-5 text-center",
  heading: "text-xs uppercase leading-snug tracking-[0.12em] text-[var(--tb-muted)] sm:tracking-[0.16em]",
  figure: "mx-auto flex min-h-[6.5rem] max-w-xl flex-col justify-center gap-2",
  text: "text-[15px] italic leading-relaxed",
  mark: "text-[var(--tb-accent)]",
  author: "text-[11px] uppercase tracking-[0.18em] text-[var(--tb-muted)]",
};

export default function Pending() {
  useTour("pending");
  const t = useT();
  const [rows, setRows] = useState<PaymentRequestRow[]>([]);
  const [error, setError] = useState("");
  const [ready, setReady] = useState(false);
  const [now, setNow] = useState(() => Date.now());
  const inFlight = useRef<Promise<void> | null>(null);

  const load = useCallback(async () => {
    if (inFlight.current) return inFlight.current;
    const run = (async () => {
      try {
        const answer = await listPendingRequests();
        setRows(answer.rows);
        await Promise.all(answer.rows.map((row) => checkPaymentStatus(row.request_id).catch(() => undefined)));
        const again = await listPendingRequests();
        setRows(again.rows);
        setError("");
      } catch {
        setError(t("pending.loadError"));
      } finally {
        setReady(true);
      }
    })();
    inFlight.current = run;
    try {
      await run;
    } finally {
      if (inFlight.current === run) inFlight.current = null;
    }
  }, [t]);

  useEffect(() => {
    void load();
    const poll = window.setInterval(() => void load(), 8000);
    const tick = window.setInterval(() => setNow(Date.now()), 1000);
    return () => {
      window.clearInterval(poll);
      window.clearInterval(tick);
    };
  }, [load]);

  return (
    <div className="page grid gap-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold">{t("pending.title")}</h1>
          <p className="mt-1 max-w-2xl text-sm text-[var(--tb-muted)]">{t("pending.intro")}</p>
        </div>
        <RefreshButton onRefresh={load} label={t("pending.refresh")} classNames={{ root: "chip" }} />
      </div>
      {error && <p className="text-sm text-[var(--tb-err-ink)]" role="alert">{error}</p>}
      {!ready && !error && (
        <QuoteScroller
          quotes={shuffledPendingQuotes(t)}
          heading={t("pending.loading")}
          spinner
          intervalMs={7000}
          classNames={QUOTE_CLASS}
        />
      )}
      {ready && !rows.length && !error && <p className="muted text-sm">{t("pending.empty")}</p>}
      <div className="grid gap-4" {...tourTarget("pending.list")}>
        {rows.map((row) => (
          <PendingCard key={row.request_id} row={row} now={now} onChanged={load} />
        ))}
      </div>
    </div>
  );
}

function PendingCard({
  row,
  now,
  onChanged,
}: {
  row: PaymentRequestRow;
  now: number;
  onChanged: () => Promise<void>;
}) {
  const t = useT();
  const [preimage, setPreimage] = useState("");
  const [copied, setCopied] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const left = remainingSeconds(row.expires_at, now);
  const href = invoicePayLink(row.request_id, row.bolt11, row.amount_sats);

  async function copy() {
    await navigator.clipboard?.writeText(row.bolt11);
    setCopied(true);
    window.setTimeout(() => setCopied(false), 2000);
  }

  async function submit() {
    if (!isPreimageHex(preimage)) {
      setError(t("pending.preimage"));
      return;
    }
    setBusy(true);
    setError("");
    try {
      await submitManualPreimage(row.request_id, preimage.trim());
      await onChanged();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function cancel() {
    setBusy(true);
    setError("");
    try {
      await cancelRequest(row.request_id);
      await onChanged();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <article className="card grid gap-4 p-4 md:grid-cols-[minmax(0,1fr)_auto]">
      <div className="grid gap-2">
        <p className="text-2xl font-semibold tabular-nums">{t("pending.amount", { sats: formatSats(row.amount_sats) })}</p>
        <dl className="grid gap-1 text-sm">
          <Row label={t("pending.description")} value={row.description || t("pending.none")} />
          <Row label={t("pending.payee")} value={row.payee_pubkey || t("pending.none")} mono />
          <Row label={t("pending.origin")} value={row.origin_mcp || t("pending.none")} />
          <Row label={t("pending.note")} value={row.agent_note || t("pending.none")} />
        </dl>
        <p className="text-sm font-medium tabular-nums">
          {left > 0 ? t("pending.expires", { time: formatCountdown(left) }) : t("pending.expired")}
        </p>
        <div className="flex flex-wrap gap-2" {...tourTarget("pending.qr")}>
          {href && (
            <a href={href} className="chip chip-accent">
              {t("pending.openWallet")}
            </a>
          )}
          <button type="button" className="chip" onClick={() => void copy()}>
            {copied ? t("pending.copied") : t("pending.copyInvoice")}
          </button>
          <button type="button" className="chip" disabled={busy} onClick={() => void cancel()}>
            {t("pending.cancel")}
          </button>
        </div>
        <form
          className="grid gap-2"
          {...tourTarget("pending.preimage")}
          onSubmit={(e) => {
            e.preventDefault();
            void submit();
          }}
        >
          <label className="text-sm">
            {t("pending.preimage")}
            <input
              className="field mt-1 font-mono text-xs"
              value={preimage}
              onChange={(e) => setPreimage(e.target.value)}
              autoCapitalize="none"
              spellCheck={false}
            />
          </label>
          <button type="submit" className="chip chip-accent w-fit" disabled={busy}>
            {busy ? t("pending.working") : t("pending.submit")}
          </button>
        </form>
        {error && <p className="text-sm text-[var(--tb-err-ink)]">{error}</p>}
      </div>
      <div className="justify-self-center">
        <InvoiceQr bolt11={row.bolt11} size={200} />
      </div>
    </article>
  );
}

function Row({ label, value, mono }: { label: string; value: string; mono?: boolean }) {
  return (
    <div className="grid gap-0.5 sm:grid-cols-[8rem_minmax(0,1fr)]">
      <dt className="text-[var(--tb-muted)]">{label}</dt>
      <dd className={mono ? "break-all font-mono text-xs" : "break-words"}>{value}</dd>
    </div>
  );
}
