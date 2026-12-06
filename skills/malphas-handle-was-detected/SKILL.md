---
name: malphas-handle-was-detected
description: Handle a Google SecOps case whose header text contains "was detected" (MALPHAS Handle_Was_Detected). Runs the ATP manual actions, fetches case details, and tags the case INVESTIGATE. Self-contained. Use only when the MALPHAS routing selects this handler for the open case, or the user explicitly asks to run it.
---

# MALPHAS: Handle "was detected" case

Ported from the BAS function `Handle_Was_Detected`. The BAS syntax is gone; this is the same order of operations written as UI steps for an agent with browser tools (Playwright MCP or computer use) and a signed-in Google SecOps session.

## Hard rules

- Use this only when the case header text contains "was detected" and the routing selected this handler. Never decide from the case name alone.
- Do not close, reopen, reassign, or change the verdict of the case. This handler never does any of that.
- Do not invent case facts, entities, comments, tags, or results. On any failure, stop, report which step failed, and wait. Do not improvise a workaround.
- Dismissing a dialog is never permission to close a case.
- Never claim a BAS function ran. You are doing the steps by hand in the UI.
- Verify the result of every consequential click (execute, apply tag) before moving on.

## Click policy

For every click: confirm the element is present and visible, click, confirm the expected change. Retry at most 2 times, but only for idempotent clicks. If it still can't be confirmed, stop and report. **Apply tag is never retried**: after clicking it once, check the result instead.

Prefer visible text and roles over the CSS selectors below. The selectors are the originals from BAS and are fallbacks only; the SecOps UI may have changed.

## Required configuration (fill in before first use)

The BAS source picked manual actions by list position, which is unsafe. Fill in the real labels, in the order they must run. **If any row is blank, stop and ask the user. Do not fall back to positions.**

| Run order | Original list position | Expected action label |
|---|---|---|
| 1 | 6 | (fill in) |
| 2 | 9 | (fill in) |
| 3 | 10 | (fill in) |
| 4 | 11 | (fill in) |
| 5 | 13 | (fill in) |
| 6 | 15 | (fill in) |

Search term used to filter the list: `ATP`.

## Steps

### 0. Preflight
1. Confirm the Case ID of the case open in SecOps. Tell the user the ID and the matched header text, and confirm it matches the case they intend to handle.
2. Stop if the case is already closed.
3. If a task-body dialog is open, dismiss it with its close control. If you can't dismiss it, stop.

### 1. Run the ATP manual actions
1. Open the case's **Manual actions** tab (fallback selector: `smp-tabs > :nth-child(1) > :nth-child(4) > :nth-child(3)`). Wait about 2 seconds.
2. Clear the search box (`sc-search-input > input`), then type `ATP`.
3. List the filtered action labels you see. Compare them with the configuration table. If any expected label is missing or ambiguous, stop.
4. **Approval gate:** show the user the ordered list of actions about to execute on this case and get an explicit yes. Executing manual actions can affect real systems.
5. For each row in the table, in order:
   1. Click the option whose label matches exactly.
   2. Click **Execute** (`uno-execute-button > button`).
   3. Wait for the action to finish loading, up to 300 seconds. If it times out or shows an error, stop and report. Do not run the next action.
   4. Pause a few seconds before the next one.

### 2. Get case details
1. Clear the search box, type `get case`.
2. Click the **Get case details** action in the filtered list. Check the label before clicking.
3. Open the case-details parameter dropdown and choose its **second** option. Read back the selected value and report it to the user.
4. Click **Execute** and wait up to 300 seconds for completion.
5. Collapse the manual action panel by clicking its header.

### 3. Tag the case INVESTIGATE
1. If the **Add tag** dialog is not already open, click the case's **Manage Tags** button (tag icon in `sc-cases-alert-tags`). The dialog can lag, so check once more and click the same button one more time only if it still hasn't opened.
2. Click the tag input, type `INVESTIGATE`.
3. Check that the first suggestion reads `INVESTIGATE` before selecting it. Press Enter and confirm an `INVESTIGATE` chip appears.
4. Click **Apply** once. Never click it twice.
5. If the dialog is still open afterward, check whether the tag was applied. If it was, close the dialog with its header close button. If it wasn't, stop and report.
6. Verify `INVESTIGATE` now appears on the case.

## Final report

Tell the user, step by step: Case ID, which actions ran and their outcome, the case-details parameter chosen, whether `INVESTIGATE` was applied and verified, and any step that failed. The skill ends here; it does not run any other workflow.

## Known limits

- Scope is only the steps above. The original BAS function also called other MALPHAS helpers after tagging (case summary, entity confirmation, Microsoft 365 Defender pending actions, investigator tagging). They are deliberately left out so this skill stands alone.
- The original ends with a stray, empty `Handle_Beacon_Manage_Tags_Only` section for a different sub-handler. It is not ported.
- Production use of the original route has not been verified.
