#!/usr/bin/env python3
"""Build references/udm-schema.json from the official UDM field list.

The field list is the Google SecOps page
https://docs.cloud.google.com/chronicle/docs/reference/udm-field-list
saved as markdown. Collection (detection) fields are added from
https://docs.cloud.google.com/chronicle/docs/reference/rest/Shared.Types/Collection
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

FIELD_LIST_URL = "https://docs.cloud.google.com/chronicle/docs/reference/udm-field-list"
COLLECTION_URL = "https://docs.cloud.google.com/chronicle/docs/reference/rest/Shared.Types/Collection"
OUT = Path(__file__).resolve().parents[1] / "references" / "udm-schema.json"


def truncate(text: str, limit: int = 320) -> str:
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) <= limit:
        return text
    return text[: limit - 1].rstrip() + "…"


def parse_tables(text: str) -> tuple[dict, dict, dict]:
    """Return (event_fields, messages, enums) from the field-list markdown."""
    lines = text.splitlines()
    sections: list[tuple[str, list[str]]] = []
    current_title = ""
    current: list[str] = []
    for line in lines:
        if line.startswith("## ") or line.startswith("### "):
            if current_title:
                sections.append((current_title, current))
            current_title = line.lstrip("#").strip()
            current = []
        else:
            current.append(line)
    if current_title:
        sections.append((current_title, current))

    event_fields: dict[str, dict] = {}
    messages: dict[str, dict] = {}
    enums: dict[str, list[str]] = {}

    def table_rows(body: list[str]) -> tuple[str, list[list[str]]]:
        rows = []
        header = ""
        for line in body:
            if not line.startswith("|"):
                continue
            cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
            if not any(cells):
                continue
            if set(cells[0]) <= {"-", ":"} or (len(cells) > 1 and set(cells[1]) <= {"-", ":"}):
                continue
            if not header:
                header = cells[0].casefold()
                continue
            rows.append(cells)
        return header, rows

    for title, body in sections:
        header, rows = table_rows(body)
        if header == "field name":
            fields = {}
            for cells in rows:
                if len(cells) < 2:
                    continue
                name = cells[0].strip("` ")
                if not name or " " in name:
                    continue
                type_name = cells[1] if len(cells) > 1 else ""
                label = cells[2] if len(cells) > 2 else ""
                description = cells[3] if len(cells) > 3 else ""
                fields[name] = {
                    "type": type_name,
                    "repeated": "repeated" in label.casefold(),
                    "description": truncate(description),
                }
            if title == "UDM Event data model":
                event_fields = fields
            elif title != "UDM Entity data model":
                messages[title] = fields
        elif header == "enum value":
            names = []
            for cells in rows:
                name = cells[0].strip("` ")
                if name and " " not in name:
                    names.append(name)
            if names:
                enums[title] = names
    return event_fields, messages, enums


def collection_overlay() -> tuple[dict, dict]:
    """Detection wrapper around a UDM event. Official Collection resource."""
    fields = {
        "id": {
            "type": "string",
            "repeated": False,
            "description": "Unique ID for the collection. For a rule detection this is the detection ID.",
        },
        "type": {
            "type": "CollectionType",
            "repeated": False,
            "description": "What the collection represents, for example RULE_DETECTION.",
        },
        "created_time": {
            "type": "string",
            "repeated": False,
            "description": "Time the collection was created.",
        },
        "time_window": {
            "type": "Interval",
            "repeated": False,
            "description": "Time interval that the collection represents.",
        },
        "detection": {
            "type": "SecurityResult",
            "repeated": True,
            "description": "Detection metadata. A SecurityResult, including rule id, rule name, and severity.",
        },
        "detection_time": {
            "type": "string",
            "repeated": False,
            "description": "For a single-event rule, the event time. For a multi-event rule, the end of timeWindow.",
        },
        "detection_timing_details": {
            "type": "string",
            "repeated": True,
            "description": "Timing detail for the detection.",
        },
        "latency_metrics": {
            "type": "LatencyMetrics",
            "repeated": False,
            "description": "Latency calculated from all events that contribute to the detection, not only sampled ones.",
        },
        "log_batch_token": {
            "type": "string",
            "repeated": False,
            "description": "Reference.logBatchToken. Token used to fetch the raw log for the referenced event.",
        },
    }
    messages = {
        "Interval": {
            "start_time": {
                "type": "string",
                "repeated": False,
                "description": "Start of the interval.",
            },
            "end_time": {
                "type": "string",
                "repeated": False,
                "description": "End of the interval.",
            },
        },
        "LatencyMetrics": {
            "oldest_ingestion_time": {
                "type": "string",
                "repeated": False,
                "description": "Oldest ingestion timestamp from the events used to create the detection.",
            },
            "newest_ingestion_time": {
                "type": "string",
                "repeated": False,
                "description": "Newest ingestion timestamp from the events used to create the detection.",
            },
            "oldest_event_time": {
                "type": "string",
                "repeated": False,
                "description": "Oldest event timestamp from the events used to create the detection.",
            },
            "newest_event_time": {
                "type": "string",
                "repeated": False,
                "description": "Newest event timestamp from the events used to create the detection.",
            },
            "ingestion_latency": {
                "type": "string",
                "repeated": False,
                "description": "Difference between the newest ingestion timestamp and the newest event timestamp.",
            },
        },
    }
    return fields, messages


def main() -> int:
    source = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    if source is None:
        raise SystemExit("Pass the saved UDM field-list markdown path.")
    event_fields, messages, enums = parse_tables(source.read_text(encoding="utf-8"))
    collection_fields, collection_messages = collection_overlay()
    messages.update(collection_messages)
    # Drop empty and enum-only accidents.
    messages = {name: fields for name, fields in messages.items() if fields}
    payload = {
        "udm_field_list": FIELD_LIST_URL,
        "collection": COLLECTION_URL,
        "retrieved": "2026-11-17",
        "event_fields": event_fields,
        "collection_fields": collection_fields,
        "messages": messages,
        "enums": enums,
    }
    OUT.write_text(json.dumps(payload, indent=1), encoding="utf-8")
    print(
        f"wrote {OUT} event_fields={len(event_fields)} messages={len(messages)} enums={len(enums)}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
