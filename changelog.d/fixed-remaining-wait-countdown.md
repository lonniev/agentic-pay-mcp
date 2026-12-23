- `remaining_wait_seconds` counts down from request `created_at` plus
  `approval_wait_seconds`, clamped to the Lightning invoice `expires_at`.
  `approval_wait_seconds` is the patron response wait window; invoice expiry
  is a separate timeout. A request stays pending after the wait window until
  the patron responds, cancels, or `expires_at` passes. When the wait window
  ends, `next_action` tells the calling agent to stop looping and inform the
  patron.
