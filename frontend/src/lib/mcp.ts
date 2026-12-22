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

export async function listReceipts(limit = 100, offset = 0, status?: string): Promise<ListReceiptsResult> {
  const args: Record<string, unknown> = { limit, offset };
  if (status) args.status = status;
  return refuse(await callTool<ListReceiptsResult>("list_receipts", args), "list_receipts");
}

/** Every history row, paged by the server 100 at a time. */
export async function listAllReceipts(): Promise<PaymentRequestRow[]> {
  const first = await listReceipts(100, 0);
  const rows = [...first.rows];
  while (rows.length < first.total) {
    const next = await listReceipts(100, rows.length);
    if (!next.rows.length) break;
    rows.push(...next.rows);
  }
  return rows;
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
