# agentic-pay-mcp

Stateless, zero-custody Lightning payment-approval broker. An agent presents a
BOLT11 invoice; this operator decodes it on the server and asks the patron to
approve through Secure Courier. The Pricing Studio Watch app is an application
that people may use to conveniently approve npub grants and an agent's wallet
payments. The broker records a receipt only when `sha256(preimage)` equals the
invoice payment hash.

The broker never stores NWC URIs, wallet secrets, or private keys. Paying
happens in the patron's own wallet.

Standard DPYC tools (balance, purchase, Secure Courier, Oracle, pricing,
constraints) come from `register_standard_tools` in the
[tollbooth-dpyc](https://github.com/lonniev/tollbooth-dpyc) wheel. Domain tools
are listed below. The payment-approval wire format is specified in
[`docs/payment-approval-protocol.md`](docs/payment-approval-protocol.md).

The browser UI lives in `frontend/` and is served on Cloudflare Pages at
https://agentic-pay.tollbooth-dpyc.com. It talks to the operator through the
same-origin `/mcp` Pages proxy and uses the `agentic_pay_*` tools below.

## Pricing

This is a monetized Tollbooth DPYC service. Patrons pre-fund a satoshi balance
identified by a Nostr `npub`. Each tool call debits credits at a price the
operator sets in Pricing Studio on iPad. Categories below are the default pricing
hints; live prices live in Neon.

| MCP tool | Category | Role |
|---|---|---|
| `agentic_pay_request_payment` | write | Decode BOLT11, enforce policy, dispatch `payment_approval` |
| `agentic_pay_submit_manual_preimage` | write | Settle a pending request after QR payment |
| `agentic_pay_cancel_request` | write | Cancel a pending request |
| `agentic_pay_set_policy` | write | Caps and the service pause switch |
| `agentic_pay_check_payment_status` | free | Collect the signed reply from the Pricing Studio Watch app or Pricing Studio on iPhone or iPad |
| `agentic_pay_list_receipts` | free | Paginated history (`total` + `rows`) |
| `agentic_pay_list_pending_requests` | free | Open invoices for QR / `payLink` |
| `agentic_pay_get_policy` | free | Read the default policy caps and pause |
| `agentic_pay_list_nwc_entries` | free | Paginated NWC connection IDs and names |
| `agentic_pay_sync_nwc_entries` | free | Replace the patron's NWC connection ID and name set |
| `agentic_pay_rename_nwc_entry` | free | Rename one NWC connection |
| `agentic_pay_remove_nwc_entry` | free | Remove one NWC connection and remember the ID |
| `agentic_pay_list_pairings` | free | Paginated MCP and NWC pairings |
| `agentic_pay_save_pairing` | write | Create or update a pairing |
| `agentic_pay_remove_pairing` | write | Remove a pairing |
| `agentic_pay_set_pairing_policy` | write | Caps and pause for one pairing |
| `agentic_pay_test_watch_ping` | free | Non-spending `dry_run` Courier ping |
| `agentic_pay_check_balance` | free | Credit balance |
| `agentic_pay_purchase_credits` | free | Buy credits via Lightning |
| `agentic_pay_check_payment` | free | Check a Tollbooth credit invoice |

Use `agentic_pay_check_price` to preview a fare. Status, policy, receipt reads,
and the Setup ping follow Tollbooth's free-tool convention so a patron can
watch a request without paying twice for the answer.

## Payment approval

1. The patron proves their npub (`agentic_pay_request_npub_proof` /
   `agentic_pay_receive_npub_proof`).
2. An agent calls `agentic_pay_request_payment(bolt11, ...)`.
3. The broker decodes the invoice with `tollbooth.bolt11.decode`, enforces
   `paused` / `max_sats_per_request` / `max_requests_per_hour`, and refuses a
   second Courier send for the same `(patron_npub, payment_hash)`.
4. The Pricing Studio Watch app receives a kind-1059 gift wrap tagged `["t", "dpyc-approval"]` whose
   payload `kind` is `payment_approval`.
5. The calling agent polls `agentic_pay_check_payment_status` with
   `wait_seconds` and does not ask the patron to reply in chat. Each call
   waits on the server for at most 25 seconds and returns as soon as the
   signed reply arrives. `approval_wait_seconds` is the patron response wait
   window; Lightning invoice `expires_at` is a separate timeout. The request
   stays pending until the patron responds, cancels, or `expires_at` passes.
   An `approved` decision is recorded only when the preimage hashes to the
   stored payment hash.
6. If the patron paid by QR instead, `agentic_pay_submit_manual_preimage`
   performs the same hash check.

Default policy: `max_sats_per_request=100000`, `max_requests_per_hour=30`,
`paused=false`. The Pairings page holds that default policy below the pairing
list. A payment request whose `origin_mcp` matches a pairing uses
that pairing's caps, hourly count, pause, and `approval_wait_seconds`
(default 120, the patron response wait window, separate from invoice
expiry). A request with no matching pairing keeps the default
policy, which is the behavior existing patrons already have. `agentic_pay_save_pairing` accepts an MCP service name, an
operator npub, a NIP-05 address, a frontend URL, or an add-connector MCP URL,
and stores the MCP service name.

## Persistence

| Backend | When |
|---|---|
| Neon Postgres | the operator runtime vault from Authority bootstrap; locally, `DATABASE_URL` or `NEON_DATABASE_URL` |
| SQLite | local development when no runtime vault and no database URL (`AGENTIC_PAY_SQLITE`, default `agentic-pay.sqlite3`) |
| In-memory | tests (`MemoryStore`) |

Tables: `agentic_pay_requests`, `agentic_pay_receipts`, `agentic_pay_policies`,
`agentic_pay_nwc_entries`, `agentic_pay_nwc_removed`, `agentic_pay_pairings`.
Unique constraint: `(patron_npub, payment_hash)`. NWC tables store patron npub,
connection ID, name, and last-change time. They never store an NWC connection secret.

## Quick Start

### Local development

```bash
git clone https://github.com/lonniev/agentic-pay-mcp.git
cd agentic-pay-mcp
pip install -e ".[dev]"
python -m agentic_pay_mcp.server
```

This serves over STDIO. Paid tools are gated exactly as in production, and the
patron's npub is proven by the HTTP connection (a NIP-98 signed request or an
OAuth holder bearer), so over STDIO a paid tool is refused. Exercise paid
tools against a deployed instance.

### Deploy on Prefect Horizon

1. Push to GitHub
2. Connect the repo on Prefect Horizon
3. Set `TOLLBOOTH_NOSTR_OPERATOR_NSEC`

Horizon reads the entrypoint from [`fastmcp.json`](fastmcp.json). The Neon
database URL arrives from the Authority over Nostr. Domain tables are created
on first use on that vault. Local development without a vault uses SQLite.

### Run tests

```bash
pip install -e ".[dev]"
ruff check .
pytest -v
fastmcp inspect src/agentic_pay_mcp/server.py:mcp
```

### Frontend

```bash
cd frontend
npm ci
npm run lint
npm run typecheck
npm test
npm run build
```

Local Vite (`npm run dev`) proxies `/mcp` to the Horizon operator. Production
uses `frontend/functions/mcp.js`.

## Tool Reference

| MCP tool name | Cost | Description |
|---|---|---|
| `agentic_pay_request_payment` | write | Decode a BOLT11 invoice and ask the patron to approve |
| `agentic_pay_check_payment_status` | free | Collect the signed Courier response |
| `agentic_pay_list_receipts` | free | Paginated request and receipt history |
| `agentic_pay_list_pending_requests` | free | Active pending requests with bolt11 |
| `agentic_pay_submit_manual_preimage` | write | Settle a pending request with a preimage |
| `agentic_pay_cancel_request` | write | Cancel a pending request |
| `agentic_pay_get_policy` | free | Read the default policy caps and pause |
| `agentic_pay_set_policy` | write | Set the default policy caps and pause switch |
| `agentic_pay_sync_nwc_entries` | free | Replace this patron's NWC connection IDs and names |
| `agentic_pay_list_nwc_entries` | free | Paginated NWC connection IDs and names, plus a page of frontend-removed IDs |
| `agentic_pay_rename_nwc_entry` | free | Rename one NWC connection |
| `agentic_pay_remove_nwc_entry` | free | Remove one NWC connection |
| `agentic_pay_list_pairings` | free | List MCP and NWC pairings |
| `agentic_pay_save_pairing` | write | Create or update a pairing |
| `agentic_pay_remove_pairing` | write | Remove a pairing |
| `agentic_pay_set_pairing_policy` | write | Set caps and pause for one pairing |
| `agentic_pay_test_watch_ping` | free | Non-spending reachability ping for the Pricing Studio Watch app |
| `agentic_pay_check_balance` | free | Check credit balance |
| `agentic_pay_purchase_credits` | free | Buy credits via Lightning |
| `agentic_pay_check_payment` | free | Check invoice status |
| `agentic_pay_oracle_how_to_join` | free | DPYC onboarding instructions |

The rest of the standard catalog (`agentic_pay_request_npub_proof`, Secure
Courier, pricing, coupons) comes from `register_standard_tools()`.

<!-- dpyc-family -->
## Part of Tollbooth DPYC™

This service is one of the Tollbooth DPYC™ family of MCP servers.
Browse them all in the [MCP catalog](https://cafe.tollbooth-dpyc.com/collections/mcps).
The [DPYC Oracle](https://dpyc-oracle.fastmcp.app/mcp) lists the live network with its free `list_services` tool.

## License

Apache-2.0
