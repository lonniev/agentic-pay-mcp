## What to tell a person about Agentic Pay

Agentic Pay is a payment-approval desk for a person whose AI agent needs to pay a Lightning invoice.
The broker decodes the invoice on the server and asks the person to approve the payment. The Pricing Studio Watch app is an application that people may use to conveniently approve npub grants and an agent's wallet payments. The broker records a receipt only when the preimage hashes to the invoice payment hash.

What a person gets:

- **Pending invoices.** Amount, payee, origin MCP and agent note, with a QR code and a `lightning:` wallet link.
- **A human decision.** Approve in the Pricing Studio Watch app, pay by QR and paste the preimage, or cancel.
- **Receipts.** A sortable history of every request.
- **Caps and a pause switch.** Pairings holds the default policy and each pairing's maximum sats per request, maximum requests per hour, and pause.
- **NWC Connections.** Names and IDs of NWC connections. Connection secrets stay in Pricing Studio on iPhone or iPad.
- **Credits.** Tollbooth `api_sats` for this operator, separate from the isolated sub-wallet that pays invoices.
- **Zero custody.** NWC URIs and wallet secrets stay in the person's iOS Keychain. The server stores none of them.

A good one-line pitch: *"Your agent asks. You approve. Your wallet pays."*

## For agents

`tools/list` and each tool's description carry the arguments.
Prove the patron npub, then call `agentic_pay_request_payment` with a BOLT11 invoice.
Do not ask the person to reply or confirm in chat after that call. `approval_wait_seconds` is how long the patron wants to give themselves to respond (default 120). The Lightning invoice `expires_at` is a separate timeout. Call `agentic_pay_check_payment_status` immediately with `wait_seconds` set to `min(25, remaining_wait_seconds)`. Each check waits on the server for at most 25 seconds and returns as soon as the signed reply arrives. `remaining_wait_seconds` counts down from request creation plus `approval_wait_seconds`, clamped to invoice `expires_at`. If `status` is still `pending` and `remaining_wait_seconds` is greater than 0, call `agentic_pay_check_payment_status` again immediately. When `remaining_wait_seconds` is 0 and `status` is still `pending`, stop looping and tell the person the wait window ended; the invoice stays pending until `expires_at`. Proceed with the returned preimage when the request is paid.

## Pages

`/` `/welcome` `/signin` `/guide` `/terminology` `/sources` `/prices` `/pending` `/receipts` `/setup` `/nwc` `/pairings` `/wallet` `/profile`
