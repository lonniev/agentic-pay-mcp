# Payment approval protocol (`payment_approval`)

Agentic Pay is a **stateless, zero-custody** Lightning payment-approval broker.
An agent presents a BOLT11 invoice. The broker decodes it on the server, asks
the patron to approve through Secure Courier, and later records a receipt only
when a 32-byte preimage hashes to the invoice payment hash.

This document is the contract for Task 1. The Cloudflare Pages frontend in a
later pull request consumes the MCP tools named here; it does not invent a
second schema.

## Why a dedicated kind

Existing Secure Courier traffic uses `kind: "approval"` for Allow Access
challenges (`request_npub_proof`, peer grants, statement signatures). Pricing
Studio on iPad, the Pricing Studio Watch app, and `courier-web` already treat
that kind as a yes/no identity challenge.

Payment approval is a different human action: the patron, in Pricing Studio
on iPad or the Pricing Studio Watch app, must see the decoded invoice,
optionally pay it, and return a preimage. Reusing `approval` would force
those stable clients to branch on extra fields. The dedicated kind
**`payment_approval`** keeps that path separate. Pricing Studio on iPad and
the Pricing Studio Watch app still **notify** on the same gift-wrap tag.

## Envelope

Every request and every response travels as a NIP-17 gift wrap:

| Layer | Kind | Role |
|---|---|---|
| Gift wrap | 1059 | Relay-visible envelope. Signed by an ephemeral key. |
| Seal | 13 | Signed by the real sender. This is the identity proof. |
| Private DM | 14 | UTF-8 JSON payload. |

The kind-1059 wrap carries the public tag:

```
["t", "dpyc-approval"]
```

Pricing Studio on iPad and the Pricing Studio Watch app already subscribe

```
{kinds: [1059], "#p": [<patron pubkeys>], "#t": ["dpyc-approval"]}
```

so a payment request lights the same notification path as an Allow Access
challenge, without decrypting the wrap. The inner JSON `kind` field is what
tells Pricing Studio on iPad and the Pricing Studio Watch app this is a
payment, not an identity approval.

Dispatch and collection reuse `tollbooth-dpyc` Secure Courier helpers:
`NostrCredentialExchange.send_dm(..., outer_tags=[["t", "dpyc-approval"]])`
to publish, and the exchange's gift-wrap unwrap plus seal-signature check to
collect. The broker never implements NIP-44 or Schnorr verification itself.

## Request payload (`kind: "payment_approval"`, `version: 1`)

The broker sends this JSON as the kind-14 content:

```json
{
  "kind": "payment_approval",
  "version": 1,
  "request_id": "8f2c1a0e-6b34-4d91-9c2a-1f0e7b6a5d44",
  "dry_run": false,
  "bolt11": "lnbc...",
  "payment_hash": "64-hex chars, decoded on the server",
  "amount_sats": 250,
  "description": "invoice short description, or empty",
  "payee_pubkey": "02... compressed secp256k1 hex",
  "expires_at": 1797905183,
  "origin_mcp": "schwab-mcp",
  "agent_note": "optional free text from the calling agent",
  "created_at": 1797901583
}
```

| Field | Type | Meaning |
|---|---|---|
| `kind` | string | Always `"payment_approval"`. |
| `version` | int | Schema version. This document is version `1`. |
| `request_id` | string | Broker-minted UUID. The response must echo it. |
| `dry_run` | bool | `true` for a Setup ping that must not spend. Pricing Studio on iPad and the Pricing Studio Watch app show the ping and reply without paying. |
| `bolt11` | string | The invoice the agent presented. Empty on a dry-run ping. |
| `payment_hash` | string | Server-decoded payment hash. Empty on a dry-run ping. |
| `amount_sats` | int | Server-decoded amount in whole satoshis. `0` on a dry-run ping. |
| `description` | string | Short description from the invoice `d` tag, or empty. |
| `payee_pubkey` | string | Node that will be paid (`n` field, or the recovered signer). |
| `expires_at` | int | Unix seconds. Invoice expiry, or ping expiry. |
| `origin_mcp` | string | Calling MCP name, if the agent supplied one. |
| `agent_note` | string | Optional note shown to the patron. |
| `created_at` | int | Unix seconds when the broker created the request. |

A dry-run ping (`agentic_pay_test_watch_ping`) sets `dry_run: true`, leaves
`bolt11` and `payment_hash` empty, and sets `amount_sats` to `0`. Pricing
Studio on iPad and the Pricing Studio Watch app must not pay a dry-run request.

## Signed response payload (`kind: "payment_approval_response"`, `version: 1`)

The patron, in Pricing Studio on iPad or the Pricing Studio Watch app, replies with a gift-wrapped DM
whose kind-14 content is:

```json
{
  "kind": "payment_approval_response",
  "version": 1,
  "request_id": "8f2c1a0e-6b34-4d91-9c2a-1f0e7b6a5d44",
  "decision": "approved",
  "preimage": "64-hex chars when approved and paid",
  "payment_hash": "64-hex chars matching the request",
  "paid_at": 1797901600,
  "error": null
}
```

| Field | Type | Meaning |
|---|---|---|
| `kind` | string | Always `"payment_approval_response"`. |
| `version` | int | Schema version `1`. |
| `request_id` | string | Must match the open request. |
| `decision` | string | `approved`, `denied`, `expired`, or `failed`. |
| `preimage` | string | 64 hex characters when `decision` is `approved` and the invoice was paid. Empty otherwise. |
| `payment_hash` | string | Echo of the request payment hash. |
| `paid_at` | int | Unix seconds of payment, or `0` when unpaid. |
| `error` | string | Optional failure reason when `decision` is `failed` or `expired`. |

The seal of the gift wrap **must** be signed by `patron_npub`. A reply signed
by any other key is rejected.

## Security invariants

1. **Server-side BOLT11 decoding.** The broker calls
   `tollbooth.bolt11.decode(invoice)` and never trusts an agent-supplied
   amount, payment hash, payee, or expiry. Invalid checksums, missing payment
   hashes, zero-amount (or amountless) invoices, sub-satoshi amounts, and
   already-expired invoices are refused with a clear error.

2. **Preimage verification.** A payment is recorded only when
   `sha256(bytes.fromhex(preimage)) == payment_hash`. The comparison uses the
   payment hash decoded from the stored invoice, not a hash supplied by the
   agent or the response. A tampered preimage is rejected.

3. **Signer verification.** Collected Courier replies are accepted only when
   the NIP-17 seal verifies and the seal pubkey is the hex of `patron_npub`.

4. **Idempotency.** `(patron_npub, payment_hash)` is unique. A second
   `agentic_pay_request_payment` for the same invoice returns the existing
   paid receipt, or the existing pending request, and does **not** send a
   second Courier DM.

5. **TTL / expiry.** A pending request expires at the invoice `expires_at`
   (or the ping TTL for a dry run). After that, status becomes `expired` and
   a late approval is refused.

6. **Zero custody.** The broker never stores NWC URIs, wallet secrets,
   macaroons, or private keys. Tables hold invoice metadata, policy caps, and
   receipts (including the preimage that proves payment). Paying happens in
   the patron's wallet, in Pricing Studio on iPad or the Pricing Studio Watch app, or by QR on the frontend.

7. **Policy kill switch.** Each patron has `paused`, `max_sats_per_request`,
   and `max_requests_per_hour`. A paused patron cannot open a new spending
   request. Caps are enforced on the server-decoded amount.

## Request status

| Status | Meaning |
|---|---|
| `pending` | Courier request sent; waiting for a signed response or a manual preimage. |
| `paid` | Preimage verified; receipt recorded. |
| `denied` | Patron denied the request. |
| `expired` | Invoice or request TTL elapsed. |
| `failed` | The wallet, Pricing Studio on iPad, or the Pricing Studio Watch app reported failure, or a claimed approval failed verification. |
| `cancelled` | Patron cancelled the pending request from the frontend. |

## MCP tools

| Tool | Role |
|---|---|
| `agentic_pay_request_payment` | Decode, enforce policy and idempotency, persist, dispatch Courier. |
| `agentic_pay_check_payment_status` | Collect and verify the signed response; return the preimage when paid. |
| `agentic_pay_list_receipts` | Paginated history (`total` + `rows`) for `TableShell`. |
| `agentic_pay_list_pending_requests` | Active pending rows with `bolt11` for `InvoiceQr` / `payLink`. |
| `agentic_pay_submit_manual_preimage` | Patron settles from the frontend after paying by QR. |
| `agentic_pay_cancel_request` | Cancel a pending request. |
| `agentic_pay_get_policy` / `agentic_pay_set_policy` | Caps and the service pause switch. |
| `agentic_pay_test_watch_ping` | Non-spending `dry_run` Courier ping. |

## Persistence

Three tables, and no wallet-secret columns:

- `agentic_pay_requests`
- `agentic_pay_receipts`
- `agentic_pay_policies`

Unique constraint: `(patron_npub, payment_hash)` on requests (and on receipts).
Production uses Neon Postgres (`DATABASE_URL` or `NEON_DATABASE_URL`). Local
development and tests use SQLite or an in-memory store.
