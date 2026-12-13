# T2.1 — Presentation feedback identity audit
Single-connection trace analyzer tracks each request until terminal presented or
discarded; allows ID reuse after terminal event. Reports pending at trace end,
duplicate active IDs, unmatched events, malformed timestamps, event-order intervals,
refresh and sequence fields, and raw flags. Combined Wine process logs can reuse IDs
independently; split by connection before analysis. Missing events at shutdown are
not evidence of dropped frames. Event order is not a KMS correlation or FPS benchmark.
Synthetic lifetime/error tests and original native control trace passed.

Native control report:
```json
{
  "requests": 120,
  "presented": 114,
  "discarded": 0,
  "duplicate_active_ids": 0,
  "unmatched_terminal_events": 0,
  "malformed_presented": 0,
  "pending_at_trace_end": 6,
  "pending_by_surface": {
    "3": 6
  },
  "flags_raw": {
    "1": 114
  },
  "surfaces": {
    "3": {
      "presented": 114,
      "nonincreasing_timestamp_intervals": 0,
      "median_event_order_interval_ms": 6.064,
      "max_event_order_interval_ms": 30.31,
      "refresh_ns_values": [
        6060637
      ],
      "zero_sequence_events": 114
    }
  }
}
```
The native trace has no per-frame KMS matching data. Next: capture Typhon
presentation identities and physical pageflip timestamps in the same run; check
clock domains, zero sequence values and feedback flags. Repeat on Wine Vulkan
child and root after build. No runtime policy changed.
