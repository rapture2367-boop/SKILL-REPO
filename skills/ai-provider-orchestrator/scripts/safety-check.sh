#!/usr/bin/env bash
# AI Provider Orchestrator — automated safety check (S1/S4/S6 heuristics).
# Usage: bash scripts/safety-check.sh [app-root]
# Exit 0 = no automated failures; still complete references/safety-check.md manually.

set -euo pipefail

ROOT="${1:-.}"
ROOT="$(cd "$ROOT" && pwd)"
FAIL=0
WARN=0

red() { printf 'FAIL  %s\n' "$*"; FAIL=$((FAIL + 1)); }
yel() { printf 'WARN  %s\n' "$*"; WARN=$((WARN + 1)); }
ok()  { printf 'PASS  %s\n' "$*"; }
info(){ printf 'INFO  %s\n' "$*"; }

info "Scanning app root: $ROOT"

# --- S1.1 / S1.3: suspicious key material and public env misuse ---
# High-confidence provider key prefixes (avoid matching documentation placeholders when possible).
KEY_PATTERNS=(
  'sk-[a-zA-Z0-9]{20,}'
  'sk-ant-[a-zA-Z0-9-]{20,}'
  'sk-proj-[a-zA-Z0-9]{20,}'
  'AIza[0-9A-Za-z_-]{20,}'
  'gsk_[a-zA-Z0-9]{20,}'
  'xai-[a-zA-Z0-9]{20,}'
)

# Exclude build/vendor trees and nested skill copies under the app.
# Do not exclude the scan root itself when it is named ai-provider-orchestrator.
EXCLUDE_GLOBS=(
  '--glob' '!.git/**'
  '--glob' '!**/node_modules/**'
  '--glob' '!**/dist/**'
  '--glob' '!**/build/**'
  '--glob' '!**/.next/**'
  '--glob' '!**/coverage/**'
  '--glob' '!**/.venv/**'
  '--glob' '!**/venv/**'
  '--glob' '!**/.cursor/skills/ai-provider-orchestrator/**'
  '--glob' '!**/.agents/skills/ai-provider-orchestrator/**'
)

if command -v rg >/dev/null 2>&1; then
  for pat in "${KEY_PATTERNS[@]}"; do
    if rg -n --hidden "${EXCLUDE_GLOBS[@]}" -e "$pat" "$ROOT" 2>/dev/null | head -n 20 | grep -q .; then
      red "S1.1 possible live key material matching /$pat/ (review hits below)"
      rg -n --hidden "${EXCLUDE_GLOBS[@]}" -e "$pat" "$ROOT" 2>/dev/null | head -n 20 || true
    else
      ok "S1.1 no matches for /$pat/"
    fi
  done

  # Definitions / process.env reads only — not prose that warns against public secrets.
  if rg -n --hidden "${EXCLUDE_GLOBS[@]}" \
       -e '(export\s+)?(NEXT_PUBLIC_|VITE_|EXPO_PUBLIC_|PUBLIC_)[A-Z0-9_]*(API_KEY|SECRET|VAULT_MASTER|OPENAI_API_KEY|ANTHROPIC_API_KEY|GEMINI_API_KEY)\s*=' \
       -e '(process\.env|import\.meta\.env)\.(NEXT_PUBLIC_|VITE_|EXPO_PUBLIC_|PUBLIC_)[A-Z0-9_]*(API_KEY|SECRET|VAULT_MASTER|OPENAI|ANTHROPIC|GEMINI)' \
       "$ROOT" 2>/dev/null | head -n 20 | grep -q .; then
    red "S1.3 client-exposed env names look like they hold secrets"
    rg -n --hidden "${EXCLUDE_GLOBS[@]}" \
         -e '(export\s+)?(NEXT_PUBLIC_|VITE_|EXPO_PUBLIC_|PUBLIC_)[A-Z0-9_]*(API_KEY|SECRET|VAULT_MASTER|OPENAI_API_KEY|ANTHROPIC_API_KEY|GEMINI_API_KEY)\s*=' \
         -e '(process\.env|import\.meta\.env)\.(NEXT_PUBLIC_|VITE_|EXPO_PUBLIC_|PUBLIC_)[A-Z0-9_]*(API_KEY|SECRET|VAULT_MASTER|OPENAI|ANTHROPIC|GEMINI)' \
         "$ROOT" 2>/dev/null | head -n 20 || true
  else
    ok "S1.3 no obvious secret-bearing PUBLIC_/VITE_/NEXT_PUBLIC_ env names"
  fi

  # --- S1.4 browser storage ---
  if rg -n --hidden "${EXCLUDE_GLOBS[@]}" -e 'localStorage\.(setItem|set)\([^)]*(api[_-]?key|secret|token|openai|anthropic|gemini)' \
       -e 'sessionStorage\.(setItem|set)\([^)]*(api[_-]?key|secret|token|openai|anthropic)' \
       -e 'indexedDB.*api[_-]?key' \
       "$ROOT" -i 2>/dev/null | head -n 20 | grep -q .; then
    red "S1.4 possible API key writes to browser storage"
    rg -n --hidden "${EXCLUDE_GLOBS[@]}" -e 'localStorage\.(setItem|set)\([^)]*(api[_-]?key|secret|token|openai|anthropic|gemini)' \
         -e 'sessionStorage\.(setItem|set)\([^)]*(api[_-]?key|secret|token|openai|anthropic)' \
         -e 'indexedDB.*api[_-]?key' \
         "$ROOT" -i 2>/dev/null | head -n 20 || true
  else
    ok "S1.4 no obvious browser-storage API key writes"
  fi

  # --- S2.1 weak “encryption” ---
  if rg -n --hidden "${EXCLUDE_GLOBS[@]}" -e 'btoa\([^)]*api' -e 'Buffer\.from\([^,]+,\s*['\''"]base64' \
       -e 'encrypt\s*=\s*\(.*\)\s*=>\s*btoa' \
       "$ROOT" -i 2>/dev/null | rg -i 'vault|credential|api[_-]?key|secret' | head -n 20 | grep -q .; then
    yel "S2.1 possible Base64/obfuscation near vault code — confirm real AEAD is used"
  else
    ok "S2.1 no obvious Base64-as-vault pattern detected"
  fi

  if rg -n --hidden "${EXCLUDE_GLOBS[@]}" -e 'createCipheriv\(['\''"]aes-256-gcm' -e 'AES\.GCM' \
       -e 'sodium\.crypto_secretbox' -e 'libsodium' -e 'aws-encryption-sdk' \
       -e 'crypto\.subtle\.encrypt' \
       "$ROOT" 2>/dev/null | head -n 5 | grep -q .; then
    ok "S2.1 AEAD/crypto primitive references found"
  else
    yel "S2.1 no AEAD primitive references found — verify vault crypto manually"
  fi

  # --- S6.2 vault master key name documented / referenced ---
  if rg -n --hidden "${EXCLUDE_GLOBS[@]}" -e 'AI_VAULT_MASTER_KEY' -e 'VAULT_MASTER_KEY' \
       "$ROOT" 2>/dev/null | head -n 5 | grep -q .; then
    ok "S6.2 vault master key env name referenced"
  else
    yel "S6.2 no AI_VAULT_MASTER_KEY / VAULT_MASTER_KEY reference — confirm deploy secret name"
  fi
else
  yel "rg (ripgrep) not installed; skipping content heuristics. Install rg or run scripts/safety_check.py"
fi

# --- Git diff scan when inside a repo ---
if git -C "$ROOT" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  DIFF=$(git -C "$ROOT" diff --cached -U0 2>/dev/null; git -C "$ROOT" diff -U0 2>/dev/null || true)
  if [[ -n "${DIFF}" ]]; then
    if printf '%s\n' "$DIFF" | rg -n -e 'sk-[a-zA-Z0-9]{20,}' -e 'sk-ant-' -e 'AIza[0-9A-Za-z_-]{20,}' \
         -e 'gsk_[a-zA-Z0-9]{20,}' -e 'AI_VAULT_MASTER_KEY=.+' 2>/dev/null | head -n 20 | grep -q .; then
      red "S1.1 git diff appears to introduce key-shaped secrets"
      printf '%s\n' "$DIFF" | rg -n -e 'sk-[a-zA-Z0-9]{20,}' -e 'sk-ant-' -e 'AIza[0-9A-Za-z_-]{20,}' \
           -e 'gsk_[a-zA-Z0-9]{20,}' -e 'AI_VAULT_MASTER_KEY=.+' 2>/dev/null | head -n 20 || true
    else
      ok "S1.1 working tree diff has no obvious key material"
    fi
  else
    info "S1.1 no unstaged/staged diff to scan"
  fi
else
  info "Not a git repo — skipped diff scan"
fi

echo
echo "Automated failures: $FAIL   warnings: $WARN"
echo "Complete the full gate in references/safety-check.md (S1–S7) before calling the work done."

if [[ "$FAIL" -gt 0 ]]; then
  exit 1
fi
exit 0
