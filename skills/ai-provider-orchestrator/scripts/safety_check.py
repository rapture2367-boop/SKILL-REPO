#!/usr/bin/env python3
"""AI Provider Orchestrator — automated safety check heuristics.

Usage: python3 scripts/safety_check.py [app-root]
Exit 0 = no automated FAILs. Still complete references/safety-check.md manually.
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

SKIP_DIR_NAMES = {
    ".git",
    "node_modules",
    "dist",
    "build",
    ".next",
    "coverage",
    "__pycache__",
    ".venv",
    "venv",
    "ai-provider-orchestrator",
}

SKIP_FILE_NAMES = {
    "SKILL.md",
    "INSTALL.md",
    "safety-check.md",
    "safety-check.sh",
    "safety_check.py",
}

KEY_PATTERNS = [
    ("S1.1", re.compile(r"sk-[a-zA-Z0-9]{20,}")),
    ("S1.1", re.compile(r"sk-ant-[a-zA-Z0-9\-]{20,}")),
    ("S1.1", re.compile(r"sk-proj-[a-zA-Z0-9]{20,}")),
    ("S1.1", re.compile(r"AIza[0-9A-Za-z_\-]{20,}")),
    ("S1.1", re.compile(r"gsk_[a-zA-Z0-9]{20,}")),
    ("S1.1", re.compile(r"xai-[a-zA-Z0-9]{20,}")),
]

# Match definitions / reads of secret-looking *public* env vars, not prose that warns against them.
PUBLIC_ENV = re.compile(
    r"(?:export\s+)?(?:NEXT_PUBLIC_|VITE_|EXPO_PUBLIC_|PUBLIC_)"
    r"[A-Z0-9_]*(?:API_KEY|SECRET|VAULT_MASTER|OPENAI_API_KEY|ANTHROPIC_API_KEY|GEMINI_API_KEY|GROQ_API_KEY|DEEPSEEK_API_KEY)"
    r"[A-Z0-9_]*\s*=|"
    r"(?:process\.env|import\.meta\.env)\.(?:NEXT_PUBLIC_|VITE_|EXPO_PUBLIC_|PUBLIC_)"
    r"[A-Z0-9_]*(?:API_KEY|SECRET|VAULT_MASTER|OPENAI|ANTHROPIC|GEMINI|GROQ|DEEPSEEK)",
    re.I,
)

BROWSER_STORE = re.compile(
    r"(?:localStorage|sessionStorage)\.(?:setItem|set)\([^)]*(?:api[_-]?key|secret|token|openai|anthropic|gemini)"
    r"|indexedDB.*api[_-]?key",
    re.I,
)

AEAD_HINT = re.compile(
    r"createCipheriv\(['\"]aes-256-gcm|AES\.GCM|sodium\.crypto_secretbox|libsodium|"
    r"aws-encryption-sdk|crypto\.subtle\.encrypt",
    re.I,
)

WEAK_CRYPTO = re.compile(r"btoa\([^)]*api|encrypt\s*=\s*\(.*\)\s*=>\s*btoa", re.I)

VAULT_ENV = re.compile(r"AI_VAULT_MASTER_KEY|VAULT_MASTER_KEY")

TEXT_SUFFIXES = {
    ".ts",
    ".tsx",
    ".js",
    ".jsx",
    ".mjs",
    ".cjs",
    ".py",
    ".go",
    ".rs",
    ".java",
    ".kt",
    ".rb",
    ".php",
    ".env",
    ".json",
    ".yml",
    ".yaml",
    ".toml",
    ".md",
    ".sql",
    ".sh",
    ".css",
    ".html",
}


def iter_files(root: Path):
    root = root.resolve()
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        # Skip excluded dirs only when they appear *under* the scan root,
        # not when the root folder itself is named e.g. ai-provider-orchestrator.
        try:
            rel_parts = path.relative_to(root).parts
        except ValueError:
            continue
        if any(part in SKIP_DIR_NAMES for part in rel_parts[:-1]):
            continue
        if path.name in SKIP_FILE_NAMES:
            continue
        if path.suffix.lower() not in TEXT_SUFFIXES and path.name not in {".env", ".env.local", ".env.example"}:
            continue
        yield path


def main() -> int:
    root = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
    fails = 0
    warns = 0

    def fail(msg: str) -> None:
        nonlocal fails
        print(f"FAIL  {msg}")
        fails += 1

    def warn(msg: str) -> None:
        nonlocal warns
        print(f"WARN  {msg}")
        warns += 1

    def ok(msg: str) -> None:
        print(f"PASS  {msg}")

    print(f"INFO  Scanning app root: {root}")

    key_hits: dict[str, list[str]] = {}
    public_hits: list[str] = []
    browser_hits: list[str] = []
    weak_hits: list[str] = []
    aead_hits = 0
    vault_env_hits = 0

    for path in iter_files(root):
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        rel = str(path.relative_to(root))
        for label, pat in KEY_PATTERNS:
            for m in pat.finditer(text):
                # Skip obvious placeholders
                val = m.group(0)
                if "YOUR" in val.upper() or "EXAMPLE" in val.upper() or "XXXX" in val.upper():
                    continue
                key_hits.setdefault(label + ":" + pat.pattern, []).append(f"{rel}: …{val[:8]}…")
        if PUBLIC_ENV.search(text):
            for i, line in enumerate(text.splitlines(), 1):
                if PUBLIC_ENV.search(line):
                    public_hits.append(f"{rel}:{i}:{line.strip()[:160]}")
        if BROWSER_STORE.search(text):
            for i, line in enumerate(text.splitlines(), 1):
                if BROWSER_STORE.search(line):
                    browser_hits.append(f"{rel}:{i}:{line.strip()[:160]}")
        if WEAK_CRYPTO.search(text) and re.search(r"vault|credential|api[_-]?key|secret", text, re.I):
            weak_hits.append(rel)
        if AEAD_HINT.search(text):
            aead_hits += 1
        if VAULT_ENV.search(text):
            vault_env_hits += 1

    if key_hits:
        for pat, rows in key_hits.items():
            fail(f"{pat.split(':', 1)[0]} possible live key material ({len(rows)} hit(s))")
            for row in rows[:10]:
                print(f"      {row}")
    else:
        ok("S1.1 no obvious live key material in scanned files")

    if public_hits:
        fail("S1.3 client-exposed env names look like they hold secrets")
        for row in public_hits[:15]:
            print(f"      {row}")
    else:
        ok("S1.3 no obvious secret-bearing PUBLIC_/VITE_/NEXT_PUBLIC_ env names")

    if browser_hits:
        fail("S1.4 possible API key writes to browser storage")
        for row in browser_hits[:15]:
            print(f"      {row}")
    else:
        ok("S1.4 no obvious browser-storage API key writes")

    if weak_hits:
        warn("S2.1 possible Base64/obfuscation near vault code — confirm real AEAD")
        for row in weak_hits[:10]:
            print(f"      {row}")
    else:
        ok("S2.1 no obvious Base64-as-vault pattern detected")

    if aead_hits:
        ok(f"S2.1 AEAD/crypto primitive references found ({aead_hits} file(s))")
    else:
        warn("S2.1 no AEAD primitive references found — verify vault crypto manually")

    if vault_env_hits:
        ok("S6.2 vault master key env name referenced")
    else:
        warn("S6.2 no AI_VAULT_MASTER_KEY / VAULT_MASTER_KEY reference — confirm deploy secret name")

    # Git diff scan
    try:
        diff = subprocess.check_output(
            ["git", "-C", str(root), "diff", "HEAD"],
            stderr=subprocess.DEVNULL,
            text=True,
            errors="ignore",
        )
        staged = subprocess.check_output(
            ["git", "-C", str(root), "diff", "--cached"],
            stderr=subprocess.DEVNULL,
            text=True,
            errors="ignore",
        )
        blob = diff + "\n" + staged
        if blob.strip():
            diff_pat = re.compile(
                r"sk-[a-zA-Z0-9]{20,}|sk-ant-|AIza[0-9A-Za-z_\-]{20,}|gsk_[a-zA-Z0-9]{20,}|"
                r"AI_VAULT_MASTER_KEY=.+"
            )
            hits = [ln for ln in blob.splitlines() if ln.startswith("+") and diff_pat.search(ln)]
            if hits:
                fail("S1.1 git diff appears to introduce key-shaped secrets")
                for ln in hits[:15]:
                    print(f"      {ln[:200]}")
            else:
                ok("S1.1 working tree diff has no obvious key material")
        else:
            print("INFO  S1.1 no diff against HEAD to scan")
    except (subprocess.CalledProcessError, FileNotFoundError):
        print("INFO  Not a git repo (or git unavailable) — skipped diff scan")

    print()
    print(f"Automated failures: {fails}   warnings: {warns}")
    print("Complete the full gate in references/safety-check.md (S1–S7) before calling the work done.")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
