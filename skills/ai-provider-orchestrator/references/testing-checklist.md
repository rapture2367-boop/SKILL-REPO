# Testing checklist

Automated coverage is requirement #12. Prefer the app's existing test stack (Jest, Vitest, Pytest, Playwright, etc.).

After these tests pass, run the **mandatory safety check** in [safety-check.md](safety-check.md) (`scripts/safety-check.sh` / `scripts/safety_check.py`). Tests alone are not enough to ship.

## Unit

- [ ] Vault encrypt → decrypt round-trip
- [ ] Vault decrypt fails closed on tampered ciphertext / wrong AAD
- [ ] `lastFour` derived correctly; plaintext never appears in serializers
- [ ] Adapter `validateConfig` rejects missing baseUrl when required
- [ ] Circuit breaker transitions CLOSED → OPEN → HALF_OPEN → CLOSED
- [ ] Failover order skips OPEN / disabled / expired
- [ ] Cost estimator handles unknown models (`null` cost)

## API integration (test DB)

- [ ] Create credential stores ciphertext only
- [ ] GET/list never include secret or envelope plaintext
- [ ] PATCH without secret keeps old ciphertext
- [ ] PATCH with secret rotates and updates `lastFour`
- [ ] DELETE removes row; default settings clear or block
- [ ] Probe AUTH_FAIL on deliberately wrong key (recorded fixture / mock upstream)
- [ ] Probe AUTH_OK on mock upstream 200
- [ ] Model refresh persists snapshot
- [ ] Usage row written on successful complete
- [ ] User B cannot GET/PATCH User A's credential id
- [ ] Unauthenticated requests rejected

## Persistence / deploy realism

- [ ] Create credential → **restart process** → inference still resolves key (proves DB vault, not memory)
- [ ] Migrations apply on empty database
- [ ] Migrations apply on database that already has product tables
- [ ] App boots when vault master key present; fails clearly when missing in production mode

## Failover

- [ ] Primary AUTH_FAIL → secondary success
- [ ] Primary TRANSIENT with retries exhausted → secondary
- [ ] All candidates fail → structured error with attempt trail
- [ ] Mid-stream failure after tokens emitted does not silently switch providers (unless explicitly designed)

## UI / e2e

- [ ] Open settings → add provider → paste key in UI (test secret from env in CI, not in repo) → save → sees `lastFour` + healthy probe
- [ ] Set default model → product AI feature uses it
- [ ] Rotate key → old key rejected by mock → new key works
- [ ] Delete key → feature shows configure prompt
- [ ] Second user session cannot see first user's providers

## Security regression

- [ ] Response scrubber: no `sk-` / key-shaped strings in JSON fixtures from list endpoints
- [ ] Logs from a probed request contain no Authorization material (assert on captured log sink)
- [ ] `NEXT_PUBLIC_` / `VITE_` bundles do not embed vault master key

## CI notes

- Mock upstream providers by default (MSW, nock, httpx mock, WireMock).
- Optional nightly job with real keys from CI secret store — never print them.
- Tag tests that need `AI_VAULT_MASTER_KEY` so local runs can generate an ephemeral key.
