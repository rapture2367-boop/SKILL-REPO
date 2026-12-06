# Architecture — AI Provider Orchestrator

## Logical components

```text
┌─────────────┐     same-origin      ┌──────────────────────────┐
│ Management  │ ───────────────────► │ Credentials API + RBAC   │
│ UI          │ ◄── metadata only ── │                          │
└─────────────┘                      └────────────┬─────────────┘
                                                  │
┌─────────────┐     existing auth    ┌────────────▼─────────────┐
│ Product AI  │ ───────────────────► │ Orchestrator / Router    │
│ features    │ ◄── normalized out ─ │  defaults · failover     │
└─────────────┘                      └────────────┬─────────────┘
                                                  │
                     ┌────────────────────────────┼────────────────────────────┐
                     ▼                            ▼                            ▼
              ┌─────────────┐              ┌─────────────┐              ┌─────────────┐
              │ Vault       │              │ Adapters    │              │ Usage +     │
              │ (encrypt)   │              │ + probes    │              │ health store│
              └──────┬──────┘              └─────────────┘              └─────────────┘
                     ▼
              ┌─────────────┐
              │ Database    │
              └─────────────┘
```

## Request flow (inference)

1. Product feature calls `orchestrator.complete|stream(request, actor)`.
2. Resolve **scope** (user / tenant / workspace) from existing auth.
3. Resolve **route**: explicit credential/model → user default → tenant default → system default.
4. Build ordered **candidate list** (primary + failover keys / providers).
5. For each candidate: skip if UNCONFIGURED or circuit OPEN; decrypt secret in memory; call adapter.
6. On AUTH_FAIL: mark health, try next. On TRANSIENT: bounded retry then next. On success: record usage; return normalized response.
7. If all fail: return structured error with attempt trail (provider ids + status codes only).

## Credential record (logical)

| Field | Notes |
|-------|-------|
| `id` | Opaque server id |
| `ownerType` / `ownerId` | user \| tenant \| system |
| `providerId` | Registry key (`openai`, `anthropic`, `gemini`, `groq`, `deepseek`, `azure_openai`, `openai_compatible`, …) |
| `label` | Display name (“Prod”, “Backup”) |
| `authMode` | `api_key` \| `base_url_key` \| `metadata` \| `oauth_client` \| `proxy_headers` |
| `secretCiphertext` | Vault blob; never selected in list APIs |
| `secretLastFour` | UI hint |
| `keyVersion` | Vault key rotation epoch |
| `baseUrl` | Optional; required for Azure / custom |
| `providerMetadata` | Non-secret JSON (region, deployment map, role ARN refs) |
| `modelAllowlist` | Empty = use discovered/default pack per product policy |
| `priority` | Lower = preferred within same provider |
| `isDefault` | At most one default per scope (+ optional per-provider default) |
| `status` | `active` \| `disabled` \| `expired` \| `revoked` |
| `lastProbeAt` / `lastProbeStatus` / `consecutiveFailures` | Health |
| `expiresAt` / `rotationDueAt` | Optional monitoring |
| `createdBy` / `updatedAt` | Audit |

## Usage event (logical)

`id`, `actorId`, `credentialId`, `providerId`, `model`, `inputTokens`, `outputTokens`, `estimatedCostUsd`, `latencyMs`, `success`, `errorClass`, `requestId`, `createdAt`.

Cost: use a versioned price table in code or DB; if unknown, store tokens and `estimatedCostUsd = null`.

## Precedence for “default model”

1. Request override (if permission allows)
2. User default credential + model
3. Tenant / workspace default
4. System / env bootstrap credential
5. Fail with `NO_PROVIDER_CONFIGURED`

## Integration strategy for existing apps

- Introduce `AiOrchestrator` (name as fits) as the **only** new dependency for product features.
- Keep old env-based clients as a **bootstrap fallback** behind a feature flag for one release, then remove once vault has at least one healthy credential in each environment.
- Do not duplicate streaming protocols — wrap existing response shapes when possible.
