# Auth modes reference

## API key / bearer

- Env: `$OPENAI_API_KEY`, `$ANTHROPIC_API_KEY`, `$GEMINI_API_KEY`, …
- Transport: `Authorization: Bearer` or provider header
- Probe: list models or cheap completion with max tokens 1

## Base URL + key

- Required: public `baseUrl` that speaks OpenAI-compatible (or Azure) HTTP
- Azure: model names are **deployment** names on that resource
- Validate DNS/reachability on save when possible

## Cloud metadata (no API key)

### Bedrock-style

```json
{ "role_arn": "arn:aws:iam::ACCOUNT:role/ROLE", "external_id": "optional" }
```

### Vertex-style

```json
{ "project_id": "gcp-project", "location": "us-central1", "project_access_label": "label" }
```

Persist metadata; assume-role / workload identity happens server-side.

## Proxy with headers

- Auth type flag + header map
- Never serialize header values to client or agent chat
- Pair with `baseUrl` when the proxy fronts a specific upstream

## OAuth2 client credentials

- Store client id/secret in vault
- Cache access token with expiry; refresh before probe/inference
- Treat client secret like an API key for rotation and logging rules
