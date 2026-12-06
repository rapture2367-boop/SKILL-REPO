# Adaptive Concurrency and Endpoint Rate Limits

## Objective

Keep the BAS workload within the capacity of the hosted application and its APIs while preserving predictable execution.

## Control ownership

Only the coordinator changes global concurrency. Workers report health and metrics; they do not independently spawn more work or raise global limits.

## Separate limits

Maintain distinct controls for:
- total active workers;
- browser sessions;
- per-host navigation concurrency;
- per-endpoint request concurrency;
- per-endpoint request rate;
- AI-provider concurrency and token/request budgets;
- queue depth and maximum queue age.

Do not treat all endpoints as having the same capacity.

## Signals

Observe:
- HTTP 429 and `Retry-After`;
- HTTP 5xx, especially repeated 503;
- request latency (median/p95);
- timeout and connection-reset rate;
- authentication failures;
- queue age;
- browser session failures;
- AI provider quota and rate-limit responses;
- application health signals where available.

## Conservative controller

Use bounded additive increase / multiplicative decrease as a conceptual policy:
- Start at one worker.
- Increase by one only after a stable observation window with low error rates and acceptable latency.
- On repeated 429/503, rising timeout rate, or latency threshold breach, reduce concurrency promptly.
- Apply per-endpoint cooldown and honor `Retry-After`.
- Add jitter to retry delays to avoid synchronized retries.
- Enforce configured minimum and maximum concurrency.

Thresholds must be configurable and calibrated from observed service behavior. Do not invent a universal requests-per-second limit.

## Backpressure

When a downstream endpoint is saturated:
- pause or slow new work for that endpoint;
- allow unrelated endpoints to continue if safe;
- cap queued requests;
- avoid accumulating unbounded promises/tasks;
- expose queue age and rejection reason.

## Circuit breaker

Suggested states:
`CLOSED` (normal), `OPEN` (temporarily reject calls), `HALF_OPEN` (allow limited probes).

Open the breaker after a configured failure threshold. Permit a small number of probes after cooldown. Close only after successful probes. Authentication/authorization failures should trigger credential/configuration diagnosis, not endless retries.

## Retry policy

- Respect `Retry-After`.
- Use bounded exponential backoff with jitter for transient, safe-to-retry operations.
- Do not retry non-idempotent actions after uncertain outcomes.
- Do not retry permanent 4xx responses except where the specific status semantics justify it.
- Log every retry with endpoint, reason, attempt, and delay.

## Validation

Simulate or safely observe:
- 429 with and without `Retry-After`;
- transient 503;
- slow endpoint response;
- endpoint-specific failure while other endpoints remain healthy;
- recovery after cooldown;
- maximum worker cap;
- no concurrency oscillation from noisy single samples.
