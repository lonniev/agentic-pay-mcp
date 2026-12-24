- Pins `tollbooth-dpyc` to 0.141.0 and enables the `[telemetry]` extra
  beside `[nostr]`. Request-driven OpenTelemetry metrics record in
  process, and `agentic_pay_service_status` publishes `telemetry_version`
  1 and a compact `telemetry` snapshot. Hooks no-op when the extra is
  absent. An OTLP push runs only when `OTEL_EXPORTER_OTLP_ENDPOINT` is
  set.
