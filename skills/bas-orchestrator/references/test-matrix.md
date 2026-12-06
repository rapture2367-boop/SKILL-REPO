# BAS-ORCHESTRATOR Validation Matrix

Run tests in a controlled environment with safe test cases. Do not perform destructive production actions to validate retry logic.

| Test | Setup | Expected result |
|---|---|---|
| Single worker baseline | One worker, one test case | Complete workflow; timings recorded |
| Three-worker isolation | Three workers, distinct cases and sessions | No shared browser control or case data |
| Duplicate case claim | Two workers request same case | Exactly one claim succeeds |
| Session ownership | Worker attempts another worker's session | Operation rejected |
| Stale claim token | Old worker writes after lease/token rotation | Write rejected |
| Late response | Case A response arrives after worker assigned case B | Response discarded/quarantined |
| Worker crash | Terminate one worker during safe stage | Other workers continue; case recovered safely |
| Browser failure | Invalidate one test session | Only owning worker affected |
| 429 throttling | Controlled endpoint test or mocked response | Backoff and endpoint-specific throttling |
| 503 recovery | Transient service failure | Bounded retry only for safe operation |
| Ambiguous write | Simulate timeout after request dispatch | Unknown outcome; reconcile, no blind repeat |
| Repeated payload | Same case JSON appears repeatedly | Detect no-progress loop and stop |
| Cleanup failure | Simulate session cleanup error | Visible failure; no unsafe handoff |
| Sustained load | Approved bounded workload | Stable throughput and no integrity violations |
| Regression | Run existing known-good workflow | Existing behavior preserved |

## Release gates

Do not release if:
- any cross-case contamination occurs;
- duplicate manual action occurs;
- stale owner can mutate a case;
- worker can control another worker's browser session;
- an ambiguous non-idempotent action is automatically repeated;
- critical tests are skipped without an explicit risk acceptance.

Report test environment, sample size, exact configuration, failures, and evidence. A test that was not run must be marked NOT RUN, never PASS.
