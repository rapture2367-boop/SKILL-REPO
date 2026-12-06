---
name: google-secops-case-json
description: >
  Parse, explain, and deduplicate Google Security Operations (Google SecOps, Chronicle, Siemplify SOAR)
  case JSON. Use when the user attaches or asks about a case details file, a Get Case Details result,
  Resources_GetActionResultsById, ResultJsonObject, RawJson, alertCards, securityEventCards, entityCards,
  entities, case wall activities, or a SOAR case export. Deduplicate repeated hosts, IPs, timestamps,
  flags, and action results before answering. Base field meanings on current official Google SecOps
  documentation and cite those pages.
---

# Google SecOps case JSON

Use this skill for a Google SecOps SOAR case export, especially a Siemplify **Get Case Details** action result (`Resources_GetActionResultsById*.json` / `.txt`). The file repeats the same facts under many keys. Answer from the deduplicated view, and explain product fields from the current official docs.

## First step

Run the deduper. Do not read the raw file into context. It is often 100KB+ and JSON-encoded twice (`ResultJsonObject` is a string, and `JsonResult.RawJson` is a second string).

```bash
python3 .cursor/skills/google-secops-case-json/scripts/dedupe_secops_case.py /absolute/path/to/case.json
```

`--stats` prints only identity and dedup counts. The script is stdlib only. If this skill is installed outside the workspace, use that copy of `scripts/dedupe_secops_case.py`.

Answer from the script's JSON. If the user asks for one raw field, extract that path from the script output or with a short Python snippet. Do not paste the source file back.

If `ok` is false, say what shape was found and stop. Do not guess a case out of an unrelated JSON document.

## How to answer

Lead with the case, once:

- `case.id`, `case.title`, `case.stage`, `case.priority.label` (include `raw`), `case.status.label`, `case.environment`, `case.workflow_status`
- One sentence for what happened, from `events[].name` or the insight `content`
- Entities once, as `type` + `identifier` + `roles`
- Enrichment from `action_results`: each `result` sentence once, with the actions listed under it
- Comments from `comments`, not from the action that added them

Then stop. Add wall history, flow branches, or raw field dumps only when the user asks.

Say each value once. A hostname that is `principal` on the event and an entity identifier is one host. A value listed in `same_instant_as`, `name_fields`, `type_fields`, or `facts[].fields` is one fact, not one fact per field. A MAC or URL stored on an entity and again as an event fact is one value; give the UDM role and the entity it belongs to.

`flags_true` are the only entity flags worth stating. Omitted flags were false or unset. Say "not marked suspicious" only when that answers the question.

`flow_steps` are playbook routing (conditions, entity selection, nested playbooks). Summarize the count unless the user asks which branch ran. `status_notes` are case-wall audit lines such as "executed a manual action"; mention them only when the user asks who ran an action.

Negative enrichment is one sentence. "No entities were enriched" across several products is one outcome naming those actions. VirusTotal "no domains / no hashes / no URLs / no IPs" is one outcome: nothing was enriched for those types.

## What the script already collapsed

Do not expand these back into the answer.

- **Alias keys, only when the values match.** `createTime` / `creationTimeUnixTimeInMs`, `updateTime` / `modificationTimeUnixTimeInMs`, `displayName` / `name` / `title`, `assignee` / `assignedUser`, `important` / `isImportant`, `incident` / `isIncident`, `overflowCase` / `isOverflowCase`, `manual` / `isManualAlert`, `eventsCount` / `eventCount`, `deviceProduct` / `product`, `deviceVendor` / `vendor`. The official Get Case Details example shows `name` and `displayName` can differ. When they differ, `dedup.alias_collapses` says `alias values differ` and both stay. `displayName` is the case title (it replaced the legacy title).
- **Empty SLA.** `expirationStatus` of `NoSla` with times `-1` or null becomes `{expirationStatus: NoSla}`. `-1` is the empty sentinel in this export, not a timestamp. Do not convert it.
- **Entity copies.** The same entity is merged from `entities`, `entityCards` (including linked entities), alert entity cards, event `artifactEntities`, and the action's targeted and result entities. Key is type + identifier. Hostnames, users, email subjects, and domains match case-insensitively. The SOAR identifier's original spelling is kept.
- **Flag copies.** `IsSuspicious`, `IsAttacker`, `IsArtifact`, `IsEnriched`, `IsVulnerable`, `IsPivot`, `IsManuallyCreated`, `IsInternalAsset`, `Type`, `Environment`, and `Network_Priority` inside `fields` or `additionalProperties` are the same flags as the entity object. They are not extra evidence.
- **Shared case facts.** A data-access scope or source-system URL that is identical on every entity is lifted to `shared`.
- **UDM copies.** `event_<noun>_asset_*` and `event_aggr_<noun>_*` are dropped when they repeat `event_<noun>_*`. Flattened names use a 1-based index (`event_principal_ip_1` is `principal.ip`). Indexed `detection_N_ruleLabels_M_key/value` pairs become `rule_labels`. The flat `detection_ruleLabels_<key>` copy is dropped when it matches.
- **Cross-role values stay one value.** `target`, `observer`, and `intermediary` can be the same firewall. Roles stay on the entity. Do not invent a fourth host.
- **Wall duplicates.** A `CaseInsight` activity with the same id as `insights[]` is dropped. "Comment added to case: …" is folded into `comments`. An action result that quotes the insight body is folded. Identical flow-step text is counted, not repeated. `TargetedEntitiesJsonObject` identical to `ResultEntitiesJsonObject` is one scope, flagged on `action_result`.

`dedup` has the before/after counts. You can cite those counts when the user asks what was duplicated.

## Enums — do not mix numbering systems

Google publishes more than one integer scheme. Use the label the script set, and say the basis in one clause. Never translate from a different API's numbers.

| Value | Use | Do not use |
| --- | --- | --- |
| Case `priority` 40 / 60 / 80 / 100 | Low / Medium / High / Critical. Explicit map in the Siemplify SDK. | `ApiSyncCasePriorityEnum` (Informative=0 … Critical=5) |
| Case `priority` string `PriorityLow`, `Medium`, … | The word itself | A made-up number for Informative. The 40/60/80/100 table does not number Informative. |
| Case `status` integer | REST `CaseStatus` **list order**: 0 unspecified, 1 `OPENED`, 2 `CLOSED`, 3 `ALL`, 4 `MERGED`, 5 `CREATION_PENDING`. The script records this basis. | `ApiSyncCaseStatusEnum`, where `OPENED=0` and `CLOSED=1`. Applying that map marks an open case closed. |
| Case `status` string (`Opened`, `OPENED`) | The string | Either integer map |
| Action `status` 2 or 5 | `COMPLETED` or `STARTED`. These match the result text and the `ActionStatusEnum` list order. | Dashboard `SOARActionStatus`, where `COMPLETED=7` and `STARTED=10` |
| Any other action status integer | Leave the integer. The script may include a `candidate` and `untranslated: true`. Say it is untranslated. | A candidate stated as fact |
| `workflowsStatus` integer | Leave raw. The playbook-run enum skips numbers (COMPLETED=2, FAILED=3, TERMINATED=5, NONE=8). | The nearest name |
| Insight `severity` 0/1/2 | INFO / WARN / ERROR | |
| Insight `insightType` 0/1 | General / Entity | The separate `type` field on an insight. It is not this enum. |
| `workflowStatus` string `PendingForUser` | Playbook is waiting for a user (`PENDING_FOR_USER`) | |

Full citations and the pages to re-fetch are in [references/official-docs.md](references/official-docs.md). The file shape is in [references/shape.md](references/shape.md).

If `status.conflict_with_closure` is true, say the integer and the closure block disagree and quote both. Do not pick a side.

## UDM fields

The local catalog is `references/udm-schema.json`. It is the UDM event schema (13 top-level fields and the nested messages: metadata, network, security_result, principal, src, target, observer, intermediary, about, asset, user, process, file, and the rest of the field list) plus the Chronicle detection `Collection` wrapper (`detection.rule_name`, `time_window`, `latency_metrics`, and the other Collection fields).

Each event has `udm.paths`. Quote that official path when you name a field. `facts[].udm_paths` is the same path after dedup.

These flattened names are the official fields, not separate products:

| Case JSON | Official path |
| --- | --- |
| `event_metadata_eventType` | `metadata.event_type` |
| `event_metadata_eventTimestamp` | `metadata.event_timestamp` |
| `event_principal_ip_1` | `principal.ip` |
| `event_principal_asset_hostname` | `principal.asset.hostname` |
| `event_securityResult_1_summary` | `security_result.summary` |
| `event_securityResult_1_severity` | `security_result.severity` |
| `event_target_resource_name` | `target.resource.name` |
| `detection_1_ruleName` | `detection.rule_name` |
| `timeWindow_startTime` | `time_window.start_time` |
| `latencyMetrics_ingestionLatency` | `latency_metrics.ingestion_latency` |

`event_type` is not `metadata.event_type`. The metadata field is `event_metadata_eventType`.

When `udm.needs_official_lookup` is true, do not invent a meaning for the listed names. Run this before you describe them:

```bash
python3 .cursor/skills/google-secops-case-json/scripts/udm_fields.py FIELD [FIELD ...]
```

Pass every `udm.unmatched[].field`, every `udm.vendor_keys[].field` (`additional` and `extracted` hold vendor keys that are not schema fields), and every `udm.enum_value_not_in_local_list[].field`.

The script fetches the live UDM field list, the Collection resource, the UDM usage guide, and the important-UDM-fields page. Use an excerpt only when it defines that field name or that path. If `found_in_official_docs` is false, or the excerpts are a different path, say the name is not a published UDM field and cite the pages that were checked. A vendor key under `additional` stays vendor data; the parent `additional` is the official struct for data that does not fit the schema.

An enum value is checked against the local list (`GENERIC_EVENT`, `MEDIUM`, and the other names in the field list). A value with `enum_value_not_in_local_list` also goes through the lookup. Do not treat a missing enum name as valid because it looks familiar.

## Official documentation

Field meanings come from current Google Cloud documentation, not from memory of this skill. Before you explain what a field, enum, stage, priority, entity type, or UDM noun means, fetch the matching page in [references/official-docs.md](references/official-docs.md) and cite the URL in the answer. A fetched page that disagrees with this skill wins. Say so, and follow the page.

Cite the page that defines the term you used. Typical citations:

- Case priority numbers: Siemplify module, `change_case_priority`
- Case status, stage, assignee, important, incident, overflow, SLA, source: Cases REST resource
- Get Case Details contents and the JSON result example: Siemplify marketplace integration
- Action-result envelope (`ResultJsonObject`, `Status`, `ResultName`): `ApiActionResultDataModel`
- Entity flags and types: involved-entity REST resource, and `SiemplifyDataModel.EntityTypes`
- Wall activity types: case wall records REST resource
- Event nouns (`principal`, `src`, `target`, `intermediary`, `observer`, `about`): UDM usage guide

Stages such as Triage are customer-configurable. The default stage is Triage. Do not treat a stage string as a fixed global enum beyond what the case-overview doc lists as defaults.

## Times

`*_UnixTimeInMs`, `createTime`, `updateTime`, `startTime`, and event `time` are Unix epoch milliseconds when they are large integers. The script adds a `utc` instant. When you tell a person the time, convert that UTC instant to the user's timezone and name the zone. Keep the UTC time as well when the case is being shared across regions. Do not report a machine-local timestamp that has no zone.

## Boundaries

- Absence of `insights`, `activities`, or `alertCards` can mean the Get Case Details action was called with `Fields to Return`, not that the case has none.
- Get Case Details does not run on Google SecOps entities. `EntityIdentifier` on the envelope is the action scope (often a `;`-separated list). It is not an extra entity.
- `additionalProperties` and `activityDataJson` are JSON strings in some exports and objects in others. Trust the script's decoded values.
- Do not invent IOCs, users, or hostnames that are not in the deduped output.
- Do not claim an enrichment product checked clean when the result is "no entities were enriched" or "no data was found". That means the action returned nothing, not a verdict of benign.
