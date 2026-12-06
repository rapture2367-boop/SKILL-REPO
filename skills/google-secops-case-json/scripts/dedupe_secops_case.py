#!/usr/bin/env python3
"""Deduplicate a Google SecOps SOAR case JSON export.

Understands:
- An ApiActionResultDataModel envelope (Get Case Details / Resources_GetActionResultsById)
- The JsonResult wrapper whose RawJson is a second JSON string
- A bare case object (alertCards / entities)

Prints one deduplicated JSON document to stdout. Facts that are the same value
under different keys are emitted once. Alias fields that disagree are both kept.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import udm_fields


# Explicit integers from the Siemplify SDK reference.
# https://docs.cloud.google.com/chronicle/docs/soar/reference/siemplify-module
CASE_PRIORITY_SCORE = {40: "Low", 60: "Medium", 80: "High", 100: "Critical"}

# Explicit integers from SiemplifyDataModel.InsightSeverity / InsightType.
# https://docs.cloud.google.com/chronicle/docs/soar/reference/siemplify-data-model-module
INSIGHT_SEVERITY = {0: "INFO", 1: "WARN", 2: "ERROR"}
INSIGHT_TYPE = {0: "General", 1: "Entity"}

# ActionStatusEnum is published as names, in this order, with no printed numbers.
# https://docs.cloud.google.com/chronicle/docs/reference/rest/v1alpha/ApiActionResultDataModel
# This export uses 2 for a finished result and 5 for the wall text "Action started",
# which are positions 2 and 5 in that list (COMPLETED, STARTED). Other integers are
# left raw: the dashboard SOARActionStatus enum uses different numbers (COMPLETED = 7)
# and must not be applied here.
ACTION_STATUS_CORROBORATED = {2: "COMPLETED", 5: "STARTED"}

ACTION_STATUS_ORDER = [
    "FAULTED",
    "ASYNC_PENDING",
    "COMPLETED",
    "PENDING_USER_INPUT",
    "PENDING_PREVIOUS_STEPS",
    "STARTED",
    "FAULTED_AND_SKIPPED",
    "HANDLED_TIMEDOUT",
    "UNHANDLED_TIMEDOUT",
    "TERMINATED",
    "NOT_RUN_AND_SKIPPED",
    "PENDING_ACTION_TIMEOUT",
    "PENDING_ACTION_TIMEOUT_AND_SKIPPED",
]

# REST CaseStatus list order. The Get Case Details example uses the string "Opened",
# not an integer. Index 1 is OPENED. Do not use ApiSyncCaseStatusEnum (OPENED = 0,
# CLOSED = 1) on this payload.
# https://docs.cloud.google.com/chronicle/docs/reference/rest/v1/projects.locations.instances.cases
REST_CASE_STATUS_ORDER = [
    "CASE_DATA_STATE_UNSPECIFIED",
    "OPENED",
    "CLOSED",
    "ALL",
    "MERGED",
    "CREATION_PENDING",
]

# Pairs observed as duplicate keys in the official Get Case Details example.
# Collapse only when the values are equal. displayName replaces the legacy title,
# but in the official example `name` and `displayName` are different strings.
ALIAS_PAIRS = [
    ("createTime", "creationTimeUnixTimeInMs"),
    ("updateTime", "modificationTimeUnixTimeInMs"),
    ("displayName", "name"),
    ("displayName", "title"),
    ("assignee", "assignedUser"),
    ("important", "isImportant"),
    ("incident", "isIncident"),
    ("overflowCase", "isOverflowCase"),
    ("manualCase", "isManualCase"),
    ("manual", "isManualAlert"),
    ("eventsCount", "eventCount"),
    ("deviceProduct", "product"),
    ("deviceVendor", "vendor"),
    ("alertsSla", "alertSla"),
]

# Entity property names that restate a boolean or identity already on the entity.
# https://docs.cloud.google.com/chronicle/docs/reference/rest/v1beta/projects.locations.instances.cases.caseAlerts.involvedEntities
FLAG_TO_FIELD = {
    "issuspicious": "suspicious",
    "isattacker": "attacker",
    "isartifact": "artifact",
    "isenriched": "enriched",
    "isvulnerable": "vulnerable",
    "ispivot": "pivot",
    "ismanuallycreated": "manuallycreated",
    "isinternalasset": "internal",
    "isinternal": "internal",
    "istestcase": "istestcase",
    "network_priority": "networkpriority",
    "networkpriority": "networkpriority",
    "type": "type",
    "environment": "environment",
    "alert_id": "alertidentifier",
    "identifier": "identifier",
    "originalidentifier": "identifier",
}

FLOW_ACTIONS = {"IfFlowCondition", "EntitySelection", "OutputAction", "NestedAction"}

JSON_STRING_KEYS = {
    "resultjsonobject",
    "targetedentitiesjsonobject",
    "resultentitiesjsonobject",
    "additionalproperties",
    "activitydatajson",
    "scriptparametersentityfields",
    "newvaluejson",
    "rawjson",
    "entitydata",
}

UDM_NOUNS = ("principal", "src", "target", "intermediary", "observer", "about")


def load_json(path: Path) -> Any:
    text = path.read_text(encoding="utf-8-sig")
    return json.loads(text)


def maybe_parse_json_string(value: Any) -> Any:
    if not isinstance(value, str):
        return value
    stripped = value.strip()
    if not stripped or stripped[0] not in "[{":
        return value
    try:
        return json.loads(stripped)
    except json.JSONDecodeError:
        return value


def decode_known_strings(value: Any, parent_key: str | None = None) -> Any:
    if isinstance(value, dict):
        out = {}
        for key, item in value.items():
            decoded = item
            if key.lower() in JSON_STRING_KEYS or key.lower().endswith("jsonobject"):
                decoded = maybe_parse_json_string(item)
            out[key] = decode_known_strings(decoded, key)
        return out
    if isinstance(value, list):
        return [decode_known_strings(item, parent_key) for item in value]
    return value


def first(obj: dict, *names: str, default: Any = None) -> Any:
    for name in names:
        if name in obj:
            return obj[name]
    lower = {k.lower(): k for k in obj}
    for name in names:
        hit = lower.get(name.lower())
        if hit is not None:
            return obj[hit]
    return default


def norm_scalar(value: Any) -> Any:
    if isinstance(value, str):
        text = value.strip()
        lowered = text.casefold()
        if lowered == "true":
            return True
        if lowered == "false":
            return False
        if lowered in {"", "null", "none"}:
            return None
        return text
    return value


def same(left: Any, right: Any) -> bool:
    a = norm_scalar(left)
    b = norm_scalar(right)
    if a is None and b is None:
        return True
    if isinstance(a, str) and isinstance(b, str):
        return a.casefold() == b.casefold()
    return a == b


def blank(value: Any) -> bool:
    value = norm_scalar(value)
    return value is None or value == "" or value == [] or value == {}


def epoch_ms(value: Any) -> str | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    if value < 10**11 or value > 10**14:
        return None
    moment = datetime.fromtimestamp(value / 1000, tz=timezone.utc)
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


def time_field(value: Any) -> Any:
    if blank(value):
        return None
    iso = epoch_ms(value)
    if iso:
        return {"epoch_ms": int(value), "utc": iso}
    if isinstance(value, str):
        return value
    return value


def priority_label(value: Any) -> dict[str, Any]:
    if isinstance(value, str):
        text = value.strip()
        compact = re.sub(r"[^a-z]", "", text.casefold())
        for name in ("informative", "low", "medium", "high", "critical"):
            if compact == name or compact == f"priority{name}":
                return {"raw": value, "label": name.capitalize() if name != "informative" else "Informative"}
        return {"raw": value, "label": text}
    if isinstance(value, int) and value in CASE_PRIORITY_SCORE:
        return {
            "raw": value,
            "label": CASE_PRIORITY_SCORE[value],
            "doc": "https://docs.cloud.google.com/chronicle/docs/soar/reference/siemplify-module",
        }
    return {"raw": value, "label": None, "untranslated": True}


def case_status_label(value: Any, closure: Any) -> dict[str, Any]:
    if isinstance(value, str):
        return {"raw": value, "label": value}
    if isinstance(value, int) and 0 <= value < len(REST_CASE_STATUS_ORDER):
        label = REST_CASE_STATUS_ORDER[value]
        closed = isinstance(closure, dict) and any(not blank(v) for v in closure.values())
        conflict = (label == "OPENED" and closed) or (label == "CLOSED" and not closed and closure == {})
        return {
            "raw": value,
            "label": label,
            "basis": "REST CaseStatus declaration order, not ApiSyncCaseStatusEnum",
            "conflict_with_closure": conflict,
            "doc": "https://docs.cloud.google.com/chronicle/docs/reference/rest/v1/projects.locations.instances.cases",
        }
    return {"raw": value, "label": None, "untranslated": True}


def action_status_label(value: Any, result_text: str | None = None) -> dict[str, Any]:
    if isinstance(value, str):
        return {"raw": value, "label": value}
    if not isinstance(value, int):
        return {"raw": value, "label": None, "untranslated": True}
    if value in ACTION_STATUS_CORROBORATED:
        return {
            "raw": value,
            "label": ACTION_STATUS_CORROBORATED[value],
            "basis": "ActionStatusEnum list position, corroborated by result text in this export shape",
            "doc": "https://docs.cloud.google.com/chronicle/docs/reference/rest/v1alpha/ApiActionResultDataModel",
        }
    if 0 <= value < len(ACTION_STATUS_ORDER):
        return {
            "raw": value,
            "label": None,
            "candidate": ACTION_STATUS_ORDER[value],
            "untranslated": True,
            "note": "Candidate is the 0-based ActionStatusEnum list position. The doc does not print this integer, so it is not asserted.",
        }
    return {"raw": value, "label": None, "untranslated": True}


def collapse_aliases(obj: dict, report: list[dict]) -> dict:
    out = dict(obj)
    for canonical, alias in ALIAS_PAIRS:
        if canonical not in out or alias not in out:
            continue
        if same(out[canonical], out[alias]):
            report.append(
                {
                    "kept": canonical,
                    "dropped": alias,
                    "reason": "equal alias",
                }
            )
            out.pop(alias, None)
        else:
            report.append(
                {
                    "kept_both": [canonical, alias],
                    "reason": "alias values differ",
                }
            )
    return out


def slim_sla(value: Any) -> Any:
    if not isinstance(value, dict):
        return value
    status = first(value, "expirationStatus", "expiration_status")
    times = [
        first(value, "slaExpirationTime", "slaExpirationUnixTime"),
        first(value, "criticalExpirationTime", "criticalExpirationUnixTime"),
        first(value, "remainingTimeSinceLastPause"),
    ]
    no_clock = str(status).casefold() in {"nosla", "no_sla"} and all(
        t in (None, -1) or blank(t) for t in times
    )
    if no_clock:
        return {"expirationStatus": status}
    slim = {}
    for key, item in value.items():
        if item in (None, -1) or blank(item):
            continue
        if "time" in key.lower() or key.lower().endswith("unix"):
            slim[key] = time_field(item)
        else:
            slim[key] = item
    return slim or None


def entity_key(entity_type: Any, identifier: Any) -> tuple[str, str] | None:
    if blank(identifier):
        return None
    kind = str(entity_type or "UNKNOWN").strip().upper()
    ident = str(identifier).strip()
    if kind in {"HOSTNAME", "USERUNIQNAME", "EMAILSUBJECT", "DOMAIN"}:
        ident_key = ident.casefold()
    else:
        ident_key = ident
    return kind, ident_key


def entity_items(entity: dict) -> list[dict]:
    items = []
    for group in entity.get("fields") or entity.get("Fields") or []:
        if not isinstance(group, dict):
            continue
        highlighted = bool(
            group.get("highlighted")
            or group.get("isHighlight")
            or group.get("IsHighlight")
        )
        group_name = group.get("displayName") or group.get("groupName") or group.get("GroupName")
        for item in group.get("items") or group.get("Items") or []:
            if not isinstance(item, dict):
                continue
            items.append(
                {
                    "name": item.get("originalName") or item.get("OriginalName") or item.get("name") or item.get("Name"),
                    "display": item.get("name") or item.get("Name"),
                    "value": item.get("value") if "value" in item else item.get("Value"),
                    "group": group_name,
                    "highlighted": highlighted or bool(item.get("highlighted")),
                }
            )
    props = entity.get("Properties")
    if isinstance(props, list):
        for prop in props:
            if isinstance(prop, dict) and "Key" in prop:
                items.append(
                    {
                        "name": prop.get("Key"),
                        "display": prop.get("Key"),
                        "value": prop.get("Value"),
                        "group": "Properties",
                        "highlighted": False,
                    }
                )
    return items


def entity_identity(entity: dict) -> tuple[Any, Any]:
    identifier = first(entity, "identifier", "Identifier")
    kind = first(entity, "type", "Type", "entityType", "EntityType")
    if blank(identifier):
        for item in entity_items(entity):
            if str(item.get("name") or "").casefold() == "identifier":
                identifier = item.get("value")
                break
    return kind, identifier


class EntityIndex:
    def __init__(self) -> None:
        self.rows: dict[tuple[str, str], dict] = {}
        self.order: list[tuple[str, str]] = []

    def upsert(self, kind: Any, identifier: Any, **patch: Any) -> dict | None:
        key = entity_key(kind, identifier)
        if key is None:
            return None
        row = self.rows.get(key)
        if row is None:
            row = {
                "type": str(kind or "UNKNOWN").strip().upper(),
                "identifier": str(identifier).strip(),
                "roles": [],
                "links": [],
                "attributes": [],
                "sources": [],
                "flags": {},
            }
            self.rows[key] = row
            self.order.append(key)
        self._merge(row, patch)
        return row

    def _merge(self, row: dict, patch: dict) -> None:
        for source in patch.get("sources") or []:
            if source not in row["sources"]:
                row["sources"].append(source)
        for role in patch.get("roles") or []:
            if role not in row["roles"]:
                row["roles"].append(role)
        for link in patch.get("links") or []:
            if link not in row["links"]:
                row["links"].append(link)
        flags = patch.get("flags") or {}
        for name, value in flags.items():
            if name not in row["flags"] or row["flags"][name] in (None, False):
                row["flags"][name] = value
        for attr in patch.get("attributes") or []:
            self._add_attr(row, attr)
        for field in ("id", "alert_identifier", "network_name", "network_priority", "suspicious"):
            if patch.get(field) not in (None, "") and row.get(field) in (None, ""):
                row[field] = patch[field]
        if patch.get("suspicious") is True:
            row["suspicious"] = True

    def _add_attr(self, row: dict, attr: dict) -> None:
        name = attr.get("name")
        value = attr.get("value")
        if blank(value) or blank(name):
            return
        if same(value, row["identifier"]):
            return
        if str(name).casefold().startswith("raw_") and same(value, row["identifier"]):
            return
        for existing in row["attributes"]:
            if same(existing["value"], value) and str(existing["name"]).casefold() == str(name).casefold():
                existing["highlighted"] = existing["highlighted"] or attr.get("highlighted", False)
                return
            if same(existing["value"], value) and _same_attr_stem(existing["name"], name):
                existing["highlighted"] = existing["highlighted"] or attr.get("highlighted", False)
                if name not in existing.setdefault("also_named", []):
                    existing["also_named"].append(name)
                return
        row["attributes"].append(
            {
                "name": name,
                "value": norm_scalar(value) if isinstance(value, str) else value,
                "highlighted": bool(attr.get("highlighted")),
            }
        )

    def get(self, kind: Any, identifier: Any) -> dict | None:
        key = entity_key(kind, identifier)
        if key is None:
            return None
        return self.rows.get(key)

    def find_identifier(self, value: Any) -> dict | None:
        if blank(value):
            return None
        for row in self.rows.values():
            if same(row["identifier"], value):
                return row
        return None

    def list(self) -> list[dict]:
        emitted = []
        for key in self.order:
            row = dict(self.rows[key])
            flags = row.get("flags") or {}
            row["flags_true"] = sorted(name for name, value in flags.items() if value is True)
            row.pop("flags", None)
            if not row["flags_true"]:
                row.pop("flags_true")
            emitted.append(row)
        return emitted


def _same_attr_stem(left: Any, right: Any) -> bool:
    def stem(name: Any) -> str:
        text = str(name or "").casefold()
        text = text.removeprefix("raw_event_").removeprefix("raw_")
        text = text.replace("_asset_", "_")
        text = re.sub(r"_\d+$", "", text)
        return text

    return stem(left) == stem(right) and stem(left) != ""


def flags_from_entity(entity: dict) -> dict[str, Any]:
    mapping = {
        "suspicious": ("suspicious", "IsSuspicious"),
        "attacker": ("attacker", "IsAttacker"),
        "artifact": ("artifact", "IsArtifact"),
        "enriched": ("enriched", "IsEnriched"),
        "vulnerable": ("vulnerable", "IsVulnerable"),
        "pivot": ("pivot", "IsPivot"),
        "internal": ("internal", "IsInternal", "IsInternalAsset"),
        "manually_created": ("manuallyCreated", "IsManuallyCreated"),
    }
    flags = {}
    for label, names in mapping.items():
        value = first(entity, *names)
        if value is not None:
            flags[label] = bool(norm_scalar(value)) if not isinstance(value, bool) else value
    return flags


def absorb_entity(index: EntityIndex, entity: dict, source: str) -> None:
    if not isinstance(entity, dict):
        return
    kind, identifier = entity_identity(entity)
    if blank(identifier) and isinstance(entity.get("entity"), dict):
        absorb_entity(index, entity["entity"], source)
        return
    flags = flags_from_entity(entity)
    attributes = []
    for item in entity_items(entity):
        fname = str(item.get("name") or "")
        mapped = FLAG_TO_FIELD.get(fname.casefold().replace(" ", ""))
        if mapped:
            continue
        if fname.casefold() in {"network_name", "networkname"}:
            continue
        attributes.append(item)
    extra = entity.get("additionalProperties") or entity.get("AdditionalProperties")
    if isinstance(extra, dict):
        for key, value in extra.items():
            mapped = FLAG_TO_FIELD.get(str(key).casefold().replace(" ", ""))
            if mapped or blank(value):
                continue
            if str(key).casefold().startswith("raw_") and same(value, identifier):
                continue
            attributes.append({"name": key, "value": value, "highlighted": False})
    network_name = first(entity, "networkName", "networkTitle", "Network_Name")
    for item in entity_items(entity):
        if str(item.get("name") or "").casefold() in {"network_name", "networkname"} and blank(network_name):
            network_name = item.get("value")
    index.upsert(
        kind,
        identifier,
        sources=[source],
        flags=flags,
        attributes=attributes,
        id=first(entity, "id", "Id"),
        alert_identifier=first(entity, "alertIdentifier", "AlertIdentifier"),
        network_name=network_name,
        network_priority=first(entity, "networkPriority", "Network_Priority"),
        suspicious=flags.get("suspicious"),
    )


def absorb_cards(index: EntityIndex, cards: list, source: str, parent: tuple | None = None) -> None:
    for card in cards or []:
        if not isinstance(card, dict):
            continue
        kind = card.get("type") or card.get("Type")
        identifier = card.get("identifier") or card.get("Identifier")
        link = None
        if parent and identifier:
            link = {
                "type": parent[0],
                "identifier": parent[1],
                "direction": card.get("direction"),
            }
        index.upsert(
            kind,
            identifier,
            sources=[source],
            suspicious=bool(card.get("suspicious")) if card.get("suspicious") is not None else None,
            links=[link] if link else [],
            flags={"suspicious": True} if card.get("suspicious") is True else {},
        )
        absorb_cards(
            index,
            card.get("linkedEntities") or [],
            source,
            (str(kind or "").upper(), str(identifier or "")),
        )
        # Record the edge on the parent as well.
        if parent and identifier:
            index.upsert(
                parent[0],
                parent[1],
                links=[
                    {
                        "type": str(kind or "").upper(),
                        "identifier": str(identifier),
                        "direction": card.get("direction"),
                    }
                ],
            )


def parse_udm_name(name: str) -> dict[str, Any]:
    """Split a flattened Chronicle event field into a comparable path.

    These names are the same principal IP when the values match:
    `event_principal_ip_1`, `event_principal_asset_ip_1`, `event_aggr_principal_ip`.
    `event_intermediary_1_asset_hostname` is the asset copy of
    `event_intermediary_1_hostname`. Asset and aggregate copies are marked so
    they can be dropped. Indexed rule labels are paired later.
    """
    text = name
    aggregate = False
    if text.startswith("event_aggr_"):
        aggregate = True
        text = "event_" + text[len("event_aggr_") :]
    noun = None
    body = text
    index = None
    asset = False
    if text.startswith("event_"):
        body = text[len("event_") :]
        for candidate in UDM_NOUNS:
            prefix = candidate + "_"
            if body.startswith(prefix):
                noun = candidate
                body = body[len(prefix) :]
                break
        indexed = re.match(r"(\d+)_(.+)", body)
        if indexed:
            index = int(indexed.group(1))
            body = indexed.group(2)
        if body.startswith("asset_"):
            asset = True
            body = body[len("asset_") :]
        trailing = re.match(r"(.+)_(\d+)$", body)
        if trailing:
            index = int(trailing.group(2)) if index is None else index
            body = trailing.group(1)
    return {
        "noun": noun,
        "leaf": body,
        "index": index,
        "asset": asset,
        "aggregate": aggregate,
        "raw_name": name,
    }


def dedupe_event_fields(groups: list) -> dict[str, Any]:
    items = []
    for group in groups or []:
        if not isinstance(group, dict):
            continue
        highlighted = bool(group.get("isHighlight") or group.get("IsHighlight") or group.get("highlighted"))
        group_name = group.get("groupName") or group.get("GroupName")
        for item in group.get("items") or group.get("Items") or []:
            if not isinstance(item, dict):
                continue
            name = item.get("originalName") or item.get("OriginalName") or item.get("name")
            value = item.get("value") if "value" in item else item.get("Value")
            if blank(name) or blank(value):
                continue
            items.append(
                {
                    "name": str(name),
                    "value": value,
                    "group": group_name,
                    "highlighted": highlighted,
                }
            )
    before = len(items)

    # Exact field-name duplicates (highlighted group repeats the default group).
    by_name: dict[str, dict] = {}
    for item in items:
        key = item["name"].casefold()
        existing = by_name.get(key)
        if existing is None:
            by_name[key] = dict(item)
        else:
            existing["highlighted"] = existing["highlighted"] or item["highlighted"]
    items = list(by_name.values())

    # Pair detection[n].ruleLabels[i].key/value into one map, then drop the flat copies.
    label_pairs: dict[tuple, dict] = {}
    consumed = set()
    for item in items:
        match = re.fullmatch(r"detection_(\d+)_ruleLabels_(\d+)_(key|value)", item["name"])
        if not match:
            continue
        slot = (match.group(1), match.group(2))
        label_pairs.setdefault(slot, {})[match.group(3)] = item["value"]
        consumed.add(item["name"])
    rule_labels = {}
    for (_det, _idx), pair in sorted(label_pairs.items()):
        if "key" in pair:
            rule_labels[str(pair["key"])] = pair.get("value")
    flat_labels = {}
    for item in items:
        match = re.fullmatch(r"detection_ruleLabels_(.+)", item["name"])
        if match:
            flat_labels[match.group(1)] = item["value"]
            if match.group(1) in rule_labels and same(rule_labels[match.group(1)], item["value"]):
                consumed.add(item["name"])

    kept: list[dict] = []
    for item in items:
        if item["name"] in consumed:
            continue
        parsed = parse_udm_name(item["name"])
        parsed.update(item)
        duplicate = False
        for other in kept:
            if not same(other["value"], item["value"]):
                continue
            same_noun = other.get("noun") == parsed.get("noun") and other.get("leaf") == parsed.get("leaf")
            same_index = other.get("index") == parsed.get("index") or other.get("index") is None or parsed.get("index") is None
            if same_noun and other.get("noun") and same_index and (parsed["asset"] or parsed["aggregate"] or other.get("asset") or other.get("aggregate")):
                other["highlighted"] = other["highlighted"] or item["highlighted"]
                other.setdefault("collapsed_from", []).append(item["name"])
                # Prefer the plain noun field as the surviving name.
                if (other.get("asset") or other.get("aggregate")) and not parsed["asset"] and not parsed["aggregate"]:
                    other["name"] = item["name"]
                    other["asset"] = False
                    other["aggregate"] = False
                duplicate = True
                break
        if not duplicate:
            kept.append(parsed)

    # One fact per distinct value. Every source field is listed once on that fact,
    # including names that were collapsed as asset or aggregate copies.
    facts_by_value: dict[str, dict] = {}
    for item in kept:
        value = item["value"]
        if isinstance(value, str) and not re.fullmatch(r"\d{4}-\d{2}-\d{2}T.+", value):
            value = norm_scalar(value)
        token = json.dumps(value, sort_keys=True, default=str).casefold()
        fact = facts_by_value.setdefault(
            token,
            {"value": value, "fields": [], "nouns": [], "highlighted": False},
        )
        names = [item["name"], *item.get("collapsed_from", [])]
        for field_name in names:
            if field_name not in fact["fields"]:
                fact["fields"].append(field_name)
            parsed = parse_udm_name(field_name)
            if parsed.get("noun") and parsed["noun"] not in fact["nouns"]:
                fact["nouns"].append(parsed["noun"])
        fact["highlighted"] = fact["highlighted"] or item["highlighted"]

    facts = sorted(
        facts_by_value.values(),
        key=lambda fact: (not fact["highlighted"], str(fact["fields"][0] if fact["fields"] else "")),
    )
    return {
        "field_count_before": before,
        "field_count_after": len(facts),
        "facts": facts,
        "rule_labels": rule_labels or flat_labels,
    }


def assign_event_roles(index: EntityIndex, deduped_event: dict) -> None:
    for fact in deduped_event.get("facts") or []:
        row = index.find_identifier(fact["value"])
        if row is None:
            continue
        for noun in fact.get("nouns") or []:
            if noun not in row["roles"]:
                row["roles"].append(noun)


def dedupe_activities(activities: list, insight_ids: set) -> dict[str, Any]:
    comments: list[dict] = []
    seen_comment_ids = set()
    seen_comment_text = set()
    insights_skipped = 0
    status_notes = []
    actions = []

    for activity in activities or []:
        if not isinstance(activity, dict):
            continue
        kind = str(first(activity, "activityType", "activity_type") or "")
        data = first(activity, "activityDataJson", "activity_data") or {}
        if isinstance(data, str):
            data = maybe_parse_json_string(data)
        if not isinstance(data, dict):
            data = {"text": data}
        when = time_field(first(activity, "createTime", "creationTimeUnixTimeInMs"))

        if kind in {"CaseInsight", "CASE_INSIGHT"}:
            insight_id = data.get("id") or data.get("Id")
            if insight_id in insight_ids:
                insights_skipped += 1
                continue

        if kind in {"CaseComment", "CASE_COMMENT"}:
            text = data.get("commentForClient") or data.get("comment") or data.get("Comment")
            comment_id = data.get("commentId") or data.get("id")
            norm_text = re.sub(r"\s+", " ", str(text or "")).strip().casefold()
            if comment_id in seen_comment_ids or (norm_text and norm_text in seen_comment_text):
                continue
            if comment_id is not None:
                seen_comment_ids.add(comment_id)
            if norm_text:
                seen_comment_text.add(norm_text)
            if not blank(text):
                comments.append({"id": comment_id, "text": str(text).strip(), "time": when})
            continue

        if kind in {"CaseStatusChange", "CASE_STATUS_CHANGE"}:
            comment = data.get("comment") or ""
            if isinstance(comment, str) and "executed a manual action" in comment.lower():
                status_notes.append({"time": when, "text": re.sub(r"\s+", " ", comment).strip()})
            elif not blank(comment):
                status_notes.append({"time": when, "text": re.sub(r"\s+", " ", str(comment)).strip()})
            continue

        if kind in {"CaseAction", "CASE_ACTION"}:
            result = data.get("ActionResult") or data.get("result_message") or ""
            result_text = result if isinstance(result, str) else json.dumps(result, default=str)
            result_text = result_text.strip()
            name = data.get("ActionName") or data.get("ActionIdentifier")
            # A wall "Action started" row is the in-progress duplicate of a later result
            # only when another row exists. The caller folds that after the loop.
            actions.append(
                {
                    "id": data.get("Id") or data.get("id"),
                    "integration": data.get("Integration") or data.get("integration"),
                    "action": name,
                    "status": action_status_label(data.get("Status"), result_text),
                    "result": re.sub(r"\s+", " ", result_text).strip(),
                    "user": data.get("ExecutingUser") or data.get("CreatorFullName"),
                    "time": when,
                    "alert": data.get("AlertIdentifier"),
                    "flow": str(name) in FLOW_ACTIONS,
                }
            )

    # Drop "Action started" when the same action id also has a finished result.
    finished_ids = {
        action["id"]
        for action in actions
        if action.get("result") and action["result"].casefold() != "action started"
    }
    actions = [
        action
        for action in actions
        if not (action.get("result", "").casefold() == "action started" and action.get("id") in finished_ids)
    ]

    # Collapse identical flow-step results. Keep integration actions even when
    # the sentence is similar, but still count exact duplicates.
    flow = []
    integration = []
    flow_buckets: dict[tuple, dict] = {}
    integration_buckets: dict[tuple, dict] = {}
    for action in actions:
        key = (
            str(action.get("integration") or ""),
            str(action.get("action") or ""),
            action.get("result", "").casefold(),
        )
        bucket_map = flow_buckets if action["flow"] else integration_buckets
        bucket = bucket_map.get(key)
        if bucket is None:
            bucket = {k: v for k, v in action.items() if k != "flow"}
            bucket["count"] = 1
            bucket_map[key] = bucket
        else:
            bucket["count"] += 1
    flow = list(flow_buckets.values())
    integration = list(integration_buckets.values())

    # Comment text repeated by "Comment added to case: ..."
    comment_norms = {re.sub(r"\s+", " ", c["text"]).strip().casefold() for c in comments}
    pruned = []
    comments_folded = 0
    for action in integration:
        result = action.get("result") or ""
        match = re.match(r"comment added to case:\s*(.*)", result, flags=re.I)
        if match and match.group(1).strip().casefold() in comment_norms:
            comments_folded += action["count"]
            action = dict(action)
            action["result"] = "Comment added to case (text kept once under comments)."
        pruned.append(action)
    pruned = _rebucket_actions(pruned)

    return {
        "comments": comments,
        "status_notes": _unique_texts(status_notes),
        "flow_steps": flow,
        "integration_actions": pruned,
        "action_results": _results_said_once(pruned),
        "insights_already_in_insights_array": insights_skipped,
        "comment_actions_folded_into_comments": comments_folded,
        "action_rows_before": len(activities or []),
    }


def _rebucket_actions(actions: list[dict]) -> list[dict]:
    buckets: dict[tuple, dict] = {}
    order: list[tuple] = []
    for action in actions:
        key = (
            str(action.get("integration") or ""),
            str(action.get("action") or ""),
            str(action.get("result") or "").casefold(),
        )
        bucket = buckets.get(key)
        if bucket is None:
            buckets[key] = dict(action)
            order.append(key)
        else:
            bucket["count"] = bucket.get("count", 1) + action.get("count", 1)
    return [buckets[key] for key in order]


def _results_said_once(actions: list[dict]) -> list[dict]:
    """Group integration actions that share one result sentence."""
    groups: dict[str, dict] = {}
    order: list[str] = []
    for action in actions:
        text = re.sub(r"\s+", " ", str(action.get("result") or "")).strip()
        token = text.casefold()
        group = groups.get(token)
        if group is None:
            group = {"result": text, "count": 0, "actions": []}
            groups[token] = group
            order.append(token)
        group["count"] += action.get("count", 1)
        group["actions"].append(
            {
                "integration": action.get("integration"),
                "action": action.get("action"),
                "count": action.get("count", 1),
                "status": (action.get("status") or {}).get("label") or (action.get("status") or {}).get("raw"),
            }
        )
    return [groups[token] for token in order]


def _fold_actions_that_repeat_insights(wall: dict, insights: list[dict]) -> None:
    bodies = []
    for insight in insights:
        text = re.sub(r"\s+", " ", str(insight.get("content") or "")).strip().casefold()
        if len(text) >= 40:
            bodies.append(text[:120])
    if not bodies:
        return
    changed = False
    for action in wall.get("integration_actions") or []:
        result = re.sub(r"\s+", " ", str(action.get("result") or "")).casefold()
        if any(body in result for body in bodies):
            action["result"] = "Insight added. Content is kept once under insights."
            changed = True
    if changed:
        wall["integration_actions"] = _rebucket_actions(wall["integration_actions"])
        wall["action_results"] = _results_said_once(wall["integration_actions"])


def _unique_texts(notes: list[dict]) -> list[dict]:
    seen = set()
    out = []
    for note in notes:
        token = note.get("text", "").casefold()
        if token in seen:
            continue
        seen.add(token)
        out.append(note)
    return out


def slim_alert(alert: dict, report: list[dict]) -> dict:
    collapsed = collapse_aliases(alert, report)
    extra = collapsed.get("additionalProperties")
    if isinstance(extra, dict):
        dropped = []
        for key, value in list(extra.items()):
            for existing in collapsed.values():
                if same(existing, value):
                    dropped.append(key)
                    break
        if dropped:
            report.append({"alert_additional_properties_dropped": dropped, "reason": "value already on the alert"})
            for key in dropped:
                extra.pop(key, None)
        collapsed["additionalProperties"] = extra or None
    out = {
        "id": collapsed.get("id"),
        "identifier": collapsed.get("identifier"),
        "name": collapsed.get("displayName") or collapsed.get("name") or collapsed.get("title"),
        "status": collapsed.get("status"),
        "priority": priority_label(collapsed.get("priority")),
        "time": time_field(collapsed.get("startTime") or collapsed.get("startTimeUnixTimeInMs")),
        "end_time": time_field(collapsed.get("endTime")),
        "events_count": collapsed.get("eventsCount") or collapsed.get("eventCount"),
        "rule_generator": collapsed.get("ruleGenerator"),
        "device_vendor": collapsed.get("deviceVendor") or collapsed.get("vendor"),
        "device_product": collapsed.get("deviceProduct") or collapsed.get("product"),
        "playbook_attached": collapsed.get("playbookAttached"),
        "playbook_run_count": collapsed.get("playbookRunCount"),
        "workflows_status_raw": collapsed.get("workflowsStatus"),
        "workflows_status_note": (
            "No published integer for this alert workflowsStatus. "
            "The playbook-run status enum numbers COMPLETED as 2, FAILED as 3, TERMINATED as 5, and NONE as 8, "
            "so this integer is left untranslated."
            if isinstance(collapsed.get("workflowsStatus"), int)
            else None
        ),
        "source_url": collapsed.get("sourceUrl"),
        "source_rule_url": collapsed.get("sourceRuleUrl"),
        "siem_alert_id": collapsed.get("siemAlertId") or collapsed.get("ticketId"),
        "case_id": collapsed.get("caseId"),
        "manual": collapsed.get("manual") if "manual" in collapsed else collapsed.get("isManualAlert"),
        "sla": slim_sla(collapsed.get("sla")),
        "remaining_additional_properties": collapsed.get("additionalProperties") or None,
    }
    return {k: v for k, v in out.items() if not blank(v)}


def slim_case(case: dict, report: list[dict]) -> dict:
    collapsed = collapse_aliases(case, report)
    closure = collapsed.get("closureDetails")
    sla_top = {
        "slaExpirationUnixTime": collapsed.get("slaExpirationUnixTime"),
        "slaCriticalExpirationUnixTime": collapsed.get("slaCriticalExpirationUnixTime"),
    }
    sla = slim_sla(collapsed.get("sla"))
    # Top-level SLA timestamps repeat sla.slaExpirationTime. Drop them when equal or empty.
    if isinstance(collapsed.get("sla"), dict):
        if same(sla_top["slaExpirationUnixTime"], collapsed["sla"].get("slaExpirationTime")) or sla_top["slaExpirationUnixTime"] in (None, -1):
            report.append({"dropped": "slaExpirationUnixTime", "reason": "repeated by sla.slaExpirationTime or empty"})
        if same(sla_top["slaCriticalExpirationUnixTime"], collapsed["sla"].get("criticalExpirationTime")) or sla_top["slaCriticalExpirationUnixTime"] in (None, -1):
            report.append({"dropped": "slaCriticalExpirationUnixTime", "reason": "repeated by sla.criticalExpirationTime or empty"})
    out = {
        "id": collapsed.get("id"),
        "title": collapsed.get("displayName") or collapsed.get("name"),
        "description": collapsed.get("description") or None,
        "priority": priority_label(collapsed.get("priority")),
        "status": case_status_label(collapsed.get("status"), closure if isinstance(closure, dict) else None),
        "stage": collapsed.get("stage"),
        "environment": collapsed.get("environment"),
        "type": collapsed.get("type"),
        "assignee": collapsed.get("assignee") or collapsed.get("assignedUser"),
        "important": collapsed.get("important") if "important" in collapsed else collapsed.get("isImportant"),
        "incident": collapsed.get("incident") if "incident" in collapsed else collapsed.get("isIncident"),
        "overflow": collapsed.get("overflowCase") if "overflowCase" in collapsed else collapsed.get("isOverflowCase"),
        "manual": collapsed.get("manualCase") if "manualCase" in collapsed else collapsed.get("isManualCase"),
        "score": collapsed.get("score"),
        "workflow_status": collapsed.get("workflowStatus"),
        "source": collapsed.get("source"),
        "alert_count": collapsed.get("alertCount"),
        "involved_suspicious_entity": collapsed.get("involvedSuspiciousEntity"),
        "tags": collapsed.get("tags") or [],
        "products": collapsed.get("products") or [],
        "tasks": collapsed.get("tasks") or [],
        "created": time_field(collapsed.get("createTime") or collapsed.get("creationTimeUnixTimeInMs")),
        "updated": time_field(collapsed.get("updateTime") or collapsed.get("modificationTimeUnixTimeInMs")),
        "start_time": time_field(collapsed.get("startTimeUnixTimeInMs")),
        "end_time": time_field(collapsed.get("endTimeUnixTimeInMs")),
        "sla": sla,
        "stage_sla": slim_sla(collapsed.get("stageSla")),
        "alerts_sla": slim_sla(collapsed.get("alertsSla") or collapsed.get("alertSla")),
        "is_test_case": collapsed.get("isTestCase"),
    }
    return {k: v for k, v in out.items() if v not in (None, [], {})}


def unwrap(payload: Any) -> tuple[dict | None, dict | None, dict]:
    """Return (envelope, case, notes)."""
    notes: dict[str, Any] = {"decoded_json_strings": True}
    data = decode_known_strings(payload)
    if isinstance(data, list):
        notes["top_level"] = "list"
        return None, None, notes
    if not isinstance(data, dict):
        notes["top_level"] = type(data).__name__
        return None, None, notes

    envelope = None
    case = None
    if first(data, "ResultJsonObject", "resultJsonObject") is not None or first(data, "ActionIdentifier", "actionIdentifier"):
        envelope = data
        result = first(data, "ResultJsonObject", "resultJsonObject") or {}
        if isinstance(result, dict):
            json_result = result.get("JsonResult") or result.get("jsonResult") or result
            if isinstance(json_result, dict) and "RawJson" in json_result:
                raw = json_result["RawJson"]
                case = raw if isinstance(raw, dict) else None
                notes["case_location"] = "ResultJsonObject.JsonResult.RawJson"
            elif isinstance(json_result, dict) and ("alertCards" in json_result or "entities" in json_result):
                case = json_result
                notes["case_location"] = "ResultJsonObject.JsonResult"
        notes["shape"] = "action_result"
    elif "JsonResult" in data and isinstance(data["JsonResult"], dict):
        raw = data["JsonResult"].get("RawJson")
        case = raw if isinstance(raw, dict) else None
        notes["shape"] = "json_result"
        notes["case_location"] = "JsonResult.RawJson"
    elif any(k in data for k in ("alertCards", "entities", "entityCards", "activities")):
        case = data
        notes["shape"] = "case"
        notes["case_location"] = "root"
    else:
        notes["shape"] = "unknown"
    return envelope, case, notes


def envelope_summary(envelope: dict | None) -> dict | None:
    if not envelope:
        return None
    targeted = first(envelope, "TargetedEntitiesJsonObject", "targetedEntitiesJsonObject")
    result_entities = first(envelope, "ResultEntitiesJsonObject", "resultEntitiesJsonObject")
    identical = targeted == result_entities and targeted not in (None, [], "")
    summary = {
        "id": first(envelope, "Id", "id"),
        "action": first(envelope, "ActionIdentifier", "actionIdentifier"),
        "integration": first(envelope, "Integration", "integration"),
        "provider": first(envelope, "ProviderIdentifier", "providerIdentifier"),
        "case_id": first(envelope, "CaseId", "caseId"),
        "alert_display_name": first(envelope, "AlertDisplayName", "alertDisplayName"),
        "message": first(envelope, "Message", "message"),
        "result_name": first(envelope, "ResultName", "resultName"),
        "result_value": norm_scalar(first(envelope, "ResultValue", "resultValue")),
        "result_code": first(envelope, "ResultCode", "resultCode"),
        "status": action_status_label(first(envelope, "Status", "status"), str(first(envelope, "Message", "message") or "")),
        "entity_scope": first(envelope, "EntityIdentifier", "entityIdentifier"),
        "created": time_field(first(envelope, "CreationTimeUnixTimeInMs", "creationTimeUnixTimeInMs")),
        "script": (first(envelope, "Properties", "properties") or {}).get("ScriptName")
        if isinstance(first(envelope, "Properties", "properties"), dict)
        else None,
        "targeted_entities_identical_to_result_entities": identical,
        "doc": "https://docs.cloud.google.com/chronicle/docs/reference/rest/v1alpha/ApiActionResultDataModel",
    }
    return {k: v for k, v in summary.items() if v not in (None, "", [])}


def _udm_for_event(facts: list[dict], when: Any, also: dict[str, list]) -> dict[str, Any]:
    """Attach official UDM paths. Unmatched names are marked for a doc lookup."""
    values: dict[str, Any] = {}
    names: list[str] = []
    for fact in facts:
        for field_name in fact.get("fields") or []:
            names.append(field_name)
            values.setdefault(field_name, fact.get("value"))
    if isinstance(when, dict):
        for field_name in when.get("same_instant_as") or []:
            names.append(field_name)
            values.setdefault(field_name, when.get("utc"))
    for field_names in also.values():
        names.extend(field_names)
    annotated = udm_fields.annotate_names(names, values)
    for fact in facts:
        paths = []
        for field_name in fact.get("fields") or []:
            resolved = udm_fields.resolve_field(field_name)
            if resolved.get("status") == "matched" and resolved.get("path") not in paths:
                paths.append(resolved["path"])
        if paths:
            fact["udm_paths"] = paths
    return annotated


def build_events(case: dict, index: EntityIndex) -> list[dict]:
    events = []
    for alert in case.get("alertCards") or []:
        if not isinstance(alert, dict):
            continue
        for event in alert.get("securityEventCards") or []:
            if not isinstance(event, dict):
                continue
            deduped = dedupe_event_fields(event.get("fields") or [])
            assign_event_roles(index, deduped)
            for artifact in event.get("artifactEntities") or []:
                absorb_entity(index, artifact, "securityEventCards.artifactEntities")
            summary = None
            for fact in deduped["facts"]:
                if any(str(field).endswith("summary") for field in fact["fields"]):
                    summary = fact["value"]
                    break
            when = time_field(event.get("time"))
            event_name = event.get("name") or summary
            anchors = {
                "name": event_name,
                "type": event.get("type"),
                "product": event.get("product"),
                "source_system": event.get("sourceSystemName"),
            }
            also: dict[str, list] = {key: [] for key in anchors}
            facts = []
            time_also: list[str] = []
            for fact in deduped["facts"]:
                if isinstance(when, dict) and fact["value"] == when.get("utc"):
                    time_also.extend(fact["fields"])
                    continue
                matched = False
                for key, anchor in anchors.items():
                    if anchor and same(fact["value"], anchor):
                        also[key].extend(fact["fields"])
                        matched = True
                        break
                if not matched:
                    facts.append(fact)
            if isinstance(when, dict) and time_also:
                when = dict(when)
                when["same_instant_as"] = time_also
            events.append(
                {
                    "alert_identifier": event.get("alertIdentifier"),
                    "name": event_name,
                    "name_fields": also["name"],
                    "type": event.get("type"),
                    "type_fields": also["type"],
                    "product": event.get("product"),
                    "product_fields": also["product"],
                    "source_system": event.get("sourceSystemName"),
                    "source_system_fields": also["source_system"],
                    "time": when,
                    "outcome": event.get("outcome"),
                    "port": event.get("port"),
                    "field_count_before": deduped["field_count_before"],
                    "distinct_values_after": len(facts),
                    "rule_labels": deduped["rule_labels"],
                    "facts": facts,
                    "udm": _udm_for_event(facts, when, also),
                }
            )
    return events


def move_shared_entity_facts(index: EntityIndex, case_environment: Any) -> dict[str, Any]:
    """Pull facts repeated on every entity up to one case-level note."""
    rows = [index.rows[key] for key in index.order]
    notes: list[dict] = []
    if not rows:
        return {"notes": notes}
    scopes: list[Any] = []
    urls: list[Any] = []
    for row in rows:
        scope = None
        url = None
        kept = []
        for attr in row["attributes"]:
            key = str(attr["name"]).casefold()
            if key in {"dataaccessscope", "data_access_scope"}:
                scope = attr["value"]
            elif key in {"sourcesystemurl", "sourcesystemuri"}:
                url = attr["value"]
            else:
                kept.append(attr)
        row["attributes"] = kept
        scopes.append(scope)
        urls.append(url)

    def _restore(values: list[Any], name: str, note_key: str) -> None:
        present = [item for item in values if item is not None]
        if present and len(present) == len(rows) and all(same(item, present[0]) for item in present):
            notes.append({note_key: present[0], "entity_count": len(rows)})
            return
        for row, item in zip(rows, values):
            if item is not None:
                row["attributes"].append({"name": name, "value": item, "highlighted": False})

    _restore(scopes, "DataAccessScope", "shared_data_access_scope")
    _restore(urls, "SourceSystemUrl", "shared_source_system_url")
    if case_environment:
        for row in rows:
            row["flags"].pop("environment", None)
    return {"notes": notes}


def _merge_link(links: list[dict], link: dict) -> None:
    for existing in links:
        if existing.get("type") == link.get("type") and same(existing.get("identifier"), link.get("identifier")):
            if link.get("direction") is not None and existing.get("direction") is None:
                existing["direction"] = link["direction"]
            via = link.get("via")
            if via:
                vias = existing.setdefault("via", [])
                if isinstance(vias, str):
                    vias = [vias]
                    existing["via"] = vias
                if via not in vias:
                    vias.append(via)
            return
    stored = dict(link)
    if stored.get("via"):
        stored["via"] = [stored["via"]]
    links.append(stored)


def link_attribute_entities(index: EntityIndex) -> None:
    """If a raw attribute is another entity's identifier, record one link and drop the copy."""
    for key in list(index.order):
        row = index.rows[key]
        merged: list[dict] = []
        for link in row["links"]:
            _merge_link(merged, link)
        kept = []
        for attr in row["attributes"]:
            other = index.find_identifier(attr["value"])
            if other is not None and not same(other["identifier"], row["identifier"]):
                _merge_link(
                    merged,
                    {"type": other["type"], "identifier": other["identifier"], "via": attr["name"]},
                )
                continue
            kept.append(attr)
        row["links"] = merged
        row["attributes"] = kept


def dedupe(payload: Any) -> dict:
    envelope, case, notes = unwrap(payload)
    if case is None:
        return {
            "ok": False,
            "error": "No Google SecOps case object found. Expected an action-result envelope, JsonResult.RawJson, or a case with alertCards.",
            "notes": notes,
        }
    report: list[dict] = []
    case_out = slim_case(case, report)
    alerts = []
    for alert in case.get("alertCards") or []:
        if isinstance(alert, dict):
            alerts.append(slim_alert(alert, report))

    index = EntityIndex()
    for entity in case.get("entities") or []:
        absorb_entity(index, entity, "case.entities")
    absorb_cards(index, case.get("entityCards") or [], "case.entityCards")
    for alert in case.get("alertCards") or []:
        if isinstance(alert, dict):
            absorb_cards(index, alert.get("entityCards") or [], "alert.entityCards")
    if envelope:
        for source_name, field in (
            ("action.targeted_entities", "TargetedEntitiesJsonObject"),
            ("action.result_entities", "ResultEntitiesJsonObject"),
        ):
            blob = first(envelope, field, field[:1].lower() + field[1:])
            if isinstance(blob, list):
                for entity in blob:
                    absorb_entity(index, entity, source_name)
    for insight in case.get("insights") or []:
        if isinstance(insight, dict) and isinstance(insight.get("entity"), dict):
            absorb_entity(index, insight["entity"], "insights.entity")

    events = build_events(case, index)
    link_attribute_entities(index)
    shared = move_shared_entity_facts(index, case_out.get("environment"))

    insights = []
    insight_ids = set()
    for insight in case.get("insights") or []:
        if not isinstance(insight, dict):
            continue
        insight_ids.add(insight.get("id"))
        content = insight.get("content")
        if isinstance(content, str):
            content = content.replace("\r\n", "\n").replace("\r", "\n").strip()
        insights.append(
            {
                "id": insight.get("id"),
                "title": insight.get("title"),
                "triggered_by": insight.get("triggeredBy"),
                "severity": {
                    "raw": insight.get("severity"),
                    "label": INSIGHT_SEVERITY.get(insight.get("severity")),
                    "doc": "https://docs.cloud.google.com/chronicle/docs/soar/reference/siemplify-data-model-module",
                },
                "insight_type": {
                    "raw": insight.get("insightType"),
                    "label": INSIGHT_TYPE.get(insight.get("insightType")),
                },
                "entity_identifier": insight.get("entityIdentifier") or None,
                "time": time_field(insight.get("creationTimeUnixTimeInMs")),
                "content": content,
            }
        )

    wall = dedupe_activities(case.get("activities") or [], insight_ids)
    _fold_actions_that_repeat_insights(wall, insights)

    # Relations repeat the event class. Keep unique type + endpoints + time.
    relations = []
    seen_rel = set()
    for alert in case.get("alertCards") or []:
        for rel in alert.get("involvedRelations") or []:
            if not isinstance(rel, dict):
                continue
            token = (
                str(rel.get("relationType") or ""),
                str(rel.get("eventClassId") or ""),
                str(rel.get("startTime") or ""),
            )
            if token in seen_rel:
                continue
            seen_rel.add(token)
            relations.append(
                {
                    "relation_type": rel.get("relationType"),
                    "event_class": rel.get("eventClassId"),
                    "device_vendor": rel.get("deviceVendor"),
                    "device_product": rel.get("deviceProduct"),
                    "time": time_field(rel.get("startTime")),
                }
            )

    entities = index.list()
    for row in entities:
        # Drop attributes that only repeat a true/false flag already recorded.
        row["attributes"] = [
            attr
            for attr in row["attributes"]
            if str(attr["name"]).casefold().replace("_", "") not in FLAG_TO_FIELD
        ]
        if not row["roles"]:
            row.pop("roles")
        if not row["links"]:
            row.pop("links")
        if not row.get("attributes"):
            row.pop("attributes", None)

    input_bytes = len(json.dumps(payload, default=str))
    result = {
        "ok": True,
        "shape": notes.get("shape"),
        "case_location": notes.get("case_location"),
        "action_result": envelope_summary(envelope),
        "case": case_out,
        "shared": shared["notes"],
        "alerts": alerts,
        "entities": entities,
        "events": [
            {k: v for k, v in event.items() if v not in (None, [], {})}
            for event in events
        ],
        "relations": relations,
        "insights": insights,
        "comments": wall["comments"],
        "status_notes": wall["status_notes"],
        "action_results": wall["action_results"],
        "flow_steps": wall["flow_steps"],
        "dedup": {
            "alias_collapses": report,
            "entities": len(entities),
            "event_fields_before": sum(e.get("field_count_before", 0) for e in events),
            "distinct_event_values_after": sum(e.get("distinct_values_after", 0) for e in events),
            "activities_before": len(case.get("activities") or []),
            "integration_actions_after": len(wall["integration_actions"]),
            "flow_steps_after": len(wall["flow_steps"]),
            "insights_duplicated_on_wall": wall["insights_already_in_insights_array"],
            "comment_actions_folded": wall["comment_actions_folded_into_comments"],
            "input_json_bytes": input_bytes,
        },
    }
    encoded = json.dumps(result, default=str)
    result["dedup"]["output_json_bytes"] = len(encoded)
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Deduplicate a Google SecOps case JSON file.")
    parser.add_argument("path", type=Path, help="Path to the case JSON file")
    parser.add_argument(
        "--stats",
        action="store_true",
        help="Print only the dedup stats and case identity",
    )
    args = parser.parse_args(argv)
    try:
        payload = load_json(args.path)
    except (OSError, json.JSONDecodeError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}), file=sys.stderr)
        return 2
    result = dedupe(payload)
    if args.stats and result.get("ok"):
        case = result.get("case") or {}
        print(
            json.dumps(
                {
                    "ok": True,
                    "shape": result.get("shape"),
                    "case_id": case.get("id"),
                    "title": case.get("title"),
                    "dedup": result.get("dedup"),
                    "entities": [
                        {"type": e.get("type"), "identifier": e.get("identifier"), "roles": e.get("roles", [])}
                        for e in result.get("entities") or []
                    ],
                },
                indent=2,
            )
        )
    else:
        print(json.dumps(result, indent=2, default=str))
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())
