# File shape

A **Resources – Get action results by id** download is an `ApiActionResultDataModel` object. PascalCase keys in the download (`ResultJsonObject`, `CaseId`, `Status`) are the same fields as the REST camelCase names (`resultJsonObject`, `caseId`, `status`).

```text
action result                         ApiActionResultDataModel
├── ResultName                        script output name, usually is_success
├── ResultValue                       true or false, often a string
├── Status                            action status integer
├── Message                           output message
├── EntityIdentifier                  action scope, often id1;id2;id3
├── TargetedEntitiesJsonObject        JSON string of entity property bags
├── ResultEntitiesJsonObject          JSON string; often identical to targeted
└── ResultJsonObject                  JSON string
    └── JsonResult
        ├── Title, CSVLines, Htmls, Markdowns, Attachments
        └── RawJson                   JSON string of the case
            ├── id, displayName, priority, status, stage, environment, ...
            ├── alertCards[]
            │   ├── securityEventCards[]
            │   │   ├── fields[]      highlighted and default groups
            │   │   └── artifactEntities[]
            │   └── involvedRelations[]
            ├── entityCards[]         graph: identifier, type, suspicious, linkedEntities
            ├── entities[]            full records, flags, field groups, additionalProperties
            ├── insights[]
            └── activities[]          case wall; activityDataJson may be a string or an object
```

The deduper accepts any of these roots:

- the action-result envelope
- a `JsonResult` object whose `RawJson` is the case
- the case object itself (`alertCards`, `entities`, `entityCards`, or `activities`)

`additionalProperties` on an alert, entity, or relation is another JSON string of the same facts already stored as fields. The deduper drops keys whose values already appear on the parent.

## Where the same fact is stored

| Fact | Copies |
| --- | --- |
| Case title | `displayName`, `name`, envelope `AlertDisplayName` (alert name, which often matches) |
| Created / updated | `createTime` and `creationTimeUnixTimeInMs`; `updateTime` and `modificationTimeUnixTimeInMs` |
| Priority | case integer (`60`), alert string (`Medium`) |
| Host, IP, user | `entities`, `entityCards` and `linkedEntities`, event `event_<noun>_*` fields, `artifactEntities`, insight `entity`, targeted entities, result entities, `EntityIdentifier` |
| Entity flag | boolean on the entity, string `IsSuspicious` in `fields`, same key in `additionalProperties` |
| Event time | `securityEventCards[].time` and several UDM timestamp fields that share one instant |
| Rule labels | `detection_N_ruleLabels_M_key/value` and `detection_ruleLabels_<key>` |
| Insight | `insights[]` and a `CaseInsight` wall activity with the same id, sometimes quoted again by Add General Insight |
| Comment | `CaseComment.commentForClient` and a `Siemplify_Case Comment` action result |
| Action scope | `TargetedEntitiesJsonObject` and `ResultEntitiesJsonObject` |

## SLA object

`sla`, `stageSla`, and `alertSla` / `alertsSla` share one shape: `slaExpirationTime`, `criticalExpirationTime`, `expirationStatus`, `remainingTimeSinceLastPause`. The top-level `slaExpirationUnixTime` repeats `sla.slaExpirationTime`. `NoSla` with `-1` times means no clock. `OpenSla` with real millisecond times is a running alert SLA. Case SLA and alert SLA are different clocks; do not merge them when their status differs.

## Answering from `facts`

Each event `facts[]` item is one value. `fields` lists every flattened name that carried it, including asset and aggregate copies. `udm_paths` is the official UDM or Collection path for those names. `event.udm.paths` is the deduplicated list with the description from the field list. `event.udm.unmatched`, `vendor_keys`, and `enum_value_not_in_local_list` are the names that must be looked up with `scripts/udm_fields.py` before they are explained. Do not walk `fields` and state the value again for each name.
