# Install — AI Model Selector

Generic Agent Skill for multi-provider model selection, scoring, and fallback. It is not tied to one application.

## Personal skills (this install)

This copy lives in the user skills store:

```text
ai-model-selector/
├── SKILL.md
├── INSTALL.md
└── references/
    └── selection-and-routing.md
```

Cloud Agents load it from the synced user skills directory. In Cursor, enable **Settings → Agents → Sync Skills for Cloud Agents** if a new machine does not see it.

## Also install on a machine or a single repo

```bash
mkdir -p ~/.cursor/skills
cp -R ai-model-selector ~/.cursor/skills/

# or, for one repository only:
mkdir -p .cursor/skills
cp -R ai-model-selector .cursor/skills/
```

Other Agent Skills clients: `.agents/skills/ai-model-selector/`, `.claude/skills/`, or `.codex/skills/`.

## Verify

In Agent chat, ask to “select a model with the AI model selector” or invoke `/ai-model-selector`.

## Companions

| Skill | Role |
|-------|------|
| `ai-model-selector` | Selection, scoring, routing, fallback |
| `ai-provider-integration` | Auth modes and provider shape |
| `ai-provider-orchestrator` | Vault, management UI, persistence, safety gate |

Do not install a skill whose rule is “send every call through one hosted AI gateway.” Direct provider credentials stay supported.
