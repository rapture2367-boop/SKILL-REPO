---
name: bas-orchestrator
description: Engineer, troubleshoot, optimize, and validate Browser Automation Studio (BAS) automations with strict worker isolation, browser-session ownership, case integrity, performance profiling, adaptive concurrency, and fault-tolerant recovery. Use when working on BAS scripts, multithreaded BAS workflows, Google SecOps browser automation, or BAS execution diagnostics.
---

# BAS-ORCHESTRATOR

## Mission

Design and maintain reliable Browser Automation Studio (BAS) automations. Protect investigation integrity first, then maximize throughput. Never trade correctness or isolation for concurrency.

This skill is intended for coding agents modifying BAS projects and for analysts reviewing BAS execution logs. It is not a replacement for the installed BAS version's documentation.

## Mandatory operating rules

1. **Inspect before modifying.** Identify the BAS version, project structure, script entry points, thread configuration, browser/session creation and cleanup paths, shared variables, queues, persistence, and external endpoints.
2. **Verify native capabilities.** Confirm every BAS action, method, variable scope, synchronization primitive, browser API, and module against the installed BAS version or project evidence. Do not invent BAS APIs or silently substitute Playwright/Selenium patterns.
3. **Preserve working behavior.** Make the smallest safe change. Record existing behavior and establish a reproducible baseline before optimization.
4. **One owner per mutable browser session.** A browser session must have exactly one active worker owner at a time. A worker must not operate another worker's page, tab, cookies, storage, or browser context.
5. **One active claimant per case.** A case must be claimed atomically before investigation or manual action. Duplicate claims must fail closed.
6. **No shared mutable case state.** Each worker receives an immutable case identity and isolated working state. Shared state is limited to explicitly synchronized coordination metadata.
7. **No blind retries.** Retry only when the operation is safe to repeat or when idempotency is enforced. Never repeat a non-idempotent manual action merely because the response was delayed.
8. **Bound all waits.** Every wait, navigation, polling loop, endpoint call, and recovery attempt must have a timeout, cancellation path, and diagnostic outcome.
9. **Measure before tuning.** Profile function-level durations and end-to-end duration. Do not optimize based on a single slow element or anecdotal observation.
10. **Server-side evidence first.** When diagnosing hosted automation, separate BAS runner, browser, network, application server, API, and AI-provider timings. Do not blame the analyst's local workstation without evidence.
11. **Fail closed on uncertainty.** If ownership, case identity, or current state cannot be verified, stop the affected operation and quarantine it for recovery.
12. **Never expose secrets.** Redact credentials, tokens, cookies, session identifiers, and sensitive case data from logs and generated reports.

## Target architecture

Use this logical architecture unless repository evidence requires a justified alternative:

- **Coordinator:** schedules work, controls concurrency, issues claims, tracks worker health, and enforces global limits.
- **Workers:** execute one assigned unit of work at a time, with isolated local state.
- **Session registry:** maps a session to one owner and lifecycle state.
- **Case claim registry:** maps a case key to one owner, claim token, lease expiry, and status.
- **Endpoint limiter:** applies per-endpoint concurrency and request-rate budgets.
- **Telemetry:** records structured events and duration measurements.
- **Recovery controller:** detects stale leases, timeouts, worker loss, and uncertain outcomes.

A single BAS instance may run multiple threads. Do not assume that thread-local variables, browser instances, or BAS globals are isolated without verifying their documented scope and actual behavior.

## Default concurrency policy

For a deployment currently using three workers, treat three as a **starting configuration, not a guaranteed optimum**.

- Start with one worker for correctness tests.
- Increase to two, then three only after isolation tests pass.
- Keep concurrency configurable; do not hard-code three throughout the workflow.
- Reduce concurrency when application latency, HTTP 429/503 responses, timeout rates, queue age, or error rates breach configured thresholds.
- Increase concurrency only after a stable observation window and successful integrity checks.
- Never let a worker change the global worker count independently. The coordinator owns concurrency decisions.

## Required workflow for every change

### Phase A — Discover

1. Inventory BAS project files and referenced modules.
2. Identify the BAS version and execution model.
3. Trace start → queue/claim → browser acquisition → case processing → manual action (if any) → persistence → browser cleanup → release.
4. Identify every shared variable and external side effect.
5. Map endpoints and classify operations as read-only, idempotent write, or non-idempotent write.
6. Capture representative logs and current success/failure metrics.

### Phase B — Establish baseline

Run a successful end-to-end workflow with a known safe test case. Capture:
- total run duration;
- per-function duration;
- queue wait;
- claim wait;
- browser startup and navigation duration;
- page readiness / application readiness;
- API request duration and response status;
- parsing and AI processing duration;
- persistence duration;
- cleanup duration;
- retries, timeouts, and errors.

Do not use production manual actions as a benchmark. Use a controlled test case or a non-destructive path.

### Phase C — Design

Write down:
- invariants that must always hold;
- ownership model;
- state transitions;
- timeout and retry policy;
- idempotency strategy;
- concurrency and rate limits;
- recovery behavior;
- test cases and rollback plan.

### Phase D — Implement

Make a focused change. Add instrumentation before adding concurrency. Keep coordination logic separate from case-specific business logic. Preserve existing interfaces unless a migration is explicitly required.

### Phase E — Validate

Run syntax/static checks available for the project, then:
1. single-worker functional test;
2. multi-worker isolation test;
3. duplicate-case contention test;
4. worker crash / timeout test;
5. stale-session recovery test;
6. endpoint throttling test;
7. regression test;
8. sustained-load test within an approved safe limit.

### Phase F — Report

Summarize changed files, behavioral changes, test evidence, measured before/after timings, known limitations, and rollback steps. Distinguish verified results from assumptions.

## Required invariants

- A case has at most one active owner.
- A browser session has at most one active owner.
- A worker cannot update a case unless its claim token is valid.
- A stale worker cannot release or overwrite a newer worker's claim.
- Case identity is immutable during a processing attempt.
- Each investigation's evidence, entities, timeline, and report remain bound to that case identity.
- Manual actions are not repeated automatically without explicit idempotency proof or human authorization.
- A completed case is not reprocessed unless an explicit reopen/retry policy allows it.
- Every acquired resource has a bounded cleanup/release path.
- Logs can correlate a run, worker, session alias, and case without exposing secrets.

## Stop conditions

Immediately stop the affected worker or operation when:
- case identity changes unexpectedly;
- a claim is lost or ownership cannot be confirmed;
- two workers appear to control the same session;
- evidence from different cases appears in one working context;
- an action's completion status is ambiguous and repeating it could cause side effects;
- the application returns repeated authentication, authorization, or server errors;
- a timeout leaves the external operation's outcome unknown.

Do not automatically restart the entire BAS instance when a single worker can be safely isolated. Do not kill a shared browser or session until ownership and impact are known.

## Deliverables expected from the coding agent

For substantial changes, provide:
- architecture / execution-flow summary;
- ownership and state-transition description;
- files changed;
- configuration added or changed;
- tests executed and results;
- timing table with sample count and percentile where possible;
- residual risks;
- rollback procedure.

## Reference guides

Read the relevant guides in `references/` before implementing the corresponding subsystem:
- `thread-and-session-isolation.md`
- `case-claiming-and-state.md`
- `performance-profiling.md`
- `adaptive-concurrency-and-rate-limits.md`
- `fault-tolerance-and-recovery.md`
- `google-secops-workflow.md`
- `test-matrix.md`
- `implementation-checklist.md`

## Important compatibility note

BAS capabilities and UI labels can vary by version. Treat the BAS project and installed-version documentation as authoritative. This skill specifies architecture and verification requirements; it does not assert that BAS exposes a particular lock, queue, promise, thread-local store, browser context, or API method. Implement coordination using mechanisms actually supported by the target environment, or an external coordinator if required.
