---
name: ai-provider-orchestrator
description: Inspect an existing application and implement a complete AI Provider Orchestrator and Credential Vault — encrypted API-key vault, provider onboarding, model discovery, connectivity tests, multi-key failover, usage/cost monitoring, multi-user isolation, management UI, DB persistence, e2e tests, and a mandatory safety check gate — without rebuilding or breaking existing AI features. Use when adding provider management, API key vaults, BYOK, provider failover, model routing, or production-ready LLM credential storage that must work after public deployment (never browser-only or local-.env-only).
license: MIT
metadata:
  author: marax
  version: "1.1"
  capability: "AI PROVIDER ORCHESTRATOR & CREDENTIAL VAULT"
  supersedes_partial: "ai-integrated-api-backend (marketplace); complements ai-provider-integration"
---

# AI Provider Orchestrator & Credential Vault

## Mission

Implement a **complete, production-ready provider management module** inside the **existing** application: backend, frontend, database, provider adapters, security controls, deployment config, and automated tests.

Do **not** rebuild the product. Do **not** break working AI calls. Extend what exists; introduce a vault + orchestrator only where missing.

This skill is the full engineering playbook. For auth-mode vocabulary only, see the lighter companion skill `ai-provider-integration` if present. Prefer **this** skill whenever the user wants vault UI, persistence, failover, usage metering, or deployable credentials.

## When to use

- User asks for AI provider management, API key vault, BYOK, multi-provider routing, or failover
- App works in a studio/dev env but credentials must survive **public hosted deployment**
- Need management UI + encrypted server-side secrets + health probes + cost/usage
- Need multi-user / multi-tenant credential isolation

## Non-negotiable rules

1. **Server-side vault only.** Provider secrets persist in the hosted backend (encrypted at rest). Never rely on browser `localStorage` / IndexedDB / client memory as the source of truth. Never require the developer's local `.env` for production inference.
2. **Never ask for secrets in chat.** Instruct the user to enter keys in the app UI or inject via their own secret manager / env → server bootstrap. Responses expose `configured`, `lastFour`, `hasCredential` — never raw keys.
3. **Inspect before writing.** Discover existing AI clients, env vars, routes, and settings screens. Preserve call sites; route them through the orchestrator behind a stable interface.
4. **Fail closed.** Uncertain ownership, missing vault key, or failed auth → refuse the call. Do not silently fall back to a teammate's key or a global shared secret across tenants.
5. **Validation ≠ transport.** Bad keys return structured validation results. Do not conflate “route 404” with “upstream 401”.
6. **No secret logging.** Redact Authorization headers, `x-api-key`, proxy headers, and vault ciphertext from logs, traces, and agent transcripts.
7. **Idempotent migrations.** Schema changes are versioned and safe to re-run. Deploy config includes the vault master-key reference (name only), not its value.
8. **Tests prove hosted behavior.** At least one automated path asserts credentials round-trip through the server store (not mocks that skip persistence).
9. **Safety check is mandatory.** Never call the work production-ready until [references/safety-check.md](references/safety-check.md) passes (script + manual gate). Any S1–S6 FAIL blocks ship.

## Capability checklist (must ship)

| # | Capability | Done when |
|---|------------|-----------|
| 1 | Provider onboarding + API key registration | Admin/user can add a provider credential via UI/API |
| 2 | Encrypted credential vault | Secrets encrypted at rest; decrypt only on server for outbound calls |
| 3 | Automatic model discovery | Adapter lists models (or documents static pack + allowlist) |
| 4 | Connectivity / auth testing | Probe classifies AUTH_OK / AUTH_FAIL / TRANSIENT without spending large tokens |
| 5 | Default provider + model selection | Per-user and/or per-tenant defaults; clear precedence |
| 6 | Multiple API keys per provider | Named credentials; priority order; rotate without downtime |
| 7 | Intelligent fallback / failover | Ordered chain; skip UNCONFIGURED / circuit OPEN; log attempts sans secrets |
| 8 | Usage, token, cost monitoring | Persist tokens in/out, estimated cost, latency, provider, model, credential id |
| 9 | Credential health + expiration | Last probe status, consecutive failures, optional expiry/rotation due date |
| 10 | Production DB + deploy config | Migrations + vault key via platform secrets; works after public deploy |
| 11 | Multi-user isolation + permissions | Row-level ownership / tenant scope; RBAC on manage vs use |
| 12 | Automated e2e tests | API + UI (or API contract) tests covering vault CRUD, probe, failover, isolation |
| 13 | **Safety check** | `scripts/safety-check.sh` or `scripts/safety_check.py` exit 0 **and** [references/safety-check.md](references/safety-check.md) S1–S6 all PASS |

Read [references/architecture.md](references/architecture.md), [references/security-vault.md](references/security-vault.md), [references/adapters-failover.md](references/adapters-failover.md), [references/ui-api-contract.md](references/ui-api-contract.md), [references/testing-checklist.md](references/testing-checklist.md), and [references/safety-check.md](references/safety-check.md) when implementing the matching slice. Use [assets/schema-template.sql](assets/schema-template.sql) as a starting schema (adapt to the app's ORM).

## Required workflow

### Phase A — Discover (no feature code yet)

Inventory the app and write a short plan before mutating:

1. Stack: language, framework, ORM/DB, auth model, deploy target.
2. Existing AI surfaces: SDKs, env var names (names only), chat/completion routes, streaming.
3. Existing settings/admin UI patterns and API auth.
4. Secret handling today: `.env`, platform secrets, none.
5. Multi-tenancy: user ids, orgs, workspaces, roles.
6. Gaps vs the checklist above.

**Stop and confirm the plan** with the user if the app already has a partial vault or a conflicting AI gateway — unless they already ordered a full replace.

### Phase B — Design

Document (in the PR / chat summary):

- Target module boundaries (vault, registry, router, adapters, usage, UI)
- Data model (credentials, models, usage events, health)
- Auth modes to support first (start with API-key providers the app already uses; add Azure/custom baseUrl and metadata auth as needed)
- Default + failover policy
- Permission matrix (who can create / rotate / delete / use / view usage)
- Migration and rollback plan
- How existing call sites keep working (wrapper or gradual cutover)

### Phase C — Implement (order matters)

1. **Vault crypto + DB migrations** — master key from env/platform secret by **name**; ciphertext + `keyVersion` + `lastFour` columns.
2. **Provider registry** — stable provider ids, labels, auth modes, probe methods, default model packs.
3. **Credential CRUD API** — list/get/create/update/delete; never return secret material; support multiple keys per provider.
4. **Adapters** — normalize chat/completions (+ stream if the app streams); OpenAI-compatible custom `baseUrl` as a first-class type.
5. **Model discovery** — `listModels` on save and on demand; merge with allowlist.
6. **Health probes + circuit breaker** — CLOSED / OPEN / HALF_OPEN; record latency.
7. **Orchestrator / router** — resolve default → primary credential → failover chain; attach usage metering.
8. **Management UI** — onboard, test connection, set default, rotate/delete, view health and usage; same-origin APIs only.
9. **Wire existing AI features** through the orchestrator without changing product UX.
10. **Deploy config** — document required secret names (`AI_VAULT_MASTER_KEY`, provider bootstrap keys if any); ensure hosted runtime loads them.

### Phase D — Validate

Run through [references/testing-checklist.md](references/testing-checklist.md). Minimum bar:

- Create credential → restart server → inference still works (proves persistence)
- Probe fails closed on bad key; succeeds on good key
- Failover skips unhealthy credential
- User A cannot read or use User B's credentials
- UI never receives raw API keys
- Migration applies cleanly on empty and existing DBs

### Phase E — Safety check (blocking)

**Required. Do not skip. Do not mark done on FAIL.**

1. Run the automated scanner from the skill directory against the app root:
   ```bash
   bash scripts/safety-check.sh /path/to/app
   # or
   python3 scripts/safety_check.py /path/to/app
   ```
2. Walk every row in [references/safety-check.md](references/safety-check.md) (S1–S7). Record PASS / FAIL / N/A with evidence.
3. **Ship rule:** all S1–S6 blockers PASS (or justified N/A with user approval). Script exit code must be `0` unless the user explicitly waives a finding in writing.
4. On any S1–S6 FAIL: fix, re-test, re-run the safety check. Do not proceed to “done”.

### Phase F — Report

Deliver: files changed, schema, secret names to configure (not values), how to open the management UI, test evidence, **safety-check results (S1–S7 table)**, residual risks, rollback steps.

## Target module map (adapt names to the repo)

```text
<app>/
  <server>/ai-provider/
    registry.ts|py          # provider catalog + defaults
    vault.ts|py             # encrypt/decrypt, never log plaintext
    credentials.repo.*      # persistence
    adapters/               # openai, anthropic, gemini, groq, deepseek, azure, openai-compatible, …
    probe.*                 # connectivity tests
    router.*                # default selection + failover
    usage.*                 # tokens / cost / latency
    permissions.*           # isolation + RBAC
    routes.*                # management + inference façade
  <web>/ai-provider/
    ProviderSettings.*      # management UI
    components/             # forms, health badges, usage charts (no cards-for-decoration if product forbids)
  migrations/               # vault tables
```

If the repo already has MARAX-style paths (`src/server/aiProvider*.ts`, `src/components/aiProviderManagement/`), **extend those** instead of inventing a parallel tree.

## Provider coverage (minimum viable set)

Ship adapters the app actually needs; do not boil the ocean. Prefer this order when greenfielding:

1. Providers already used in the codebase
2. OpenAI + OpenAI-compatible (`baseUrl`)
3. Anthropic, Google Gemini, Groq, DeepSeek
4. Azure OpenAI (deployment names ≠ public model ids)
5. Metadata auth (Bedrock / Vertex) only when required

Each adapter must expose: `authMode`, `validateConfig`, `listModels` (or static pack), `probe`, `complete` / `stream`, normalized usage.

## Secret & deploy contract

| Concern | Rule |
|---------|------|
| Vault master key | Platform secret / env **name** `AI_VAULT_MASTER_KEY` (or app-equivalent); generate once; rotate with `keyVersion` re-encrypt path |
| Bootstrap keys | Optional env for first-run / CI only; UI-registered keys take precedence in production |
| Client | Same-origin management APIs; cookies/session or existing app auth |
| Browser | May cache non-secret settings; must not store provider API keys |
| AI Studio / local demos | Allowed for dx; production path must not depend on them |

## Anti-patterns

- Keys only in `.env` with no DB vault for multi-user hosted apps
- “Vault” that base64-encodes keys or stores plaintext in Postgres
- Returning full keys to the frontend for “convenience”
- Hard-coding a single provider SDK at every call site after this module exists
- Marketplace skill patterns that stop at env-based multi-provider backends without a credential management UI
- Pasting user keys into agent chat or commit history
- Treating Google AI Studio / browser-only keys as production persistence

## Stop conditions

Pause and ask (or fail the slice) when:

- No durable database or secret store exists for the deploy target and none can be added
- Existing product policy forbids storing third-party keys (document and offer reverse-proxy BYOK per request only)
- Cannot map users/tenants for isolation in a multi-user app
- User insists on browser-only key storage for a publicly deployed app — refuse that design; offer server vault

## Install / reuse

Cursor / Agent Skills layout:

```text
ai-provider-orchestrator/
├── SKILL.md
├── INSTALL.md
├── scripts/
│   ├── safety-check.sh
│   └── safety_check.py
├── references/
│   ├── architecture.md
│   ├── security-vault.md
│   ├── adapters-failover.md
│   ├── ui-api-contract.md
│   ├── testing-checklist.md
│   └── safety-check.md          # mandatory S1–S7 gate
└── assets/
    └── schema-template.sql
```

- **Project:** copy folder to `.cursor/skills/ai-provider-orchestrator/` or `.agents/skills/ai-provider-orchestrator/`
- **User:** `~/.cursor/skills/ai-provider-orchestrator/` (enable Sync Skills for Cloud Agents if needed)
- **Team:** publish from Customize → Skills, or ship inside a plugin marketplace repo

Invoke with `/ai-provider-orchestrator` or by describing provider vault / multi-provider management work.
