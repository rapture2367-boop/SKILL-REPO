# Case Claiming and State Integrity

## Objective

Ensure one worker owns a case at a time and that every output remains associated with the correct case.

## Claim record

A claim record should contain:
- canonical `case_key`;
- `owner_run_id`;
- `owner_worker_id`;
- random `claim_token`;
- `claimed_at`;
- `lease_expires_at`;
- `status`;
- optional `heartbeat_at`.

The claim operation must be atomic. If BAS cannot provide a verified atomic primitive across threads, use a supported external coordination store/service. A check-then-set sequence on an ordinary shared variable is not an atomic lock.

## Claim protocol

1. Normalize and validate the case identifier.
2. Attempt atomic claim.
3. If already claimed with a valid lease, do not process it.
4. If the lease is expired, perform recovery checks before reclaiming.
5. Issue a fresh claim token on successful claim.
6. Validate the token before every write, state transition, and release.
7. Extend the lease only while the worker is healthy and still owns the case.
8. Release only with compare-and-set semantics on owner and token.

## State machine

Suggested states:
`DISCOVERED → CLAIMED → LOADING → INVESTIGATING → REVIEW_REQUIRED → FINALIZING → COMPLETED`

Exceptional states:
`RETRYABLE_FAILURE`, `UNKNOWN_OUTCOME`, `QUARANTINED`, `CANCELLED`.

Do not transition directly from an ambiguous timeout to `RETRYABLE_FAILURE` if an external side effect may already have happened. Use `UNKNOWN_OUTCOME` and reconcile against the application first.

## Idempotency

Classify each operation:
- **Read-only:** safe to repeat in most cases.
- **Idempotent write:** safe only when the target API/action guarantees idempotency or a stable deduplication key is used.
- **Non-idempotent write:** never retry automatically after an ambiguous result.

For manual case actions, record intent before execution and verify the resulting state afterward. A timeout does not prove the action failed.

## Case-bound data

Every data object should carry or be associated with:
- case key;
- run ID;
- worker ID;
- claim token or claim generation;
- source timestamp;
- processing stage.

Reject data if its case key or claim generation does not match the active investigation.

## Duplicate and stale work

Detect:
- same case assigned to multiple workers;
- same case JSON processed repeatedly without state progression;
- stale response arriving after a new assignment;
- completed case re-entering the queue;
- worker retrying from an obsolete checkpoint.

A retry must resume from a verified checkpoint, not blindly replay the whole workflow.

## Acceptance criteria

- Concurrent attempts to claim one case result in exactly one successful owner.
- A stale token cannot write or release.
- Duplicate queue entries are deduplicated.
- Ambiguous side effects enter reconciliation, not blind retry.
- A case's final report contains only evidence bound to that case.
