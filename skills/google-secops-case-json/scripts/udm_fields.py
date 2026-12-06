#!/usr/bin/env python3
"""Resolve flattened Chronicle case-event fields to official UDM paths.

Local catalog: references/udm-schema.json, built from the UDM field list.
When a JSON field does not match that catalog, lookup_field() fetches the
live Google SecOps documentation and returns the matching lines.
"""

from __future__ import annotations

import json
import re
import ssl
import urllib.request
from pathlib import Path
from typing import Any

SCHEMA_PATH = Path(__file__).resolve().parents[1] / "references" / "udm-schema.json"

LOOKUP_URLS = [
    "https://docs.cloud.google.com/chronicle/docs/reference/udm-field-list",
    "https://docs.cloud.google.com/chronicle/docs/reference/rest/Shared.Types/Collection",
    "https://docs.cloud.google.com/chronicle/docs/unified-data-model/udm-usage",
    "https://docs.cloud.google.com/chronicle/docs/reference/important-udm-fields",
]

_SCHEMA: dict | None = None
_PAGE_CACHE: dict[str, str] = {}


def load_schema() -> dict:
    global _SCHEMA
    if _SCHEMA is None:
        _SCHEMA = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    return _SCHEMA


def camel_to_snake(text: str) -> str:
    text = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", text)
    text = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1_\2", text)
    return text.lower()


def message_of(type_text: str, messages: dict) -> str | None:
    if not type_text or "enumerated list" in type_text.casefold() or "Struct" in type_text:
        return None
    head = type_text.split()[0].strip("`")
    if head in messages:
        return head
    return None


def enum_of(type_text: str) -> str | None:
    match = re.match(r"([A-Za-z0-9_.]+) \(Enumerated list\)", type_text or "")
    return match.group(1) if match else None


def _longest_field(fields: dict, tokens: list[str]) -> tuple[str, dict, list[str]] | None:
    for size in range(len(tokens), 0, -1):
        name = "_".join(tokens[:size])
        if name in fields:
            return name, fields[name], tokens[size:]
    return None


def _take_index(field: dict, tokens: list[str]) -> tuple[int | None, list[str]]:
    if field.get("repeated") and tokens and tokens[0].isdigit():
        return int(tokens[0]), tokens[1:]
    return None, tokens


def _walk(fields: dict, tokens: list[str], messages: dict, prefix: list[str]) -> dict:
    if not tokens:
        return {"status": "unmatched", "path": ".".join(prefix), "remainder": []}
    found = _longest_field(fields, tokens)
    if found is None:
        return {
            "status": "unmatched",
            "path": ".".join(prefix) if prefix else "",
            "remainder": tokens,
        }
    name, field, rest = found
    index, rest = _take_index(field, rest)
    path = prefix + [name]
    description = field.get("description") or ""
    type_text = field.get("type") or ""
    if "Struct" in type_text:
        return {
            "status": "vendor_key",
            "path": ".".join(path),
            "key": "_".join(rest),
            "description": description,
            "remainder": rest,
        }
    child = message_of(type_text, messages)
    if child and rest:
        deeper = _walk(messages[child], rest, messages, path)
        if deeper.get("status") == "unmatched" and not deeper.get("path"):
            deeper["path"] = ".".join(path)
        deeper.setdefault("index", index)
        return deeper
    if rest:
        return {
            "status": "unmatched",
            "path": ".".join(path),
            "remainder": rest,
            "description": description,
        }
    return {
        "status": "matched",
        "path": ".".join(path),
        "description": description,
        "type": type_text,
        "enum": enum_of(type_text),
        "index": index,
        "doc": "",
    }


def resolve_field(flat_name: str) -> dict[str, Any]:
    """Map one flattened case-JSON field name onto the official schema."""
    schema = load_schema()
    messages = schema.get("messages") or {}
    raw = flat_name
    aggregate = False
    text = flat_name
    if text.startswith("event_aggr_"):
        aggregate = True
        text = "event_" + text[len("event_aggr_") :]
    root_name = "event"
    root = schema.get("event_fields") or {}
    doc = schema.get("udm_field_list")
    if text.startswith("event_"):
        text = text[len("event_") :]
    else:
        root = schema.get("collection_fields") or {}
        root_name = "collection"
        doc = schema.get("collection")
    tokens = [token for token in camel_to_snake(text).split("_") if token]
    walked = _walk(root, tokens, messages, [])
    walked["field"] = raw
    walked["aggregate"] = aggregate
    walked["root"] = root_name
    walked["doc"] = doc
    if walked.get("status") == "matched" and aggregate:
        walked["path"] = walked["path"]
        walked["note"] = "event_aggr_ copy of the same UDM field"
    return walked


def value_in_enum(resolved: dict, value: Any) -> bool | None:
    if resolved.get("status") != "matched" or not resolved.get("enum") or not isinstance(value, str):
        return None
    names = (load_schema().get("enums") or {}).get(resolved["enum"]) or []
    if not names:
        return None
    token = value.strip().casefold()
    return any(name.casefold() == token for name in names)


def annotate_names(flat_names: list[str], values_by_field: dict[str, Any] | None = None) -> dict[str, Any]:
    """Summarize official paths, vendor keys, and names that need a doc lookup."""
    values_by_field = values_by_field or {}
    paths: dict[str, dict] = {}
    unmatched: list[dict] = []
    vendor_keys: list[dict] = []
    enum_misses: list[dict] = []
    seen_unmatched = set()
    for name in flat_names:
        resolved = resolve_field(name)
        status = resolved.get("status")
        if status == "matched":
            entry = paths.setdefault(
                resolved["path"],
                {
                    "path": resolved["path"],
                    "description": resolved.get("description") or "",
                    "doc": resolved.get("doc"),
                    "fields": [],
                },
            )
            if name not in entry["fields"]:
                entry["fields"].append(name)
            listed = value_in_enum(resolved, values_by_field.get(name))
            if listed is False:
                enum_misses.append(
                    {
                        "field": name,
                        "value": values_by_field.get(name),
                        "enum": resolved.get("enum"),
                        "path": resolved.get("path"),
                        "doc": resolved.get("doc"),
                    }
                )
        elif status == "vendor_key":
            vendor_keys.append(
                {
                    "field": name,
                    "udm_parent": resolved.get("path"),
                    "key": resolved.get("key"),
                    "description": resolved.get("description") or "",
                    "doc": resolved.get("doc"),
                    "lookup": True,
                }
            )
        else:
            if name in seen_unmatched:
                continue
            seen_unmatched.add(name)
            unmatched.append(
                {
                    "field": name,
                    "closest_path": resolved.get("path") or None,
                    "remainder": "_".join(resolved.get("remainder") or []),
                    "lookup": True,
                    "docs": LOOKUP_URLS,
                }
            )
    return {
        "paths": list(paths.values()),
        "vendor_keys": vendor_keys,
        "unmatched": unmatched,
        "enum_value_not_in_local_list": enum_misses,
        "needs_official_lookup": bool(unmatched or vendor_keys or enum_misses),
    }


def _fetch(url: str) -> str:
    if url in _PAGE_CACHE:
        return _PAGE_CACHE[url]
    request = urllib.request.Request(url, headers={"User-Agent": "secops-case-json-skill"})
    context = ssl.create_default_context()
    with urllib.request.urlopen(request, timeout=40, context=context) as response:
        text = response.read().decode("utf-8", errors="replace")
    _PAGE_CACHE[url] = text
    return text


def _needles(flat_name: str, resolved: dict) -> list[str]:
    """Search the field name and a dotted or underscored path. Not a short leftover like 'type'."""
    path = str(resolved.get("path") or "").strip(".")
    key = str(resolved.get("key") or "").strip(".")
    candidates = [flat_name, camel_to_snake(flat_name)]
    if path and ("." in path or "_" in path):
        candidates.append(path)
    if key and "_" in key:
        candidates.append(key)
    needles = []
    for needle in candidates:
        text = needle.strip()
        if text and text not in needles:
            needles.append(text)
    return needles


def _excerpts(page: str, needles: list[str], limit: int = 5) -> list[str]:
    if not needles:
        return []
    patterns = [
        re.compile(rf"(?<![A-Za-z0-9_]){re.escape(needle)}(?![A-Za-z0-9_])", re.IGNORECASE)
        for needle in needles
    ]
    hits = []
    for line in page.splitlines():
        if any(noise in line for noise in ("devsite", "data-category", "<span", "href=", "tooltip", "<script")):
            continue
        if not any(pattern.search(line) for pattern in patterns):
            continue
        clean = re.sub(r"<[^>]+>", " ", line)
        clean = re.sub(r"\s+", " ", clean).strip()
        if clean and clean not in hits:
            hits.append(clean[:400])
        if len(hits) >= limit:
            break
    return hits


def lookup_field(flat_name: str) -> dict[str, Any]:
    """Resolve locally. Fetch official pages when the local catalog does not match."""
    resolved = resolve_field(flat_name)
    result: dict[str, Any] = {"field": flat_name, "local": resolved}
    needs = resolved.get("status") != "matched" or bool(resolved.get("remainder"))
    if resolved.get("status") == "vendor_key":
        needs = True
    if not needs:
        result["official_lookup"] = "not_required"
        return result
    needles = _needles(flat_name, resolved)
    pages = []
    errors = []
    for url in LOOKUP_URLS:
        try:
            excerpts = _excerpts(_fetch(url), needles)
        except Exception as exc:  # noqa: BLE001 — return the failure, do not invent a field
            errors.append({"url": url, "error": str(exc)})
            continue
        pages.append({"url": url, "excerpts": excerpts, "found": bool(excerpts)})
    result["official_lookup"] = pages
    result["fetch_errors"] = errors
    result["found_in_official_docs"] = any(page["found"] for page in pages)
    result["caution"] = (
        "Use an excerpt only when it defines this field name or this path. "
        "metadata.event_type is the case-JSON field event_metadata_eventType, not event_type. "
        "If no excerpt defines the field, say it is not a published UDM field and cite the pages checked."
    )
    return result


def main() -> int:
    import sys

    if len(sys.argv) < 2:
        print("usage: lookup_udm_field.py FIELD [FIELD ...]", file=sys.stderr)
        return 2
    reports = [lookup_field(name) for name in sys.argv[1:]]
    print(json.dumps(reports if len(reports) > 1 else reports[0], indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
