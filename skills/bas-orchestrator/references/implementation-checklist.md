# Implementation Checklist

## Discovery
- [ ] Identify BAS version/build and runtime.
- [ ] Inventory project files, modules, and entry points.
- [ ] Map worker/thread creation and termination.
- [ ] Map browser/session creation, reuse, and cleanup.
- [ ] Identify global, project, and thread-scoped variables.
- [ ] Map queue, persistence, and external coordination mechanisms.
- [ ] Inventory endpoints and classify side effects.
- [ ] Capture current logs and baseline metrics.

## Isolation and integrity
- [ ] Unique run ID per execution.
- [ ] Stable logical worker ID plus unique worker execution ID.
- [ ] Immutable case key.
- [ ] Atomic case claim or external coordinator.
- [ ] Claim token / generation checked on writes and release.
- [ ] One active owner per mutable browser session.
- [ ] No shared mutable case/evidence/AI buffers.
- [ ] Late response correlation and rejection.
- [ ] Manual action claim and verification gate.

## Performance and load
- [ ] Function-level timing instrumentation.
- [ ] End-to-end baseline with repeated samples.
- [ ] Per-endpoint concurrency and rate budgets.
- [ ] Bounded queue and backpressure.
- [ ] Configurable worker minimum/maximum.
- [ ] Server-aware adaptive concurrency.
- [ ] 429/503 and Retry-After handling.
- [ ] AI provider limits handled separately.

## Recovery
- [ ] Timeouts for every blocking stage.
- [ ] Retry classification by idempotency.
- [ ] Unknown-outcome reconciliation.
- [ ] Worker heartbeat/lease policy.
- [ ] Stale lease recovery checks.
- [ ] Session quarantine.
- [ ] Bounded cleanup.
- [ ] Worker-level recovery preferred over instance restart.

## Validation and release
- [ ] Single-worker functional test.
- [ ] Multi-worker isolation test.
- [ ] Duplicate-claim contention test.
- [ ] Stale-token test.
- [ ] Worker/session failure tests.
- [ ] Rate-limit and circuit-breaker tests.
- [ ] Regression and sustained-load tests.
- [ ] Rollback documented.
- [ ] Test evidence and residual risks reported.
