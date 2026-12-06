# Selection and routing reference

Companion to `ai-model-selector`. Procedures only. No model price list and no “model of the month.”

## Hard constraints vs soft scores

Evaluate hard constraints **before** the weighted sum. A model that fails any hard constraint is out, even with a perfect cost score.

Typical hard constraints:

- Context window ≥ worst-case input + output
- Required modality (text, image, audio) actually supported
- Tool calling or JSON schema, if the feature needs it
- Vendor is on the operator’s allowlist
- A usable credential exists and is not auth-failed
- Region / retention flag matches the request

Soft scores use the weights in `SKILL.md`. Rebalance weights in the open when the user optimizes for cost or latency. Publish the weights with the decision.

## Score gap

| Gap (winner − runner-up) | Action |
|--------------------------|--------|
| ≥ 0.15 | Accept the winner; still name secondary and tertiary |
| 0.10 – 0.15 | Accept, and note the close call |
| < 0.10 | Do not auto-pin. Offer a manual choice or a measured A/B |

The gap is on the composite, after hard filters. A large gap caused by missing prices (cost scored 0 for everyone) is not evidence; say that cost was unscored.

## Capability flags to store per model

Keep these next to the registry entry. Source them from the provider catalog or a probe, and record `verifiedAt`.

- `id`, `providerId`
- `contextWindow` (tokens)
- `maxOutputTokens`
- `supportsTools`
- `supportsStructuredOutput`
- `supportsVision`
- `supportsStreaming`
- `inputPricePerToken` / `outputPricePerToken` (nullable)
- `status`: `available` \| `preview` \| `deprecated` \| `absent`

Deprecated and absent models are not selectable. Preview models require an explicit opt-in on the request or the workspace policy.

## Routing pseudocode

```text
candidates = registry.models
  ∩ allowlist
  ∩ hardConstraints(request)
  ∩ credential.healthy

if request.pin and pin in candidates and callerMayPin:
  ordered = [pin] + fallbacks(pin)
else if scope.default in candidates:
  ordered = [scope.default] + autoRank(rest)
else:
  ordered = autoRank(candidates)

for model in ordered:
  creds = credentialsFor(model.provider) sorted by policy
  for cred in creds:
    if circuit(cred) is OPEN or authFailed: continue
    if over budget or over rpm: continue
    try:
      return call(cred, model)
    on AUTH: mark authFailed; continue
    on RATE_LIMIT: honor one Retry-After or continue
    on TRANSIENT: one backoff retry; then continue
return error NO_MODEL_AVAILABLE with attempt trail
```

`fallbacks(pin)` prefers the same provider first (credential failover), then the next approved provider (model failover) if policy allows.

## Circuit breaker defaults

Starting points, not laws. Put the numbers in app config.

| Parameter | Starting point |
|-----------|----------------|
| Failure threshold | 5 consecutive failures |
| Open cooldown | 30–60 seconds |
| Half-open trials | 1 |
| Auth failure | Opens immediately; no half-open until the credential is rotated or re-probed |
| Probe | `models.list` or a 1-token completion; timeout; do not use a large prompt |

## What “automatic” is allowed to change

Automatic selection may change model and credential when:

- the pinned model is absent, deprecated, or over the context floor for **this** request
- the primary circuit is open
- the primary credential is over its configured budget

Automatic selection must not:

- send data to a provider outside the allowlist
- use another tenant’s credential
- disable encryption or skip the vault when one exists
- replace a user pin that is still eligible

## SDK adapter sketch

Language-neutral. Do not treat this as a specific SDK version.

```text
interface ModelClient {
  providerId: string
  listModels(cred): ModelInfo[]
  probe(cred): AUTH_OK | AUTH_FAIL | TRANSIENT
  complete(cred, modelId, req): NormalizedResult
  stream?(cred, modelId, req): NormalizedStream
}

NormalizedResult = {
  text, toolCalls?, usage: { inputTokens, outputTokens },
  latencyMs, providerId, modelId, credentialId
}
```

If a third-party SDK is used, this interface is the only thing feature code imports. Provider constructors receive secrets inside the server process.

## Gateway as just another provider

```text
providers:
  openai:     auth=api_key,  baseUrl=provider default, required
  anthropic:  auth=api_key,  required if product uses it
  google:     auth=api_key,  required if product uses it
  compatible: auth=base_url_key, for proxies the operator controls
  gateway:    auth=api_key,  optional, disabled unless configured
```

Routing never prefers `gateway` unless the selector chose it (default, pin, or failover policy). Missing `gateway` configuration is healthy.

## Decision record template

```text
Task:
Requirements (assumptions marked):
Hard constraints:
Catalog source + time:
Weights:
Matrix:
Winner / runner-up / gap:
Fallback: primary → secondary → tertiary
Cross-provider failover: allowed | not allowed
Prices: sourced | unknown (cost unscored)
Not routed via a third-party gateway unless selected:
```
