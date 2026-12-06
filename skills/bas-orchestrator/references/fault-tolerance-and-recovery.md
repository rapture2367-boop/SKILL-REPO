# Fault Tolerance, Recovery, and Cleanup

## Objective

Recover from isolated failures without corrupting cases or disrupting healthy workers.

## Failure classes

Classify failures as:
- transient network;
- endpoint throttling;
- application 5xx;
- authentication/authorization;
- browser/session failure;
- malformed or incomplete data;
- case ownership conflict;
- worker crash;
- AI provider unavailable/quota;
- persistence failure;
- unknown external-action outcome.

Choose recovery based on class. Do not treat all errors as retryable.

## Timeouts

Every operation needs:
- explicit timeout;
- cancellation or abandonment behavior;
- cleanup behavior;
- final outcome classification.

After timeout, determine whether the external operation completed. If this cannot be established, mark `UNKNOWN_OUTCOME` and reconcile before retrying.

## Worker heartbeat and leases

Workers should periodically renew ownership leases while active. A lease expiry alone does not prove the worker is dead; verify worker health and external side effects before reclaiming.

A new owner must receive a new claim token. Late work from the old owner must be rejected.

## Recovery sequence

1. Stop new work for the affected worker/session.
2. Preserve logs and correlation identifiers.
3. Determine whether an external action may have completed.
4. Validate case claim and session ownership.
5. Quarantine uncertain browser sessions.
6. Reconcile case state with the source application.
7. Resume from the last verified checkpoint or mark for human review.
8. Release only resources still owned by the recovering worker.
9. Record recovery reason and result.

## Cleanup

Use a bounded cleanup path for:
- browser/session;
- pending requests;
- temporary files;
- claim leases;
- in-memory case state;
- telemetry buffers.

Cleanup failure should be visible and should not silently transfer ownership.

## Restart policy

Prefer worker-level recovery over full BAS-instance restart. Restart the instance only when evidence shows shared process-level failure or the platform requires it. Before restart, persist recoverable state and identify in-flight non-idempotent actions.

## Human escalation

Require human review when:
- manual action outcome is unknown;
- evidence integrity is questionable;
- ownership cannot be re-established;
- authentication or access policy changed;
- retry could duplicate a consequential action.
