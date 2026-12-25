- Saved NWC connections can carry the wallet's Lightning address (`lud16`)
  for receiving Nostr zaps. `agentic_pay_sync_nwc_entries` accepts an optional
  `lud16` per entry (a Lightning address, or the NWC URI itself, from which
  only `lud16=` is kept and the secret is dropped), and an upload without a
  usable `lud16` keeps the stored address. The new free
  `agentic_pay_set_nwc_lud16` sets, changes, or clears it; list and pairing
  rows return `lud16`. The NWC Connections page shows and edits it.
