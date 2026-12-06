# Thread and Browser-Session Isolation

## Objective

Prevent cross-thread browser control and cross-case contamination in one BAS instance running multiple workers.

## Ownership model

Represent each worker assignment with:
- `run_id`: unique execution identifier;
- `worker_id`: stable logical worker identity;
- `case_key`: immutable case identifier;
- `claim_token`: unique token for this ownership period;
- `session_alias`: non-secret logical browser-session identifier;
- `lease_expires_at`: claim/session lease deadline;
- `state`: lifecycle state.

Never use a thread number alone as proof of ownership. A thread can restart or be reused. Ownership must be tied to a unique run and claim token.

## Session lifecycle

Use explicit states such as:
`UNALLOCATED → ALLOCATING → ACTIVE → DRAINING → CLOSED`
and failure states:
`QUARANTINED`, `EXPIRED`, `UNKNOWN`.

Rules:
1. Allocate a session to one worker.
2. Verify the session is usable before case work begins.
3. Do not share a page/tab or mutable browser state between workers.
4. A worker may reuse its own session only when the prior case is fully finalized and the session is reset to a known safe state.
5. On uncertain navigation, authentication, or page state, quarantine the session rather than handing it to another worker.
6. Release ownership only when the owner and claim token match.
7. Cleanup must be bounded and must not terminate another worker's session.

## Isolation boundaries

Audit the actual scope of:
- BAS global variables;
- thread variables;
- project variables;
- browser objects;
- cookies and local/session storage;
- tabs/windows;
- temporary files;
- queues and shared data;
- cached case JSON;
- AI request/response buffers.

If a value can be modified by more than one worker, it is shared mutable state and requires isolation or synchronization.

## Common contamination patterns

- A global `currentCase` overwritten by another worker.
- Reusing one browser object across concurrent threads.
- Reusing a shared JSON buffer while another worker parses it.
- A late response from case A being applied after the worker has moved to case B.
- A stale worker releasing a session now owned by a new worker.
- A retry continuing with stale page state or stale case details.

## Required defensive checks

Before every consequential browser or case operation:
- verify `run_id`, `worker_id`, `case_key`, and `claim_token`;
- verify session owner matches worker;
- verify current case identity still matches the assignment;
- reject callbacks/responses whose correlation identifiers do not match the active operation.

Use immutable per-worker/per-case data snapshots. Do not rely on a mutable global object as the source of truth.

## Safe handoff

A handoff requires:
1. current work finalized or explicitly cancelled;
2. outstanding requests drained or marked unknown;
3. browser state reset or session quarantined;
4. old ownership released using matching token;
5. new owner granted a fresh token;
6. new owner verifies session and case identity before use.

## Acceptance criteria

Run at least three concurrent workers against distinct safe test cases. Confirm:
- no shared session control;
- no cross-case data in logs or output;
- no duplicate manual action;
- no late response applied to a different case;
- each worker's cleanup affects only its own resources.
