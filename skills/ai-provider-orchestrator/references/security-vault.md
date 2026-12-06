# Security & Credential Vault

## Goals

- Secrets durable on the **hosted** backend after public deploy
- Encryption at rest; plaintext only in process memory during outbound provider calls
- Multi-user / multi-tenant isolation with fail-closed authorization
- Zero raw secrets in UI, logs, traces, backups exports, or agent chat

## Master key

- Load from platform secret / env by name, e.g. `AI_VAULT_MASTER_KEY` (32+ byte random; prefer base64 or hex encoding).
- Never commit the value. Document the **name** in deploy README / environment.json comments.
- Support `AI_VAULT_KEY_VERSION` (integer). Ciphertext rows store the version used to encrypt.
- Rotation: decrypt with old version → encrypt with new → update row → bump default version. Provide a maintenance job; do not require downtime if dual-decrypt is supported.

## Encryption scheme (recommended baseline)

Use a standard AEAD construction; do not invent crypto.

- Algorithm: **AES-256-GCM** (or libsodium secretbox equivalent)
- Per-secret random **IV/nonce**; store beside ciphertext
- Optional AAD: `credentialId|providerId|ownerId` to bind ciphertext to row identity
- Store: `ciphertext`, `nonce`, `keyVersion`, `authTag` (if not concatenated)

Example envelope (informative):

```json
{
  "v": 1,
  "keyVersion": 3,
  "alg": "aes-256-gcm",
  "nonce": "<base64>",
  "ct": "<base64>"
}
```

## API / UI exposure rules

| Allowed | Forbidden |
|---------|-----------|
| `hasCredential: true` | Full API key |
| `lastFour: "ab12"` | Decrypted secret in any JSON |
| `configured: boolean` | Vault master key |
| Probe status enums | Authorization header values in logs |

Create/update accept the secret **once** over TLS on a write endpoint; subsequent GET/list omit it. Rotation uses PATCH/PUT with a new secret field; omitted secret means “keep existing”.

## Authorization

- **Manage** (create/rotate/delete/set-default): owner or role `ai_provider_admin` (map to existing RBAC).
- **Use** (inference): owner, shared tenant members per policy, or service accounts explicitly granted.
- **View usage**: same scope as manage, or a read-only analyst role if the product has one.
- Always filter by `ownerType/ownerId` (or tenant) in SQL — do not rely on UI hiding alone.
- Cross-tenant credential ids in requests → `404` or `403` (prefer 404 to avoid id oracle).

## Isolation tests (required)

- User A creates key; User B list returns empty / no row; User B inference with A's id fails.
- Tenant admin can manage tenant-scoped keys; cannot read other tenants.
- System/bootstrap keys: only server roles; never returned to browsers.

## Probe safety

- Prefer `GET /models` or equivalent cheap list over long completions.
- If completion is required: `max_tokens: 1`, tiny prompt, hard timeout (e.g. 10–20s).
- Rate-limit probe endpoints per user to prevent key-burning abuse.
- Distinguish `AUTH_FAIL` (401/403) from `TRANSIENT` (429/5xx/network) from `MISCONFIG` (bad baseUrl).

## Logging & observability

- Structured logs: `credentialId`, `providerId`, `model`, `latencyMs`, `statusCode`, `errorClass`.
- Scrub middleware for `authorization`, `x-api-key`, `api-key`, `proxy-authorization`.
- Traces: never attach request/response bodies that may echo secrets.

## Anti-patterns

- Base64 “encryption”
- Single global API key shared by all customers in a multi-tenant SaaS
- Storing keys in frontend env (`NEXT_PUBLIC_*`, `VITE_*`)
- Relying solely on Google AI Studio / browser API keys for production
- Writing secrets into git, screenshots, or issue trackers
