/**
 * Agentic Pay domain tools, called through @tollbooth-dpyc/web.
 * Short names: the package prefixes `agentic_pay_`.
 */

import { callTool, redact } from "@tollbooth-dpyc/web";

export type RequestStatus = "pending" | "paid" | "denied" | "expired" | "failed" | "cancelled";

export interface PaymentRequestRow {
  request_id: string;
  patron_npub?: string;
  payment_hash: string;
  bolt11: string;
  amount_sats: number;
  description: string;
  payee_pubkey: string;
  expires_at: number;
  origin_mcp: string;
  agent_note: string;
  status: RequestStatus | string;
  dry_run?: boolean;
  created_at: number;
  updated_at?: number;
  error?: string;
  preimage?: string;
  paid_at?: number;
  receipt_id?: string;
}

export interface ListPendingResult {
  success: boolean;
  rows: PaymentRequestRow[];
  total: number;
  error?: string;
}

export interface ListReceiptsResult {
  success: boolean;
  total: number;
  limit: number;
  offset: number;
  rows: PaymentRequestRow[];
  error?: string;
}

export interface PolicyResult {
  success: boolean;
  patron_npub?: string;
  max_sats_per_request: number;
  max_requests_per_hour: number;
  paused: boolean;
  updated_at?: number;
  error?: string;
}

export interface StatusResult {
  success: boolean;
  request_id: string;
  status: string;
  bolt11?: string;
  payment_hash?: string;
  amount_sats?: number;
  description?: string;
  payee_pubkey?: string;
  expires_at?: number;
  dry_run?: boolean;
  error?: string;
  preimage?: string;
  paid_at?: number;
  receipt_id?: string;
}

export interface PingResult {
  success: boolean;
  request_id: string;
  status: string;
  dry_run: boolean;
  expires_at: number;
  error?: string;
}

function refuse<T extends { success?: boolean; error?: string }>(answer: T, tool: string): T {
  if (answer.success === false) throw new Error(redact(answer.error ?? `${tool} refused`));
  return answer;
}

export async function listPendingRequests(): Promise<ListPendingResult> {
  return refuse(await callTool<ListPendingResult>("list_pending_requests"), "list_pending_requests");
}

export interface ListReceiptsArgs {
  limit?: number;
  offset?: number;
  status?: string;
  origin_mcp?: string;
  search?: string;
  created_from?: number;
  created_to?: number;
  sort?: string;
  direction?: string;
}

export async function listReceipts(
  limitOrArgs: number | ListReceiptsArgs = 20,
  offset = 0,
  status?: string,
): Promise<ListReceiptsResult> {
  const args: Record<string, unknown> =
    typeof limitOrArgs === "number"
      ? { limit: limitOrArgs, offset }
      : { limit: limitOrArgs.limit ?? 20, offset: limitOrArgs.offset ?? 0 };
  const extra = typeof limitOrArgs === "number" ? { status } : limitOrArgs;
  if (extra.status) args.status = extra.status;
  if (typeof limitOrArgs !== "number") {
    if (limitOrArgs.origin_mcp) args.origin_mcp = limitOrArgs.origin_mcp;
    if (limitOrArgs.search) args.search = limitOrArgs.search;
    if (limitOrArgs.created_from !== undefined) args.created_from = limitOrArgs.created_from;
    if (limitOrArgs.created_to !== undefined) args.created_to = limitOrArgs.created_to;
    if (limitOrArgs.sort) args.sort = limitOrArgs.sort;
    if (limitOrArgs.direction) args.direction = limitOrArgs.direction;
  }
  return refuse(await callTool<ListReceiptsResult>("list_receipts", args), "list_receipts");
}

export async function submitManualPreimage(requestId: string, preimage: string): Promise<StatusResult> {
  return refuse(
    await callTool<StatusResult>("submit_manual_preimage", { request_id: requestId, preimage }),
    "submit_manual_preimage",
  );
}

export async function cancelRequest(requestId: string): Promise<StatusResult> {
  return refuse(await callTool<StatusResult>("cancel_request", { request_id: requestId }), "cancel_request");
}

export async function checkPaymentStatus(requestId: string): Promise<StatusResult> {
  return callTool<StatusResult>("check_payment_status", { request_id: requestId }, { bestEffort: true });
}

export async function getPolicy(): Promise<PolicyResult> {
  return refuse(await callTool<PolicyResult>("get_policy"), "get_policy");
}

export async function setPolicy(
  maxSatsPerRequest: number,
  maxRequestsPerHour: number,
  paused: boolean,
): Promise<PolicyResult> {
  return refuse(
    await callTool<PolicyResult>("set_policy", {
      max_sats_per_request: maxSatsPerRequest,
      max_requests_per_hour: maxRequestsPerHour,
      paused,
    }),
    "set_policy",
  );
}

export async function testWatchPing(): Promise<PingResult> {
  return refuse(await callTool<PingResult>("test_watch_ping"), "test_watch_ping");
}

export interface NwcEntryRow {
  id: string;
  name: string;
  updated_at: number;
  last_used?: number | null;
  /** The wallet's Lightning address (NIP-57 lud16) for receiving zaps, or null. */
  lud16?: string | null;
}

export interface ListNwcResult {
  success: boolean;
  total: number;
  limit: number;
  offset: number;
  rows: NwcEntryRow[];
  removed_ids: string[];
  removed_total: number;
  removed_limit: number;
  removed_offset: number;
  error?: string;
}

export interface PairingRow {
  pairing_id: string;
  origin_mcp: string;
  nwc_entry_id: string;
  nwc_name: string;
  nwc_available: boolean;
  lud16?: string | null;
  max_sats_per_request: number;
  max_requests_per_hour: number;
  paused: boolean;
  approval_wait_seconds: number;
  created_at: number;
  updated_at: number;
  last_used?: number | null;
}

export interface ListPairingsResult {
  success: boolean;
  total: number;
  limit: number;
  offset: number;
  rows: PairingRow[];
  error?: string;
}

export async function listNwcEntries(limit = 20, offset = 0): Promise<ListNwcResult> {
  return refuse(
    await callTool<ListNwcResult>("list_nwc_entries", { limit, offset }),
    "list_nwc_entries",
  );
}

/** A pairing chooser needs every current NWC connection, so it reads successive pages. */
export async function readNwcEntryChoices(): Promise<NwcEntryRow[]> {
  const rows: NwcEntryRow[] = [];
  let offset = 0;
  while (true) {
    const page = await listNwcEntries(100, offset);
    rows.push(...page.rows);
    offset += page.rows.length;
    if (!page.rows.length || rows.length >= page.total) break;
  }
  return rows;
}

export async function renameNwcEntry(entryId: string, name: string): Promise<NwcEntryRow & { success: boolean }> {
  return refuse(
    await callTool<NwcEntryRow & { success: boolean }>("rename_nwc_entry", { entry_id: entryId, name }),
    "rename_nwc_entry",
  );
}

export async function setNwcLud16(
  entryId: string,
  lud16: string,
): Promise<NwcEntryRow & { success: boolean }> {
  return refuse(
    await callTool<NwcEntryRow & { success: boolean }>("set_nwc_lud16", { entry_id: entryId, lud16 }),
    "set_nwc_lud16",
  );
}

export async function removeNwcEntry(entryId: string): Promise<{ success: boolean; id: string; removed: boolean }> {
  return refuse(
    await callTool<{ success: boolean; id: string; removed: boolean }>("remove_nwc_entry", { entry_id: entryId }),
    "remove_nwc_entry",
  );
}

export async function listPairings(limit = 20, offset = 0): Promise<ListPairingsResult> {
  return refuse(
    await callTool<ListPairingsResult>("list_pairings", { limit, offset }),
    "list_pairings",
  );
}

export async function savePairing(args: {
  origin_mcp: string;
  nwc_entry_id: string;
  max_sats_per_request?: number;
  max_requests_per_hour?: number;
  paused?: boolean;
  approval_wait_seconds?: number;
  pairing_id?: string;
}): Promise<PairingRow & { success: boolean }> {
  return refuse(await callTool<PairingRow & { success: boolean }>("save_pairing", args), "save_pairing");
}

export async function removePairing(pairingId: string): Promise<{ success: boolean; pairing_id: string }> {
  return refuse(
    await callTool<{ success: boolean; pairing_id: string }>("remove_pairing", { pairing_id: pairingId }),
    "remove_pairing",
  );
}

export async function setPairingPolicy(
  pairingId: string,
  maxSatsPerRequest: number,
  maxRequestsPerHour: number,
  paused: boolean,
  approvalWaitSeconds?: number,
): Promise<PairingRow & { success: boolean }> {
  const args: Record<string, unknown> = {
    pairing_id: pairingId,
    max_sats_per_request: maxSatsPerRequest,
    max_requests_per_hour: maxRequestsPerHour,
    paused,
  };
  if (approvalWaitSeconds !== undefined) args.approval_wait_seconds = approvalWaitSeconds;
  return refuse(
    await callTool<PairingRow & { success: boolean }>("set_pairing_policy", args),
    "set_pairing_policy",
  );
}
