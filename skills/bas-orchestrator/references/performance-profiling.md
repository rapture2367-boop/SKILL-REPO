# Performance Profiling and End-to-End Baselines

## Objective

Find the slow function or subsystem using measurements rather than assumptions.

## Baseline protocol

Before optimization:
1. Select a safe representative test case.
2. Run a successful end-to-end execution.
3. Repeat enough times to capture normal variance; target at least 5 runs when practical.
4. Record environment, BAS version, worker count, browser/session mode, endpoint conditions, and test-case size.
5. Preserve raw timing events.

A single successful run is an initial reference, not a statistically reliable baseline.

## Function timing

Instrument logical functions/stages, not just UI element clicks. For every function capture:
- `run_id`, `worker_id`, `case_key` (redacted or pseudonymized if needed);
- `function_name`, `stage`;
- start and end timestamps;
- elapsed milliseconds;
- outcome;
- retry count;
- timeout flag;
- dependency/endpoint name;
- correlation ID.

Use a monotonic elapsed-time source if supported by the runtime. Wall-clock timestamps are useful for correlation but may shift.

## Suggested stage names

`queue_wait`, `case_claim`, `session_allocate`, `browser_start`, `login`, `case_open`, `case_load`, `evidence_extract`, `normalization`, `AI_request`, `AI_response`, `report_build`, `case_update`, `manual_action`, `cleanup`, `total_e2e`.

Keep names stable across releases.

## Analysis

For each stage report:
- sample count;
- median;
- p90 and p95 when sample size supports them;
- min/max;
- timeout/error count;
- retry count.

Do not compare timings from different test sizes or environments without noting the difference. Separate client-side browser wait from server/API response time.

## Bottleneck classification

Classify each delay as:
- BAS scheduling / queue wait;
- browser startup or navigation;
- page readiness / frontend rendering;
- network;
- application backend;
- API rate limiting;
- AI provider;
- local parsing / transformation;
- persistence / storage;
- cleanup.

Use correlated timestamps and request IDs to support attribution. Do not infer backend slowness from a long browser wait alone.

## Optimization rules

- Optimize the highest-impact measured stage.
- Change one major variable at a time.
- Re-run the same benchmark after the change.
- Compare throughput and error rate as well as latency.
- Reject optimizations that improve speed but increase case contamination, duplicate actions, or failure rates.

## Example event schema

```json
{
  "event": "function_timing",
  "run_id": "run-unique",
  "worker_id": "worker-2",
  "case_key": "case-redacted",
  "function_name": "load_case_details",
  "stage": "case_load",
  "started_at": "2026-11-21T10:00:00.000Z",
  "duration_ms": 1840,
  "outcome": "success",
  "retry_count": 0,
  "correlation_id": "request-unique"
}
```

Do not log credentials, cookies, authorization headers, raw session tokens, or unnecessary case contents.
