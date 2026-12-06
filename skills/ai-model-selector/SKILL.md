---
name: ai-model-selector
description: Select and route LLM models across providers for any application. Covers capability scoring, cost/latency/context comparison, manual and automatic selection, primary/secondary/tertiary fallback, circuit breakers, and usage accounting. Use when choosing a model, comparing providers, designing model routing or failover, or adding a model registry. Keeps direct provider API keys first-class. Treats the Vercel AI SDK (or any similar SDK) as an optional adapter library, never as a requirement to send traffic through Vercel AI Gateway. Not tied to one repository, framework, or vendor account.
metadata:
  author: user
  version: "1.0"
  capability: "GENERIC AI MODEL SELECTOR"
  companions: "ai-provider-orchestrator (vault and product implementation); ai-provider-integration (auth modes)"
---

# AI Model Selector

Project-agnostic skill for **choosing** a model and **routing** a request. It applies to any codebase. Do not assume a product name, a folder layout, a cloud host, or a single vendor contract.

This skill decides and specifies. It does not replace a credential vault. If the task is encrypted key storage, management UI, multi-tenant isolation, or deploy persistence, use **`ai-provider-orchestrator`**. For auth-mode vocabulary only, use **`ai-provider-integration`**.

## When to use

- Pick a model for a task (coding, RAG, classification, tools, long context, reasoning).
- Compare providers on capability, context window, latency, cost, and tool support.
- Add or change manual selection, automatic selection, or a fallback chain.
- Design circuit-breaker and rate-limit routing.
- Decide whether an SDK abstraction belongs in the app.

## When not to use

- Building the encrypted vault, RBAC, or billing UI from scratch → `ai-provider-orchestrator`.
- Auth header shapes, Azure deployments, Bedrock/Vertex metadata → `ai-provider-integration`.
- Training, fine-tuning, or GPU provisioning.
- Choosing a web framework.

## Non-negotiable rules

1. **Direct provider credentials stay first-class.** The app holds its own keys (or cloud metadata auth) for each provider it calls. A gateway is an optional extra provider, never the only path.
2. **SDK is an adapter, not a network policy.** Vercel AI SDK (`ai` plus `@ai-sdk/<provider>`) or any equivalent may normalize calls. Installing it must not force traffic through Vercel, an AI Gateway API key, or OIDC-to-gateway as the default.
3. **No secrets in chat, git, logs, or the browser.** Responses expose `configured`, `lastFour`, or `hasCredential` only. Keys are entered in the product UI or injected by the operator’s secret manager.
4. **No memorized catalogs.** Model ids, context limits, tool support, and prices change constantly. At decision time, read the provider’s current docs or the app’s live `listModels` result. This skill intentionally stores **no** price table and **no** “current best model” list.
5. **Inspect the target app first.** Extend its registry, router, and credential store. Do not add a second vault or a parallel client on every call site.
6. **Fail closed.** Unknown owner, missing credential, or auth failure does not fall through to someone else’s key or a shared global key.
7. **Production routes name a fallback.** A single bare model is only acceptable for internal jobs that can retry later.
8. **Do not paste third-party skill text into the app.** Borrow the decision procedure; write code that fits the target stack.

## Component map

Adapt names to the target app. One module may cover several rows. Do not create all seven packages if the app already has them.

| Component | Responsibility | Typical home (rename to fit) |
|-----------|----------------|------------------------------|
| **AI Provider Manager** | Provider connections, credential refs, auth mode, enable/disable | `providers/` or existing settings service |
| **Model Registry** | Discover and cache models per credential; allowlist; capability flags | `models/registry` |
| **Model Selector** | Manual pin or automatic pick from eligible models | `models/selector` |
| **Capability Engine** | Match task requirements to model features | `models/capabilities` |
| **Routing Engine** | Bind a request to provider + credential + model | `routing/router` |
| **Fallback Engine** | Rate limits, outages, circuit breaker, ordered degradation | `routing/fallback` |
| **Usage Engine** | Tokens, latency, estimated cost, success/error class | `usage/` |

Credential **ciphertext**, encryption, and tenant isolation belong to the vault (`ai-provider-orchestrator`), not to this skill.

## Workflow

### 1. Discover (no new stack yet)

Record, for the target repo only:

- Language, runtime, and where inference is called today.
- Providers already wired and env var **names** (never values).
- Whether a vault / orchestrator already exists. If it does, selection plugs into it.
- Streaming, tools, structured output, embeddings: which of these the feature needs.
- Who may pin a model (end user, admin, deploy config).

### 2. Write the task requirements

Every selection needs concrete values or an explicit assumption:

| Dimension | Example question |
|-----------|------------------|
| Task type | Coding, extract, classify, RAG, tools, multimodal, reasoning |
| Latency budget | p50 target and whether streaming hides time-to-first-token |
| Volume | Requests/day and typical input/output size |
| Context | Worst-case input + output tokens |
| Quality bar | Must use tools / JSON schema / vision, or plain text is enough |
| Cost ceiling | Per-request or per-day budget; unknown prices stay `null` |
| Data constraints | Region, zero-retention, no third-party training, allowlist of vendors |

If a dimension is unknown, label the assumption. Do not invent a silent default that locks the architecture.

### 3. Shortlist from live data

- At least **three** candidates when more than one provider is available.
- Candidates come from the registry (discovered models ∩ allowlist ∩ capability flags), not from memory.
- Include a cheaper/faster candidate when the task can degrade.
- Drop any id that does not appear in the current provider catalog.

### 4. Score

Use weighted dimensions. Weights are non-negative and **sum to 1**. Default weights below are a starting point; change them to match the requirements and show the weights in the answer.

| Dimension | Default weight | Score 1 when… | Score 0 when… |
|-----------|----------------|---------------|---------------|
| Task fit | 0.30 | Strong evidence for this task (docs, eval on **this** workload, or required feature present) | Missing a required feature (tools, vision, JSON schema) |
| Context | 0.20 | Window covers worst-case input + output with reserve | Window is smaller than the worst case |
| Latency | 0.15 | Expected latency inside budget | Over budget with no streaming mitigation |
| Cost | 0.15 | Estimated cost inside ceiling | Over ceiling, or price unknown **and** ceiling is strict |
| Operational fit | 0.10 | Credential healthy, region/compliance allowed, SDK or HTTP client already in app | No credential, blocked region, or new vendor disallowed |
| Maturity | 0.10 | Supported API, stable id, known limits documented | Preview-only or deprecated id |

Composite = Σ (weight × score). Scores are in \[0, 1\].

**Decision rule**

- Winner = highest composite among models that score **1** on every hard constraint (required feature, context floor, disallowed vendor).
- If the gap to the runner-up is **< 0.10**, do not pretend the ranking is decisive. Recommend a short A/B on real traffic or leave the choice as a manual pin.
- Never pick a model that fails a hard constraint because it won on cost.

Show the matrix (model × dimension), the weights, the winner, the runner-up, and the gap. Cite the catalog source (doc URL or `listModels` time). Do not cite a memorized price.

### 5. Fallback chain

Every production selection returns three roles. A role may be omitted only with a reason (for example, only one vendor is contractually allowed).

| Role | Intent |
|------|--------|
| **Primary** | Best composite that meets hard constraints |
| **Secondary** | Same quality band, preferably another provider, for provider outage |
| **Tertiary** | Cheaper or faster model for graceful degradation |

**Separate two mechanisms**

- **Credential failover (same provider):** another key for that provider when the failure is rate limit, quota, or a dead key. Same model when possible.
- **Model failover (cross provider):** another provider/model when the provider is down or the circuit is open. Requires data-handling approval for that vendor. Do not switch vendors silently if policy forbids it.

**Circuit breaker** (per credential, and optionally per provider): `CLOSED` → `OPEN` after N consecutive failures → `HALF_OPEN` after a cooldown with one trial. Skip `OPEN` candidates. Do not retry storms.

| Failure | Action |
|---------|--------|
| Success | Record usage; return |
| 401 / 403 | Mark auth failed; do not retry that credential; try the next **approved** credential |
| 429 / quota | Honor `Retry-After` once if the budget allows; otherwise next credential, then secondary model |
| 5xx / timeout | One bounded retry with backoff; then next candidate |
| Context overflow | Do not fail over to a smaller window; fail with a structured error or reduce input first |
| All candidates fail | Structured error plus attempt trail (provider id, credential id, model id, status class). No secrets |

Log fallback activation with timestamp, error class, and duration. Never log `Authorization`, `x-api-key`, or request bodies that may echo a key.

### 6. Manual vs automatic selection

Precedence, first match wins:

1. Request override, if the caller is allowed to pin a model.
2. User or workspace default.
3. Automatic selector output from the capability engine.
4. Deploy-level default credential + model.
5. Fail with `NO_MODEL_AVAILABLE`. Do not invent a provider.

Automatic selection re-runs when the registry changes or the circuit state changes. Persist the **decision inputs** (weights, requirements, catalog version), not a forever-hardcoded model string in ten files.

## SDK and gateway policy

Use this section only when the target app is adding or already has an LLM client library.

**Direct call (default)**

- Provider HTTP APIs or official/provider SDK packages.
- Credentials from the app vault or server env **by name**.
- One adapter per provider: `validateConfig`, `listModels` (or a documented static pack), `probe`, `complete` / `stream`, normalized usage.

**Optional abstraction (Vercel AI SDK or similar)**

- Allowed: `ai` + the provider packages the app actually calls (`@ai-sdk/openai`, `@ai-sdk/anthropic`, `@ai-sdk/google`, an OpenAI-compatible provider, …).
- Construct the provider with the **app’s** key and base URL.
- Call sites depend on a small internal interface (`complete` / `stream`), not on a vendor gateway.
- Verify APIs against the **installed** package docs. SDK surfaces change often; do not write them from memory.

**Gateway (opt-in provider entry)**

- Add only if the operator wants it.
- Register it like any other provider: its own credential, its own allowlist, its own health check.
- Bare `"provider/model"` strings that the SDK sends to a hosted gateway are **off** unless this entry is selected.
- Do not delete direct provider adapters to “simplify” onto a gateway.
- Do not block shipping because a gateway key is absent.

## Usage accounting

On each attempt record: actor, credential id, provider id, model id, input tokens, output tokens, latency, success, error class, request id. Estimated cost uses a **versioned price table owned by the app** (refreshed from provider docs or invoices). If the price is unknown, store tokens and `estimatedCostUsd = null`. Do not bill from numbers remembered in this skill.

## What to deliver

**Decision-only request** (no code yet):

- Requirements and labeled assumptions
- Live shortlist and sources
- Scoring matrix, weights, winner, runner-up, gap
- Fallback chain and what is allowed to cross providers
- Risks (stale catalog, missing price, compliance)

**Implementation request:**

- Fit the component map onto **existing** files; list new files only where nothing exists
- Selection + fallback covered by tests (hard constraint filter, circuit open skipped, auth failure does not retry the same key, cross-tenant key not selected)
- If credentials are persisted, run that app’s safety gate. When `ai-provider-orchestrator` is in use, its S1–S6 check is mandatory before calling the work production-ready

## Anti-patterns

- A shortlist from one vendor when others are allowed and available.
- Hardcoded model ids or dollar prices taken from an old skill, blog, or training data.
- Routing every call through a third-party AI gateway “so failover is free.”
- Installing provider SDKs and then ignoring the app’s vault.
- Browser `localStorage` as the store for provider keys.
- A second orchestrator next to one that already works.
- Treating a public benchmark leaderboard as proof for this workload.

## Companion skills

| Skill | Use it for |
|-------|------------|
| `ai-model-selector` (this) | Which model, what fallback, how to score and route |
| `ai-provider-integration` | Auth modes and registry field checklist |
| `ai-provider-orchestrator` | Vault, UI, persistence, isolation, deploy, safety gate |

Further detail: [references/selection-and-routing.md](references/selection-and-routing.md).
