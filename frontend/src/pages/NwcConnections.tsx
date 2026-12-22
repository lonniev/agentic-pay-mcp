import { useCallback, useEffect, useState } from "react";
import { PageControls, RefreshButton, TableShell, tourTarget, useTour } from "@tollbooth-dpyc/web/react";
import { listNwcEntries, removeNwcEntry, renameNwcEntry, type NwcEntryRow } from "../lib/mcp.ts";
import { useT } from "../i18n/index.ts";

const PAGE = 20;

export default function NwcConnections() {
  useTour("nwc");
  const t = useT();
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
          <div {...tourTarget("nwc.table")}>
            <TableShell classNames={{ root: "overflow-x-auto", table: "w-full min-w-[36rem] text-left text-sm" }}>
              <thead>
                <tr>
                  <th className="py-2 pr-3 font-medium">{t("nwc.col.name")}</th>
                  <th className="py-2 pr-3 font-medium">{t("nwc.col.id")}</th>
                  <th className="py-2 font-medium">{t("nwc.col.actions")}</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--tb-line)]">
                {rows.map((row) => (
                  <tr key={row.id}>
                    <td className="py-2 pr-3">
                      {editing === row.id ? (
                        <input
                          className="field"
                          value={draft}
                          onChange={(e) => setDraft(e.target.value)}
                          aria-label={t("nwc.renameLabel")}
                        />
                      ) : (
                        row.name
                      )}
                    </td>
                    <td className="py-2 pr-3 font-mono text-xs">{row.id}</td>
                    <td className="py-2">
                      <div className="flex flex-wrap gap-2">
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
                          <>
                            <button
                              type="button"
                              className="chip"
                              disabled={busy}
                              onClick={() => {
                                setEditing(row.id);
                                setDraft(row.name);
                              }}
                            >
                              {t("nwc.rename")}
                            </button>
                            <button type="button" className="chip" disabled={busy} onClick={() => setPendingRemove(row)}>
                              {t("nwc.remove")}
                            </button>
                          </>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </TableShell>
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
        <p className="muted text-sm">{busy ? t("app.loading") : t("nwc.empty")}</p>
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
