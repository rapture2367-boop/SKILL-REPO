---
name: ai-provider-integration
description: Design and operate multi-provider LLM credential integrations without vendor lock-in. Covers registry shapes, auth modes, secret hygiene, CRUD lifecycle, scoping, health probes, and failover. Use when adding AI providers, rotating keys, wiring OpenAI-compatible endpoints, Azure/Bedrock/Vertex-style metadata auth, proxy headers, or provider health/failover.
metadata:
  author: marax
  version: "1.0"
  source_note: Distilled from public LLM-provider integration skill patterns; no vendor CLI or account APIs required.
---

# AI Provider Integration (vendor-agnostic)

Use this skill for **application-owned** LLM provider wiring. Do not depend on a third-party observability platform CLI, account-scoped “AI integration” IDs, or vendor-specific profile files.

**Full product implementation** (encrypted vault, management UI, multi-key failover, usage metering, multi-user isolation, deploy persistence, e2e tests): use the companion skill **`ai-provider-orchestrator`** instead. This file remains the short concepts / auth-mode reference.

**Which model to call, how to score it, and how to fall back** across providers: use **`ai-model-selector`**. That skill is project-agnostic. An SDK abstraction is optional and must not force traffic through a hosted AI gateway.

## Concepts

| Concept | Meaning |
|---------|---------|
| **Provider** | An LLM backend (OpenAI, Anthropic, Gemini, Azure OpenAI, Bedrock, Vertex, Groq, Cursor, custom OpenAI-compatible proxy, etc.) |
| **Credential record** | Stored auth material for one provider, never returned in full to the browser |
| **Model allowlist** | Explicit models/deployments the credential may call; empty/null only when the product intentionally allows all |
| **Auth mode** | How the server authenticates to the provider |
| **Scope** | Which tenants, spaces, or roles may use the credential |
| **Health / probe** | Non-destructive connectivity check that classifies auth vs transient failure |
| **Failover** | Ordered fallback across healthy, configured providers |

## Auth modes (broad patterns)

1. **API key / bearer** — `Authorization: Bearer <key>` or provider-specific header (`x-api-key`, `api-key`). Store as env or vault secret; reference `$PROVIDER_API_KEY`, never paste into chat or logs.
2. **Base URL + key** — Azure OpenAI, LiteLLM, NIM, and custom OpenAI-compatible gateways need a public `baseUrl` plus optional key. Validate host reachability before saving.
3. **Cloud metadata (no API key)** — Bedrock-style IAM assume-role (`role_arn`, optional `external_id`); Vertex-style project/location/service-account binding. Persist structured metadata JSON, not long-lived keys in chat.
4. **Proxy with custom headers** — Forward traffic through a corporate proxy; pair explicit auth type with header map; never echo header values in UI or agent transcripts.
5. **OAuth2 client credentials** — Client id/secret exchanged for short-lived tokens; rotate secrets the same way as API keys.

## Secret hygiene (mandatory)

- Never ask the user to paste secrets into the coding-agent chat.
- Never read `.env` or search the filesystem for keys unless the user explicitly points at a local path they control.
- Prefer: user exports `$OPENAI_API_KEY` (etc.) in **their** terminal → app/CLI reads the env var by name.
- UI/API responses expose only `configured: boolean`, `lastFour`, or `hasCredential` — never the raw secret.
- Deletion of a credential is permanent; warn when downstream evaluators/jobs reference it.
- Prefer scoped service keys over personal user keys for automation.

## Lifecycle design (CRUD)

```
list → get → create (idempotent prefer list-first) → update (partial) → delete (confirm / force)
```

Rules that travel across products:

- **List before create** so duplicates are not the default path.
- **Partial update** — omitted fields stay unchanged; model lists that are passed replace the previous allowlist.
- **Provider immutability (optional hard rule)** — if auth shape differs radically between providers, delete+recreate instead of in-place provider swap.
- **Pagination** — `limit` + opaque `cursor` for large tenant inventories.
- **Stable IDs** — opaque server IDs for downstream references (evaluators, jobs, routes); names are display-only and may require a tenant/space qualifier.

## Provider shape checklist

When adding a provider adapter, capture:

| Field | Why |
|-------|-----|
| `id` / enum | Stable routing key |
| `label` / role | UI + failover priority |
| `authMode` | Chooses validation path |
| `envVarNames[]` | Documented bootstrap; never values |
| `baseUrl?` | Azure / custom / proxy |
| `providerMetadata?` | IAM/GCP JSON without secrets in logs |
| `defaultModels[]` and/or `modelNames[]` | At least one model source required |
| `functionCallingEnabled?` | Tool-use capability gate |
| `probeMethod` | How health is proven (`models.list`, `GET /v1/models`, SDK call) |
| `scoping[]` | Tenant/space ACLs |

## Model-source rule

Most hosts reject create when **no models are available**. Require either:

- a provider default-model pack (`enableDefaultModels`), or
- one or more explicit `--model-name` / deployment names (Azure deployments are not the public model catalog).

Exceptions exist for some gateway providers that discover models dynamically — document them explicitly.

## Operational troubleshooting map

| Symptom | Likely cause | Agent response |
|---------|--------------|----------------|
| 401 / Unauthorized | Missing/wrong key or wrong tenant scope | Inspect config presence; instruct user to rotate env var outside chat |
| DNS / base URL reject | Bad Azure/custom host | Fix `baseUrl`; do not retry blindly |
| `hasCredential: false` after create | Persist failed | Re-run update with env-var-backed secret |
| Upstream 429 / 5xx | Transient | Bounded retry with backoff; do not treat as missing key |
| Circuit OPEN | Repeated probe failures | Fail over; keep last known-good key |
| Delete blocked / orphan jobs | Downstream refs | List dependents; require confirm |

## Design techniques worth copying into an app

1. **Registry + priority order** — single source of truth for labels, defaults, probe methods, failover rank.
2. **Server-side credentials only** — browser talks same-origin management APIs; never holds provider keys.
3. **Validation ≠ transport errors** — upstream auth failures return structured validation results (200 with `status: error`) so UI never confuses “route missing” with “key bad”.
4. **Optimistic concurrency** — `expectedUpdatedAt` / etag on rotate to prevent stomping another instance.
5. **Shared store hydration** — multi-instance hosts hydrate keys from a shared DB/vault before answering “not configured”.
6. **Health with circuit breaker** — CLOSED / OPEN / HALF_OPEN around probes; record latency samples.
7. **Explicit failover strategy** — ordered providers, skip UNCONFIGURED / OPEN, log each attempt without secrets.
8. **OpenAI-compatible custom endpoints** — treat `baseUrl` as a first-class provider type for proxies and internal gateways.
9. **Metadata auth adapters** — separate code path from API-key adapters so Bedrock/Vertex do not fake empty keys.
10. **Fail closed** — if ownership, vault, or auth gate is uncertain, refuse the call.

## Anti-patterns (do not adopt)

- Vendor CLI (`ax` / platform profiles) as the only way to manage app credentials.
- Account-global integrations with opaque base64 platform IDs when the app already has its own tenant model.
- Asking agents to create cloud credentials by pasting keys into chat.
- Logging request headers that may contain `Authorization` or proxy secrets.
- Mixing “management API 404” with “upstream provider 404” in one error channel.

## When working in this repository

Prefer the existing MARAX surfaces:

- Registry / health: `src/utils/aiProviderRegistry.ts`
- Server settings / guards / resolver: `src/server/aiProvider*.ts`
- Management UI: `src/components/aiProviderManagement/`
- Integration modal: `src/components/AIProviderIntegrationModal.tsx`

Extend those patterns instead of introducing a third-party AI-integration control plane.
