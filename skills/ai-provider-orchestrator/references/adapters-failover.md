# Adapters, discovery, health & failover

## Adapter interface (conceptual)

Every provider adapter implements:

```text
id, label, authModes[]
validateConfig(config) -> { ok, errors[] }
listModels(ctx) -> ModelInfo[]          # or throws Unsupported
probe(ctx) -> { status: AUTH_OK|AUTH_FAIL|TRANSIENT|MISCONFIG, latencyMs, detail? }
complete(ctx, req) -> NormalizedResponse
stream(ctx, req) -> AsyncIterable<NormalizedEvent>   # if product streams
estimateCost?(model, usage) -> number | null
```

`ctx` includes decrypted secret material, `baseUrl`, metadata, timeouts, and abort signal. Never pass `ctx` to the client.

## Normalized response (minimum)

- `text` / content parts
- `model`
- `usage`: `{ inputTokens, outputTokens }`
- `providerId`, `credentialId`
- `finishReason`
- Optional: tool calls, reasoning, raw vendor payload (server-only)

## Model discovery

1. On credential create/update success → run `listModels` (or static default pack).
2. Persist snapshot: `provider_models(credential_id, model_id, display_name, raw_json, discovered_at)`.
3. UI allowlist editor reads snapshot; empty allowlist means “all discovered” **only if** product policy allows; otherwise require ≥1 model.
4. Azure: treat names as **deployment** names; do not pretend they are the public catalog.
5. OpenAI-compatible custom endpoints: discovery via `GET {baseUrl}/models` when available; else manual allowlist required.

## Default model packs (examples)

Use as bootstrap when discovery fails offline — still prefer live discovery in production:

| Provider | Example defaults |
|----------|------------------|
| openai | `gpt-4o-mini`, `gpt-4o` |
| anthropic | `claude-sonnet-4-5`, `claude-haiku-4-5` |
| gemini | `gemini-2.5-flash`, `gemini-2.5-pro` |
| groq | `llama-3.3-70b-versatile` |
| deepseek | `deepseek-chat` |

Pin exact ids the vendor documents at implementation time; do not invent model strings.

## Health & circuit breaker

Per credential (not merely per provider):

| State | Meaning | Behavior |
|-------|---------|----------|
| CLOSED | Healthy | Eligible |
| OPEN | Too many recent AUTH_FAIL/TRANSIENT | Skip until cooldown |
| HALF_OPEN | Cool-down elapsed | Allow one probe/trial |

Counters: `consecutiveFailures`, `openedAt`, `lastSuccessAt`, `lastLatencyMs`. Configure thresholds (e.g. open after 3 failures; half-open after 60s).

## Failover policy

Ordered candidates:

1. Explicit request credential (if any)
2. Same-provider backup keys by `priority`
3. Cross-provider chain from tenant/system config (e.g. `openai → anthropic → gemini`)
4. Optional universal cheap fallback model

Skip: disabled, expired, UNCONFIGURED, circuit OPEN (until half-open trial).

Log each attempt: `{ attempt, credentialId, providerId, errorClass, statusCode }` — no secrets.

Do **not** failover on business-logic 400s from bad prompts; only on infrastructure/auth/transient classes.

## BYOK per request (optional)

If product needs ephemeral keys:

- Accept secret on that request over TLS
- Use in-memory only; do not persist unless user opts into “save”
- Still run through the same adapter + usage metering
- Never echo the key in the response

## Streaming

- Prefer SSE or the app's existing stream protocol
- Normalize vendor chunks to a single event shape
- On mid-stream failure: if no tokens flushed, failover; if tokens already sent, abort with error event (do not silently splice another provider mid-stream unless product explicitly supports it)

## Reference inspiration (patterns only)

- Multi-provider backends with fallback chains (e.g. marketplace `ai-integrated-api-backend`) — useful for routing ideas; **insufficient** alone because they often stop at env keys.
- Unified Agents SDK-style adapters + normalized responses + per-request BYOK — useful for adapter boundaries; still add **vault + management UI + isolation** in-app.
