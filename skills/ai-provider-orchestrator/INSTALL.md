# Install — AI Provider Orchestrator skill

Reusable Agent Skill (`SKILL.md` + references) that teaches a coding agent to inspect an existing app and implement a full **AI Provider Orchestrator & Credential Vault**.

## Cursor

**This repo / project**

```bash
mkdir -p .cursor/skills
cp -R ai-provider-orchestrator .cursor/skills/
```

Or use the copy already at `.cursor/skills/ai-provider-orchestrator/` in this workspace.

**Personal (all projects on your machine)**

```bash
mkdir -p ~/.cursor/skills
cp -R ai-provider-orchestrator ~/.cursor/skills/
```

Enable **Settings → Agents → Sync Skills for Cloud Agents** if you want Cloud Agents to load it.

**Team**

Open Customize → Skills → publish to the team marketplace (Teams/Enterprise), or ship inside a plugin with `.cursor-plugin/marketplace.json`.

## Other agents (Agent Skills standard)

Copy the folder into the client's skills path, for example:

- `.agents/skills/ai-provider-orchestrator/`
- `~/.agents/skills/ai-provider-orchestrator/`
- Claude/Codex-compatible: `.claude/skills/` or `.codex/skills/`

## Verify

In Agent chat, type `/` and search for `ai-provider-orchestrator`, or ask to “implement the AI provider credential vault”.

## Layout

```text
ai-provider-orchestrator/
├── SKILL.md
├── INSTALL.md
├── scripts/
│   ├── safety-check.sh      # mandatory automated gate
│   └── safety_check.py
├── references/
│   ├── architecture.md
│   ├── security-vault.md
│   ├── adapters-failover.md
│   ├── ui-api-contract.md
│   ├── testing-checklist.md
│   └── safety-check.md      # S1–S7 blocking checklist
└── assets/
    └── schema-template.sql
```

## Safety check (required before “done”)

```bash
bash ai-provider-orchestrator/scripts/safety-check.sh /path/to/app
# or
python3 ai-provider-orchestrator/scripts/safety_check.py /path/to/app
```

Then complete every row in `references/safety-check.md`. S1–S6 failures block shipping.

## Relationship to other skills

| Skill | Role |
|-------|------|
| `ai-provider-orchestrator` (this) | Full implementation playbook: vault, UI, failover, usage, isolation, tests, deploy |
| `ai-provider-integration` | Short concepts / auth-mode reference |
| `ai-model-selector` | Project-agnostic model scoring, manual/automatic selection, and fallback routing. Direct provider keys stay first-class; an SDK is optional and is not a gateway mandate |
| `@twofourlabs/ai-integrated-api-backend` | Useful multi-provider backend patterns; does **not** replace the vault + management UI |
