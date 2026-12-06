# Google SecOps Browser Workflow Safeguards

## Scope

This guide applies when BAS automates Google SecOps case workflows. Verify current UI behavior and organizational authorization before changing production cases.

## Case identity

Use the canonical case identifier as the immutable `case_key`. Capture the identifier from the case context and verify it again before any consequential update.

Do not identify a case solely by list position, row number, browser tab index, or a stale page element.

## Investigation separation

For each case maintain an isolated context containing:
- case ID;
- worker/run/claim identifiers;
- alert and detection identifiers as observed;
- evidence references;
- current workflow stage;
- analyst notes and action history;
- finalization status.

Never merge evidence, entities, timeline events, or AI analysis payloads across cases. Clear or replace prior case state only after the new case identity has been verified.

## Manual actions

Treat assignment, closure, status changes, comments, containment, and other consequential actions as side effects.

- Use an explicit claim/authorization gate before execution.
- Record intended action and target case.
- Verify the case identity immediately before action.
- Execute once.
- Verify the resulting state in the application.
- If the result is ambiguous, stop and reconcile; do not repeat automatically.
- Keep manual-action ownership distinct from ordinary case viewing or triage.

## UI resilience

Avoid relying exclusively on fragile selectors, visual position, or fixed sleeps. Prefer verified page state and stable identifiers where supported by BAS and the current application. After navigation or modal changes, re-check the current case identity and expected page state.

Do not assume an element being visible means the backend operation completed.

## AI and evidence processing

Bind every AI request and response to the same `case_key`, `run_id`, and stage correlation ID. Reject late or mismatched responses. Keep raw evidence separate from transformed/AI-generated interpretation. Preserve source references and timestamps.

## Completion gate

Before marking a workflow complete, verify:
- intended case still open in the active context;
- required evidence processing completed;
- no unresolved requests or actions;
- report belongs to the same case;
- expected application state is confirmed;
- claim and session are released safely.
