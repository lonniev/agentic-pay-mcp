import { useCallback, useEffect, useState } from "react";
import { formatDateTime } from "@tollbooth-dpyc/web";
import { PageControls, RefreshButton, tourTarget, useTimezone, useTour } from "@tollbooth-dpyc/web/react";
import { RowMenu } from "../components/RowMenu.tsx";
import { listNwcEntries, removeNwcEntry, renameNwcEntry, type NwcEntryRow } from "../lib/mcp.ts";
import { unixToIso } from "../lib/time.ts";
import { useT } from "../i18n/index.ts";

const PAGE = 20;

export default function NwcConnections() {
  useTour("nwc");
  const t = useT();
  const [, zone] = useTimezone();
  const [rows, setRows] = useState<NwcEntryRow[]>([]);
  const [total, setTotal] = useState(0);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [page, setPage] = useState(0);
  const [editing, setEditing] = useState<string | null>(null);
  const [draft, setDraft] = useState("");
  const [pendingRemove, setPendingRemove] = useState<NwcEntryRow | null>(null);

  const load = useCallback(async () => {
    setBusy(true);
    setError("");
    try {
      const listed = await listNwcEntries(PAGE, page * PAGE);
      if (!listed.rows.length && listed.total > 0 && page > 0) {
        setPage(page - 1);
        return;
      }
      setRows(listed.rows);
      setTotal(listed.total);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }, [page]);

  useEffect(() => {
    void load();
  }, [load]);

  async function saveRename(entry: NwcEntryRow) {
    setBusy(true);
    setError("");
    try {
      await renameNwcEntry(entry.id, draft);
      setEditing(null);
      await load();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function confirmRemove() {
    if (!pendingRemove) return;
    setBusy(true);
    setError("");
    try {
      await removeNwcEntry(pendingRemove.id);
      setPendingRemove(null);
      await load();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  function lastUsedLabel(stamp: number | null | undefined): string {
    if (!stamp) return t("pairings.neverUsed");
    return formatDateTime(unixToIso(stamp), zone, {
      year: "numeric",
      month: "2-digit",
      day: "2-digit",
      hour: "2-digit",
      minute: "2-digit",
    });
  }

  return (
    <div className="page grid gap-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold">{t("nwc.title")}</h1>
          <p className="mt-1 max-w-2xl text-sm text-[var(--tb-muted)]">{t("nwc.intro")}</p>
          <p className="mt-1 max-w-2xl text-sm">{t("nwc.addedInStudio")}</p>
        </div>
        <RefreshButton onRefresh={load} busy={busy} label={t("nwc.refresh")} classNames={{ root: "chip" }} />
      </div>
      {error && <p className="text-sm text-[var(--tb-err-ink)]">{error}</p>}
      {rows.length ? (
        <>
          <div className="grid gap-3" {...tourTarget("nwc.table")}>
            {rows.map((row) => (
              <article key={row.id} className="card grid gap-2 p-4 sm:grid-cols-[minmax(0,1fr)_auto] sm:items-start">
                <div className="min-w-0">
                  {editing === row.id ? (
                    <input
                      className="field"
                      value={draft}
                      onChange={(e) => setDraft(e.target.value)}
                      aria-label={t("nwc.renameLabel")}
                    />
                  ) : (
                    <div className="font-medium">{row.name}</div>
                  )}
                  <div className="mt-1 font-mono text-xs text-[var(--tb-muted)]">{row.id}</div>
                  <div className="mt-1 text-xs text-[var(--tb-muted)]">
                    {t("pairings.lastUsed")}: {lastUsedLabel(row.last_used)}
                  </div>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  {editing === row.id ? (
                    <>
                      <button type="button" className="chip chip-accent" disabled={busy} onClick={() => void saveRename(row)}>
                        {t("nwc.save")}
                      </button>
                      <button type="button" className="chip" disabled={busy} onClick={() => setEditing(null)}>
                        {t("nwc.cancel")}
                      </button>
                    </>
                  ) : (
                    <RowMenu
                      label={t("nwc.more")}
                      items={[
                        {
                          label: t("nwc.rename"),
                          onSelect: () => {
                            setEditing(row.id);
                            setDraft(row.name);
                          },
                        },
                        { label: t("nwc.remove"), onSelect: () => setPendingRemove(row), danger: true },
                      ]}
                    />
                  )}
                </div>
              </article>
            ))}
          </div>
          <PageControls
            page={page}
            pageSize={PAGE}
            total={total}
            onPage={setPage}
            hideSinglePage
            classNames={{
              root: "flex flex-wrap items-center justify-between gap-2 text-sm",
              chip: "chip",
              label: "text-[var(--tb-muted)]",
            }}
          />
        </>
      ) : (
        <div className="card grid gap-2 p-5">
          <h2 className="text-lg font-medium">{busy ? t("app.loading") : t("nwc.emptyTitle")}</h2>
          {!busy && <p className="text-sm text-[var(--tb-muted)]">{t("nwc.empty")}</p>}
        </div>
      )}
      {pendingRemove && (
        <div className="card grid gap-3 p-5" role="dialog" aria-labelledby="nwc-remove-title">
          <h2 id="nwc-remove-title" className="text-lg font-medium">
            {t("nwc.removeTitle")}
          </h2>
          <p className="text-sm leading-relaxed">{t("nwc.removeBody", { name: pendingRemove.name })}</p>
          <div className="flex flex-wrap gap-2">
            <button type="button" className="chip chip-accent" disabled={busy} onClick={() => void confirmRemove()}>
              {t("nwc.removeConfirm")}
            </button>
            <button type="button" className="chip" disabled={busy} onClick={() => setPendingRemove(null)}>
              {t("nwc.cancel")}
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
