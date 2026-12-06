#!/usr/bin/env python3
"""Synthetic checks for dedupe_secops_case. Does not embed a customer case."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import dedupe_secops_case as d
import udm_fields as udm


def case_payload() -> dict:
    case = {
        "id": 7,
        "creationTimeUnixTimeInMs": 1700000000000,
        "createTime": 1700000000000,
        "modificationTimeUnixTimeInMs": 1700000001000,
        "updateTime": 1700000001000,
        "name": "Same Title",
        "displayName": "Same Title",
        "priority": 60,
        "important": False,
        "isImportant": False,
        "incident": False,
        "isIncident": False,
        "status": 1,
        "stage": "Triage",
        "environment": "Default Environment",
        "assignedUser": "analyst-1",
        "assignee": "analyst-1",
        "workflowStatus": "PendingForUser",
        "source": "Server",
        "type": "External",
        "alertCount": 1,
        "isOverflowCase": False,
        "overflowCase": False,
        "sla": {
            "slaExpirationTime": -1,
            "criticalExpirationTime": -1,
            "expirationStatus": "NoSla",
            "remainingTimeSinceLastPause": -1,
        },
        "slaExpirationUnixTime": -1,
        "slaCriticalExpirationUnixTime": -1,
        "alertCards": [
            {
                "identifier": "alert-1",
                "name": "ALERT",
                "title": "ALERT",
                "status": "Open",
                "priority": "Medium",
                "startTime": 1700000000000,
                "eventsCount": 1,
                "eventCount": 1,
                "deviceVendor": "Google Chronicle",
                "deviceProduct": "RULE",
                "product": "RULE",
                "workflowsStatus": 6,
                "additionalProperties": {"Name": "ALERT", "rule_id": "ru_1"},
                "securityEventCards": [
                    {
                        "name": "Host visited a bad URL",
                        "type": "GENERIC_EVENT",
                        "product": "RULE",
                        "sourceSystemName": "GoogleChronicle",
                        "time": 1700000000000,
                        "fields": [
                            {
                                "groupName": "Highlighted Fields",
                                "isHighlight": True,
                                "items": [
                                    {"originalName": "event_metadata_eventType", "value": "GENERIC_EVENT"}
                                ],
                            },
                            {
                                "groupName": "Default",
                                "isHighlight": False,
                                "items": [
                                    {"originalName": "event_metadata_eventType", "value": "GENERIC_EVENT"},
                                    {"originalName": "event_principal_hostname", "value": "host.example.com"},
                                    {"originalName": "event_principal_asset_hostname", "value": "HOST.EXAMPLE.COM"},
                                    {"originalName": "event_principal_ip_1", "value": "10.0.0.5"},
                                    {"originalName": "event_principal_asset_ip_1", "value": "10.0.0.5"},
                                    {"originalName": "event_aggr_principal_ip", "value": "10.0.0.5"},
                                    {"originalName": "event_target_hostname", "value": "fw.example.com"},
                                    {"originalName": "event_observer_hostname", "value": "fw.example.com"},
                                    {"originalName": "event_securityResult_1_summary", "value": "Host visited a bad URL"},
                                    {"originalName": "detection_1_ruleLabels_1_key", "value": "author"},
                                    {"originalName": "detection_1_ruleLabels_1_value", "value": "Ada"},
                                    {"originalName": "detection_ruleLabels_author", "value": "Ada"},
                                ],
                            },
                        ],
                        "artifactEntities": [],
                    }
                ],
                "involvedRelations": [
                    {
                        "relationType": "LINKED",
                        "eventClassId": "GENERIC_EVENT",
                        "deviceVendor": "Google Chronicle",
                        "startTime": 1700000000000,
                    },
                    {
                        "relationType": "LINKED",
                        "eventClassId": "GENERIC_EVENT",
                        "deviceVendor": "Google Chronicle",
                        "startTime": 1700000000000,
                    },
                ],
            }
        ],
        "entityCards": [
            {
                "identifier": "host.example.com",
                "type": "HOSTNAME",
                "suspicious": False,
                "linkedEntities": [
                    {"identifier": "10.0.0.5", "type": "ADDRESS", "suspicious": False, "direction": 0, "linkedEntities": []}
                ],
            }
        ],
        "entities": [
            {
                "type": "HOSTNAME",
                "identifier": "host.example.com",
                "suspicious": False,
                "internal": True,
                "artifact": False,
                "attacker": False,
                "environment": "Default Environment",
                "fields": [
                    {
                        "displayName": "Default",
                        "items": [
                            {"originalName": "IsSuspicious", "value": "False"},
                            {"originalName": "Environment", "value": "Default Environment"},
                            {"originalName": "DataAccessScope", "value": "scope-1"},
                            {"originalName": "RAW_event_principal_hostname", "value": "host.example.com"},
                        ],
                    }
                ],
                "additionalProperties": {"IsSuspicious": "False", "OriginalIdentifier": "host.example.com"},
            },
            {
                "type": "ADDRESS",
                "identifier": "10.0.0.5",
                "suspicious": False,
                "internal": True,
                "networkName": "LAB",
                "fields": [
                    {
                        "displayName": "HIGHLIGHTED FIELDS",
                        "highlighted": True,
                        "items": [
                            {"originalName": "Network_Name", "value": "LAB"},
                            {"originalName": "Network_Address", "value": "10.0.0.0/8"},
                        ],
                    },
                    {
                        "displayName": "Entity",
                        "items": [
                            {"originalName": "Network_Name", "value": "LAB"},
                            {"originalName": "Network_Address", "value": "10.0.0.0/8"},
                        ],
                    },
                ],
            },
        ],
        "insights": [
            {
                "id": 9,
                "title": "Investigation Results",
                "triggeredBy": "Playbook",
                "severity": 0,
                "insightType": 0,
                "content": "Host visited a bad URL\r\n",
                "creationTimeUnixTimeInMs": 1700000002000,
                "entityIdentifier": "",
            }
        ],
        "activities": [
            {
                "activityType": "CaseInsight",
                "createTime": 1700000002000,
                "activityDataJson": {"id": 9, "title": "Investigation Results", "content": "Host visited a bad URL"},
            },
            {
                "activityType": "CaseComment",
                "createTime": 1700000003000,
                "activityDataJson": json.dumps(
                    {"commentId": 3, "commentForClient": "No malicious IOCs found."}
                ),
            },
            {
                "activityType": "CaseAction",
                "createTime": 1700000004000,
                "activityDataJson": {
                    "Id": 100,
                    "Integration": "Siemplify",
                    "ActionName": "Siemplify_Case Comment",
                    "Status": 2,
                    "ActionResult": "Comment added to case:\n No malicious IOCs found.",
                    "ExecutingUser": "analyst-1",
                },
            },
            {
                "activityType": "CaseAction",
                "createTime": 1700000005000,
                "activityDataJson": {
                    "Id": 101,
                    "Integration": "Tools",
                    "ActionName": "IfFlowCondition",
                    "Status": 2,
                    "ActionResult": "Branch (1) IF: [[Entity.IsSuspicious] Equals true]",
                },
            },
            {
                "activityType": "CaseAction",
                "createTime": 1700000006000,
                "activityDataJson": {
                    "Id": 102,
                    "Integration": "Tools",
                    "ActionName": "IfFlowCondition",
                    "Status": 2,
                    "ActionResult": "Branch (1) IF: [[Entity.IsSuspicious] Equals true]",
                },
            },
            {
                "activityType": "CaseStatusChange",
                "createTime": 1700000007000,
                "activityDataJson": {
                    "comment": 'analyst-1 has executed a manual action "Siemplify_Get Case Details" on case "Same Title".'
                },
            },
        ],
    }
    targeted = [
        {
            "Type": "HOSTNAME",
            "Properties": [
                {"Key": "Identifier", "Value": "host.example.com"},
                {"Key": "IsSuspicious", "Value": "False"},
            ],
        }
    ]
    return {
        "ActionIdentifier": "Siemplify_Get Case Details",
        "Integration": "Siemplify",
        "CaseId": 7,
        "ResultName": "is_success",
        "ResultValue": "true",
        "ResultCode": 0,
        "Status": 2,
        "Message": "Finished executing Get Case Details successfully",
        "ResultJsonObject": json.dumps({"JsonResult": {"RawJson": json.dumps(case)}}),
        "TargetedEntitiesJsonObject": json.dumps(targeted),
        "ResultEntitiesJsonObject": json.dumps(targeted),
        "Properties": {"ScriptName": "Siemplify_Get Case Details"},
    }


def check(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(message)


def main() -> None:
    result = d.dedupe(case_payload())
    check(result["ok"], result.get("error", "not ok"))
    check(result["shape"] == "action_result", result["shape"])
    check(result["case"]["priority"]["label"] == "Medium", str(result["case"]["priority"]))
    check(result["case"]["status"]["label"] == "OPENED", str(result["case"]["status"]))
    check(result["case"]["sla"] == {"expirationStatus": "NoSla"}, str(result["case"]["sla"]))
    check(result["action_result"]["targeted_entities_identical_to_result_entities"] is True, "targeted")
    check(result["action_result"]["status"]["label"] == "COMPLETED", str(result["action_result"]["status"]))
    idents = {(e["type"], e["identifier"]) for e in result["entities"]}
    check(idents == {("HOSTNAME", "host.example.com"), ("ADDRESS", "10.0.0.5")}, str(idents))
    host = next(e for e in result["entities"] if e["type"] == "HOSTNAME")
    check("principal" in host.get("roles", []), str(host.get("roles")))
    names = [a["name"] for a in host.get("attributes") or []]
    check("IsSuspicious" not in names, str(names))
    check(names.count("DataAccessScope") <= 1, str(names))
    check("RAW_event_principal_hostname" not in names, str(names))
    event = result["events"][0]
    check(event["distinct_values_after"] < event["field_count_before"], json.dumps(event)[:500])
    values = [str(fact["value"]).casefold() for fact in event["facts"]]
    check(len(values) == len(set(values)), "a value appears in more than one fact")
    host_fact = next(fact for fact in event["facts"] if str(fact["value"]).casefold() == "host.example.com")
    check(any("asset" in field for field in host_fact["fields"]), str(host_fact))
    ip_fact = next(fact for fact in event["facts"] if fact["value"] == "10.0.0.5")
    check("event_aggr_principal_ip" in ip_fact["fields"], str(ip_fact))
    check("event_principal_asset_ip_1" in ip_fact["fields"], str(ip_fact))
    check(all(str(fact["value"]).casefold() != "ada" for fact in event["facts"]), "author repeated")
    check(event["rule_labels"].get("author") == "Ada", str(event["rule_labels"]))
    check("generic_event" not in values, "event type repeated as its own fact")
    paths = {item["path"] for item in event["udm"]["paths"]}
    check("principal.ip" in paths, str(paths))
    check("principal.hostname" in paths, str(paths))
    check("metadata.event_type" in paths, str(paths))
    severity = udm.resolve_field("event_securityResult_1_severity")
    check(severity["path"] == "security_result.severity", str(severity))
    check(udm.value_in_enum(severity, "MEDIUM") is True, "MEDIUM")
    check(udm.resolve_field("alert_type")["status"] == "unmatched", "alert_type")
    check(udm.resolve_field("event_additional_syslog_priority")["status"] == "vendor_key", "additional")
    check(len(result["relations"]) == 1, str(result["relations"]))
    check(len(result["insights"]) == 1, "insights")
    check(result["dedup"]["insights_duplicated_on_wall"] == 1, str(result["dedup"]))
    check(len(result["comments"]) == 1, str(result["comments"]))
    check(result["comments"][0]["text"] == "No malicious IOCs found.", result["comments"][0]["text"])
    folded = [item for item in result["action_results"] if "kept once" in item.get("result", "")]
    check(len(folded) == 1 and folded[0]["count"] == 1, str(result["action_results"]))
    check(folded[0]["actions"][0]["action"] == "Siemplify_Case Comment", str(folded))
    flows = result["flow_steps"]
    check(len(flows) == 1 and flows[0]["count"] == 2, str(flows))
    # Divergent aliases stay.
    divergent = d.dedupe(
        {
            "id": 1,
            "name": "Internal",
            "displayName": "Shown to analysts",
            "priority": "PriorityLow",
            "status": "Opened",
            "alertCards": [],
            "entities": [],
        }
    )
    check(divergent["case"]["title"] == "Shown to analysts", str(divergent["case"]))
    check(divergent["case"]["priority"]["label"] == "Low", str(divergent["case"]["priority"]))
    print("ok")


if __name__ == "__main__":
    main()
