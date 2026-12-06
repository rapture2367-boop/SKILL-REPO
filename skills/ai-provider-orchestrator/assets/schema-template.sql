-- AI Provider Orchestrator — starter schema (adapt types to your dialect/ORM)
-- PostgreSQL-oriented; rename tables to match app conventions.

CREATE TABLE IF NOT EXISTS ai_provider_credentials (
  id                UUID PRIMARY KEY,
  owner_type        TEXT NOT NULL CHECK (owner_type IN ('user', 'tenant', 'system')),
  owner_id          TEXT NOT NULL,
  provider_id       TEXT NOT NULL,
  label             TEXT NOT NULL,
  auth_mode         TEXT NOT NULL,
  secret_ciphertext BYTEA NOT NULL,
  secret_nonce      BYTEA NOT NULL,
  secret_key_version INT NOT NULL DEFAULT 1,
  secret_last_four  TEXT NOT NULL,
  base_url          TEXT,
  provider_metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
  model_allowlist   JSONB,
  priority          INT NOT NULL DEFAULT 100,
  is_default        BOOLEAN NOT NULL DEFAULT FALSE,
  status            TEXT NOT NULL DEFAULT 'active'
                    CHECK (status IN ('active', 'disabled', 'expired', 'revoked')),
  last_probe_at     TIMESTAMPTZ,
  last_probe_status TEXT,
  consecutive_failures INT NOT NULL DEFAULT 0,
  circuit_opened_at TIMESTAMPTZ,
  expires_at        TIMESTAMPTZ,
  rotation_due_at   TIMESTAMPTZ,
  created_by        TEXT,
  created_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at        TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ai_provider_credentials_owner_idx
  ON ai_provider_credentials (owner_type, owner_id);

CREATE INDEX IF NOT EXISTS ai_provider_credentials_provider_idx
  ON ai_provider_credentials (provider_id, priority);

-- At most one default credential per owner scope (partial unique index)
CREATE UNIQUE INDEX IF NOT EXISTS ai_provider_credentials_one_default_idx
  ON ai_provider_credentials (owner_type, owner_id)
  WHERE is_default = TRUE AND status = 'active';

CREATE TABLE IF NOT EXISTS ai_provider_models (
  id             UUID PRIMARY KEY,
  credential_id  UUID NOT NULL REFERENCES ai_provider_credentials(id) ON DELETE CASCADE,
  model_id       TEXT NOT NULL,
  display_name   TEXT,
  raw_json       JSONB,
  discovered_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (credential_id, model_id)
);

CREATE TABLE IF NOT EXISTS ai_provider_settings (
  id                        UUID PRIMARY KEY,
  owner_type                TEXT NOT NULL,
  owner_id                  TEXT NOT NULL,
  default_credential_id     UUID REFERENCES ai_provider_credentials(id) ON DELETE SET NULL,
  default_model             TEXT,
  failover_credential_ids   JSONB NOT NULL DEFAULT '[]'::jsonb,
  updated_at                TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (owner_type, owner_id)
);

CREATE TABLE IF NOT EXISTS ai_provider_usage_events (
  id                 UUID PRIMARY KEY,
  actor_id           TEXT,
  owner_type         TEXT,
  owner_id           TEXT,
  credential_id      UUID REFERENCES ai_provider_credentials(id) ON DELETE SET NULL,
  provider_id        TEXT NOT NULL,
  model              TEXT,
  input_tokens       INT,
  output_tokens      INT,
  estimated_cost_usd NUMERIC(12, 6),
  latency_ms         INT,
  success            BOOLEAN NOT NULL,
  error_class        TEXT,
  request_id         TEXT,
  created_at         TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ai_provider_usage_created_idx
  ON ai_provider_usage_events (created_at DESC);

CREATE INDEX IF NOT EXISTS ai_provider_usage_owner_idx
  ON ai_provider_usage_events (owner_type, owner_id, created_at DESC);
