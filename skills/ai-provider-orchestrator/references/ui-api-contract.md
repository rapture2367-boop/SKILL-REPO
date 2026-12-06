# Management UI & API contract

## Design principles

- Same-origin APIs under the app's existing auth
- UI shows metadata + health + usage — **never** raw secrets
- Match the application's existing settings/admin visual language
- One job per section: credentials list; add/rotate; defaults; usage

## REST shape (adapt to framework)

Base: `/api/ai-providers` (or existing API prefix).

### Providers catalog

`GET /api/ai-providers/catalog`

→ `{ providers: [{ id, label, authModes, fields[], supportsModelDiscovery, docsUrl? }] }`

### Credentials

`GET /api/ai-providers/credentials`  
Query: `providerId?`, `cursor?`, `limit?`  
→ `{ items: CredentialSummary[], nextCursor? }`

`GET /api/ai-providers/credentials/:id` → `CredentialSummary` (no secret)

`POST /api/ai-providers/credentials`  
Body:

```json
{
  "providerId": "openai",
  "label": "Production",
  "authMode": "api_key",
  "secret": "<user-entered once>",
  "baseUrl": null,
  "providerMetadata": {},
  "modelAllowlist": ["gpt-4o-mini"],
  "priority": 100,
  "setAsDefault": true
}
```

→ `201 CredentialSummary`  
Idempotency: prefer list-first; optional `Idempotency-Key` header.

`PATCH /api/ai-providers/credentials/:id`  
Partial update; omit `secret` to keep existing; if `secret` present → rotate + re-probe.

`DELETE /api/ai-providers/credentials/:id`  
→ `204` or `{ deleted: true }`; warn if defaults/jobs reference it (or block with `?force=true`).

### Probe & models

`POST /api/ai-providers/credentials/:id/probe`  
→ `{ status, latencyMs, message? }` with HTTP 200 even on AUTH_FAIL (structured validation).

`POST /api/ai-providers/credentials/:id/refresh-models`  
→ `{ models: [{ id, displayName }] }`

### Defaults & failover

`GET /api/ai-providers/settings`  
`PUT /api/ai-providers/settings`

```json
{
  "defaultCredentialId": "...",
  "defaultModel": "gpt-4o-mini",
  "failoverCredentialIds": ["...", "..."]
}
```

### Usage

`GET /api/ai-providers/usage?from=&to=&groupBy=day|provider|model|credential`  
→ aggregates without secrets.

### Inference façade (optional)

If product features should not call vendors directly:

`POST /api/ai/complete` / `POST /api/ai/stream`  
Body includes messages/model; server resolves credentials via orchestrator.

## CredentialSummary fields

`id`, `providerId`, `label`, `authMode`, `hasCredential`, `lastFour`, `baseUrlHost?`, `modelAllowlist`, `priority`, `isDefault`, `status`, `lastProbeAt`, `lastProbeStatus`, `consecutiveFailures`, `expiresAt`, `updatedAt`

## UI screens

1. **Providers** — catalog cards/rows with “Connected” / “Not configured”
2. **Add credential** — provider-specific form (key, optional base URL, label); submit → probe → show result
3. **Credential detail** — rotate, disable, delete, refresh models, allowlist, priority
4. **Defaults** — default provider/model + ordered failover list
5. **Usage & health** — tokens, estimated cost, latency, failing credentials

### UX rules

- Secret inputs: `type=password`, no copy-out of server secrets, clear field after successful save
- Test connection button always available when `hasCredential`
- Destructive delete requires confirm; mention dependent defaults
- Empty state explains that keys live on the server and survive deploy

## Permissions mapping

| Action | Minimum role |
|--------|--------------|
| View catalog | any authenticated (or public app policy) |
| List own credentials | owner |
| Create/rotate/delete | owner or admin |
| Set tenant default | tenant admin |
| View tenant usage | tenant admin / analyst |
| Call inference | users granted “use AI” |

Wire to the app's existing auth middleware; do not invent a parallel login.
