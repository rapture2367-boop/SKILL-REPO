# Safety check (mandatory gate)

**Do not mark the implementation complete, open a “done” PR description, or tell the user it is production-ready until this safety check passes.**

Run after Phase D tests. Prefer the automated script:

```bash
# from repo root; paths are illustrative — point at the app tree you changed
bash <skill>/scripts/safety-check.sh .
# or
python <skill>/scripts/safety_check.py .
```

Then complete every manual item below that the script cannot prove. Record PASS / FAIL / N/A with evidence (command output, test name, file:line).

## S1 — Secret surface (blockers)

| ID | Check | Pass criteria |
|----|-------|---------------|
| S1.1 | No provider API keys in git diff | Diff has no `sk-`, `sk-ant-`, `AIza`, `gsk_`, `xai-`, or vault master key material |
| S1.2 | No secrets in chat / PR body | Agent transcript and PR description contain only secret **names**, never values |
| S1.3 | No `NEXT_PUBLIC_*` / `VITE_*` / `EXPO_PUBLIC_*` / `PUBLIC_*` holding provider keys or vault master key | Client env only has non-secret flags |
| S1.4 | Browser storage audit | No code writes API keys to `localStorage`, `sessionStorage`, IndexedDB, or cookies as source of truth |
| S1.5 | List/GET credential APIs | Response fixtures and OpenAPI examples omit `secret`, ciphertext, and full keys; only `hasCredential` / `lastFour` |

## S2 — Vault & crypto (blockers)

| ID | Check | Pass criteria |
|----|-------|---------------|
| S2.1 | Encryption is real AEAD | AES-256-GCM (or equivalent); not Base64, not reversible “obfuscation” |
| S2.2 | DB columns | Secrets stored as ciphertext (+ nonce / keyVersion); no plaintext key column |
| S2.3 | Master key sourcing | Loaded from platform secret / env **by name**; missing key fails closed in production |
| S2.4 | Decrypt scope | Plaintext exists only in memory for the outbound call; not cached in Redis/logs unencrypted |
| S2.5 | Persist after restart | Create credential → restart → inference still works (proves hosted vault, not process memory / browser) |

## S3 — AuthZ isolation (blockers for multi-user apps)

| ID | Check | Pass criteria |
|----|-------|---------------|
| S3.1 | Cross-user read | User B cannot list/get User A’s credentials |
| S3.2 | Cross-user use | User B cannot infer using User A’s `credentialId` |
| S3.3 | Cross-user mutate | User B cannot rotate/delete User A’s credentials |
| S3.4 | Tenant boundary | Tenant admin cannot access another tenant’s vault rows |
| S3.5 | Unauthenticated | Management and inference façade reject anonymous callers per product policy |

## S4 — Runtime fail-closed (blockers)

| ID | Check | Pass criteria |
|----|-------|---------------|
| S4.1 | Bad key | Probe / complete returns structured AUTH_FAIL; no silent success |
| S4.2 | Missing vault key | Production boot or first encrypt/decrypt errors clearly; does not fall back to plaintext |
| S4.3 | Unknown ownership | Orchestrator refuses rather than picking a global shared key |
| S4.4 | Circuit OPEN | Unhealthy credentials are skipped; no infinite retry storms |
| S4.5 | Probe budget | Connectivity test is cheap (`models.list` or `max_tokens: 1`) with timeout + rate limit |

## S5 — Logging & observability (blockers)

| ID | Check | Pass criteria |
|----|-------|---------------|
| S5.1 | Header scrubbing | Logs/traces never contain `Authorization`, `x-api-key`, `api-key`, proxy auth values |
| S5.2 | Body scrubbing | Error handlers do not dump upstream bodies that may echo keys |
| S5.3 | Attempt trail | Failover logs provider/credential **ids** and status classes only |

## S6 — Deploy & production path (blockers)

| ID | Check | Pass criteria |
|----|-------|---------------|
| S6.1 | Not studio-only | Production path does not depend on Google AI Studio / browser-only keys |
| S6.2 | Not local-`.env`-only | Hosted deploy documents and loads `AI_VAULT_MASTER_KEY` (or equivalent) from the platform secret store |
| S6.3 | Migrations | Vault tables apply cleanly; rollback noted |
| S6.4 | Public client bundle | Built assets grep clean for key-shaped strings and master key env values |

## S7 — Product safety (should-pass; justify N/A)

| ID | Check | Pass criteria |
|----|-------|---------------|
| S7.1 | Existing AI features | Smoke the previous happy path; no unintended provider lock-in |
| S7.2 | Delete guards | Deleting a credential in use as default warns or requires force |
| S7.3 | BYOK ephemeral | Per-request keys are not persisted unless user opts in |
| S7.4 | Cost / abuse | Probe and complete endpoints are authenticated and rate-limited |

## Exit criteria

```text
BLOCKERS (S1–S6): all PASS or justified N/A with owner approval
S7: all PASS or explicit residual-risk note in the Phase E report
Script safety-check: exit code 0 (or failures waived in writing by the user)
```

Any FAIL on S1–S6 → **stop**; fix before claiming production-ready.
