# Official Google SecOps pages

Fetch the page that matches the question before explaining a field. These URLs were checked against Google Cloud documentation on 2026-11-17. If a page has moved, search `site:docs.cloud.google.com` for the resource name. The live page wins over this note.

## Case and Get Case Details

- Get Case Details action (inputs, outputs, JSON result example, script result `is_success`):
  https://docs.cloud.google.com/chronicle/docs/soar/marketplace-integrations/siemplify
  Section heading: Get Case Details.
  The action returns comments, entity information, insights, playbooks that ran, alert information, and events. It does not run on Google SecOps entities. `Fields to Return` empty means all fields. `Nested Keys Delimiter` separates nested keys and cannot be a comma.
- Case resource (display name, stage, priority, assignee, status, workflow, SLA, source, important, incident, overflow, suspicious entity):
  https://docs.cloud.google.com/chronicle/docs/reference/rest/v1/projects.locations.instances.cases
- Case queue columns (stage defaults, priority inherits the highest grouped alert, risk score, environment, opened/closed):
  https://docs.cloud.google.com/chronicle/docs/soar/investigate/working-with-cases/cases-2.0-overview
- Priority integers used by actions and by Get Case Details `priority` when it is 40/60/80/100. Documented mapping: `{"Low": 40, "Medium": 60, "High": 80, "Critical": 100}`:
  https://docs.cloud.google.com/chronicle/docs/soar/reference/siemplify-module
  Method: `change_case_priority`.
- Changing priority in the product (Informative, Low, Medium, High, Critical). The case keeps the highest alert priority unless a case priority is set directly:
  https://docs.cloud.google.com/chronicle/docs/soar/marketplace-integrations/siemplify
  Sections: Change Priority, Change Alert Priority.

### CaseStatus (REST list order)

Published names, in this order, on the Cases REST page. Get Case Details sometimes sends the integer position instead of the name `Opened` used in the marketplace example.

| Integer in this export | Name |
| --- | --- |
| 0 | `CASE_DATA_STATE_UNSPECIFIED` |
| 1 | `OPENED` |
| 2 | `CLOSED` |
| 3 | `ALL` |
| 4 | `MERGED` |
| 5 | `CREATION_PENDING` |

### Do not apply these SDK numbers to a Get Case Details file

https://docs.cloud.google.com/chronicle/docs/soar/reference/siemplify-data-model-module

- `ApiSyncCaseStatusEnum`: `OPENED=0`, `CLOSED=1`, `ALL=2`, `MERGED=3`, `CREATION_PENDING=4`
- `ApiSyncCasePriorityEnum` / `ApiSyncAlertPriorityEnum`: `INFORMATIVE=0`, `UNCHANGED=1`, `LOW=2`, `MEDIUM=3`, `HIGH=4`, `CRITICAL=5`
- `ApiSyncAlertStatusEnum`: `OPENED=0`, `CLOSED=1`

Those belong to the sync API. A Get Case Details case with `"priority": 60` is Medium from the 40/60/80/100 map, not priority enum 60.

### WorkflowStatus (case playbook status)

Names on the Cases REST page: `NONE`, `IN_PROGRESS`, `COMPLETED`, `FAILED`, `TERMINATED`, `PENDING_IN_QUEUE`, `PENDING_FOR_USER`. The export often uses the string `PendingForUser`.

Playbook-run status integers, explicit on the dashboard data page, are a different list and do not include every integer (COMPLETED = 2, FAILED = 3, TERMINATED = 5, NONE = 8, PENDING_IN_QUEUE = 9, PENDING_FOR_USER = 10):
https://docs.cloud.google.com/chronicle/docs/reference/soar-data-dashboard

An alert `workflowsStatus` integer that is not in that explicit list stays untranslated.

### Source

Cases REST: `Server`, `User`, `Simulated`, `Merge`, `AlertMove`.

### CaseType

`EXTERNAL`, `TEST`, `REQUEST`. The export string `External` is `EXTERNAL` (created from alerts from an external SIEM).

## Action result envelope

https://docs.cloud.google.com/chronicle/docs/reference/rest/v1alpha/ApiActionResultDataModel

The file from **Resources – Get action results by id** is this model. Fields include `resultJsonObject`, `targetedEntitiesJsonObject`, `resultEntitiesJsonObject`, `resultName`, `resultValue`, `status`, `actionCategory`, `caseId`, `alertDisplayName`.

`ActionStatusEnum` names, in published order, with no integers printed on the page: `FAULTED`, `ASYNC_PENDING`, `COMPLETED`, `PENDING_USER_INPUT`, `PENDING_PREVIOUS_STEPS`, `STARTED`, `FAULTED_AND_SKIPPED`, `HANDLED_TIMEDOUT`, `UNHANDLED_TIMEDOUT`, `TERMINATED`, `NOT_RUN_AND_SKIPPED`, `PENDING_ACTION_TIMEOUT`, `PENDING_ACTION_TIMEOUT_AND_SKIPPED`.

Only status `2` (`COMPLETED`) and `5` (`STARTED`) are asserted, because those are the values this export uses for a finished result and for the wall text "Action started". Other integers stay raw.

`ActionCategoryEnum` names in order: `INVESTIGATION`, `INSTRUCTION`, `COMMUNICATION`, `REMEDIATION`, `CONTAINMENT`, `MANAGEMENT`, `SELECTION`, `CUSTOM`, `FLOW`. The page does not print integers. Do not state a category number as a name.

Dashboard action status uses different numbers (`COMPLETED = 7`, `STARTED = 10`, `FAULTED = 5`). Do not use them for this file.
https://docs.cloud.google.com/chronicle/docs/reference/soar-data-dashboard

Script result for Get Case Details: output name `is_success`, value `true` or `false`.
https://docs.cloud.google.com/chronicle/docs/soar/marketplace-integrations/siemplify

## Entities

- Involved entity fields (`identifier`, `type`, `suspicious`, `internal`, `artifact`, `attacker`, `pivot`, `enriched`, `manuallyCreated`, `networkName`, `networkPriority`, `additionalProperties`, `fields`, `entityUri`, `sourceSystemUri`):
  https://docs.cloud.google.com/chronicle/docs/reference/rest/v1beta/projects.locations.instances.cases.caseAlerts.involvedEntities
  `attacker` and `pivot`, once true, cannot be set back to false.
- Same flags in the SOAR search schema (`SOARInvolvedEntities`):
  https://docs.cloud.google.com/chronicle/docs/reference/soar-data-dashboard
- Entity type strings from `SiemplifyDataModel.EntityTypes` (this is the set used in case JSON, not the UDM entity-type set):
  https://docs.cloud.google.com/chronicle/docs/soar/reference/siemplify-data-model-module
  `ADDRESS`, `HOSTNAME`, `USERUNIQNAME` (user), `FILEHASH`, `FILENAME`, `EMAILSUBJECT`, `DOMAIN`, `DestinationURL` (URL), `MacAddress`, `IPSET`, `PROCESS`, `GENERICENTITY`, and the other names on that class.
- Ontology list (User Name, Domain, File Hash, IP, Email Subject, and others):
  https://docs.cloud.google.com/chronicle/docs/soar/admin-tasks/ontology/create-entities-mapping--modeling
- `entityCards` in the Get Case Details example are the case-graph summary: `identifier`, `type`, `suspicious`, `linkedEntities`, `direction`. The example does not name `direction` values. Leave the integer raw.

## Alerts, events, wall, insights

- Alert and event shape (`alertCards`, `securityEventCards`, `fields`, `artifactEntities`, `involvedRelations`) is the Get Case Details JSON result example on the Siemplify integration page.
- Highlighted field groups are display copies of event fields. They are not a second event.
- Wall activity types:
  https://docs.cloud.google.com/chronicle/docs/reference/rest/v1/projects.locations.instances.cases.caseWallRecords
  `CASE_ALERT_DATA`, `CASE_STATUS_CHANGE`, `CASE_TASK`, `CASE_ACTION`, `CASE_EVIDENCE`, `CASE_COMMENT`, `CASE_INSIGHT`, `CASE_CREATION`, `CASE_EXTERNAL_CHANNEL_MESSAGE`, `PINNED_CASE_CHAT_MESSAGE`, `CASE_LINK`.
  The export uses the same names in Pascal case without the documented prefix (`CaseAction`, `CaseComment`, `CaseInsight`, `CaseStatusChange`).
- Insight severity and type, explicit integers:
  https://docs.cloud.google.com/chronicle/docs/soar/reference/siemplify-data-model-module
  `InsightSeverity`: `INFO=0`, `WARN=1`, `ERROR=2`. `InsightType`: `General=0`, `Entity=1`.

## UDM fields

Full field list (local catalog `references/udm-schema.json` was built from this page on 2026-11-17):
https://docs.cloud.google.com/chronicle/docs/reference/udm-field-list

Usage guide, including the six nouns `principal`, `src`, `target`, `intermediary`, `observer`, and `about`:
https://docs.cloud.google.com/chronicle/docs/unified-data-model/udm-usage

How a noun is filled in:
https://docs.cloud.google.com/chronicle/docs/unified-data-model/format-udm-events

Fields that specific SecOps features require:
https://docs.cloud.google.com/chronicle/docs/reference/important-udm-fields

Detection wrapper (`Collection`: `timeWindow`, `detection`, `detectionTime`, `latencyMetrics`, `logBatchToken`):
https://docs.cloud.google.com/chronicle/docs/reference/rest/Shared.Types/Collection

Top-level UDM event fields: `about`, `additional`, `extensions`, `extracted`, `grouped`, `intermediary`, `metadata`, `network`, `observer`, `principal`, `security_result`, `src`, `target`. `additional` and `extracted` are structs. Keys under them are vendor data, not schema fields.

Case JSON flattens a path with underscores and camelCase, and inserts a 1-based index for repeated fields. `event_principal_ip_1` is `principal.ip`. `event_securityResult_1_severity` is `security_result.severity`. `event_aggr_*` repeats the same path.

When the local catalog does not match a JSON field, fetch the pages above and search for that exact field name. Do not promote a nearby path into a match.
