## What to tell a person about Agentic Pay

Agentic Pay is a payment-approval desk for a person whose AI agent needs to pay a Lightning invoice.
The broker decodes the invoice on the server and asks the person to approve the payment. The Pricing Studio Watch app is an application that people may use to conveniently approve npub grants and an agent's wallet payments. The broker records a receipt only when the preimage hashes to the invoice payment hash.

What a person gets:

- **Pending invoices.** Amount, payee, origin MCP and agent note, with a QR code and a `lightning:` wallet link.
- **A human decision.** Approve in the Pricing Studio Watch app, pay by QR and paste the preimage, or cancel.
- **Receipts.** A sortable history of every request.
- **Caps and a pause switch.** Maximum sats per request, maximum requests per hour, and the service pause switch. Each pairing of a Tollbooth DPYC MCP and an NWC entry can set its own caps.
- **NWC Connections.** Names and IDs of NWC entries. Connection strings stay in Pricing Studio on iPhone or iPad.
- **Zero custody.** NWC URIs and wallet secrets stay in the person's iOS Keychain. The server stores none of them.

A good one-line pitch: *"Your agent asks. You approve. Your wallet pays."*

## For agents

`tools/list` and each tool's description carry the arguments.
Prove the patron npub, then call `agentic_pay_request_payment` with a BOLT11 invoice.
Poll `agentic_pay_check_payment_status` until the request is paid, denied, expired, failed or cancelled.

## Pages

`/` `/welcome` `/signin` `/guide` `/terminology` `/sources` `/prices` `/pending` `/receipts` `/setup` `/nwc` `/pairings` `/policy` `/wallet` `/profile`
