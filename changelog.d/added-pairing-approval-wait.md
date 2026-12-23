- Each pairing stores `approval_wait_seconds` (default 120, range 10–600).
  Pairings on the Agentic Pay frontend can set Wait (s) when creating or
  editing a pairing. After `agentic_pay_request_payment`, calling agents
  poll `agentic_pay_check_payment_status` with `wait_seconds` and do not ask
  the patron to reply in chat. Each check waits on the server for at most
  25 seconds, returns as soon as the signed reply arrives, and reports
  `remaining_wait_seconds` so the agent can keep polling for the pairing
  window.
