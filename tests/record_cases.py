# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-ADMISSION — accepted and refused record forms for tests
"""List forms of a record beside the stated ones, with the code of each refusal.

The tests of the reader and those of the JSON Schema use the same lists, so that the two cannot
drift apart without a test that says so.
"""

from __future__ import annotations

from typing import Any

from record_documents import (
    PAYLOADS,
    Change,
    deleting,
    digest,
    domain_record,
    edge,
    encode,
    node,
    setting,
)


def _order(items: list[Any]) -> list[Any]:
    """Return the members of a set in the order of their canonical bytes."""
    return sorted(items, key=encode)


#: The payload fields of a receipt for each status beside "admitted".
STATUSES: list[dict[str, Any]] = [
    {
        "admission_status": "refused",
        "ceiling": None,
        "ground": "custody_stale_without_existence_anchor",
        "affected_sha256s": [digest("envelope")],
    },
    {"admission_status": "pending", "ceiling": None, "pending_reason": "awaiting_review"},
    {"admission_status": "not_submitted", "ceiling": None, "submission_sha256": None},
]
REFUSED, PENDING, NOT_SUBMITTED = STATUSES

ANCESTRY = PAYLOADS["attempt_ref"]["ancestry"]
SHARED = {"role": "training", "parent_sha256": digest("test set"), "parent_owner": "beta-domain"}
OTHER_OWNER = {"role": "test", "parent_sha256": digest("test set"), "parent_owner": "gamma-domain"}
OWN_RECORDS = [
    {"role": "test", "parent_sha256": digest(own), "parent_owner": "beta-domain"}
    for own in ("attempt canonical", "attempt as received")
]
VERIFIED = PAYLOADS["admission_receipt"]["verified_digests"]
SCORES = PAYLOADS["admission_receipt"]["attested_digests"][0]
BASIS = PAYLOADS["outcome_ref"]["observation_basis"]
ITEMS = PAYLOADS["freeze_record"]["frozen_items"]
COST = PAYLOADS["cost_record"]["own_costs"][0]
UNAVAILABLE: dict[str, Any] = {
    "reason_code": "ambiguous_modes",
    "diagnostics": domain_record("group separation"),
}
CUSTODY: dict[str, Any] = {
    "delivered_subject_sha256": digest("interval subject"),
    "semantic_calibration_sha256": digest("calibration request"),
    "issued_artifact_sha256": digest("issued calibration"),
}

#: One accepted record for every shape that a kind has, under a name of its own.
RECORDS: dict[str, dict[str, Any]] = {
    **{kind: node(kind) for kind in PAYLOADS},
    "refused receipt": node("admission_receipt", **REFUSED),
    "pending receipt": node("admission_receipt", **PENDING),
    "attempt of an unknown source": node(
        "attempt_ref", independence_key=None, independence_state="independence_unavailable"
    ),
    "spend of a domain": node("cost_record", own_costs=None, domain_spend=domain_record("spend")),
    "superseding disposition": node(
        "disposition", disposition="superseded", replacement_artifact_sha256=digest("next")
    ),
    "later freeze": node("freeze_record", previous_freeze_sha256=digest("freeze one")),
    "frame with a verdict": node("protocol_frame", verdict_sha256s=[digest("verdict")]),
    "released bundle": node("replication_bundle", release_decision_sha256=digest("release")),
    "unavailable outcome": node("outcome_ref", unavailability=UNAVAILABLE),
    "delivered interval": node("outcome_ref", interval_custody=CUSTODY),
    "edge": edge("frames", digest("a"), digest("b")),
    "anchored edge": edge(
        "frames",
        digest("a"),
        digest("b"),
        anchor_reference={"tier": "author_clock", "reference_sha256": digest("clock")},
    ),
}


#: Changes of a node outside its payload, each with the code of its refusal.
NODE_REFUSALS: list[tuple[Change, str]] = [
    (
        setting("artifact_identity/schema_id", "probantia_admission.record_identity.v2"),
        "wrong_schema",
    ),
    (setting("artifact_identity/producer_distribution", "Example"), "invalid_value"),
    (setting("artifact_identity/producer_distribution", "example-"), "invalid_value"),
    (setting("artifact_identity/producer_distribution", "a" * 65), "invalid_value"),
    (setting("artifact_identity/producer_version", "v1.0"), "invalid_value"),
    (setting("artifact_identity/producer_commit_sha", "0" * 39), "invalid_value"),
    (setting("artifact_identity/producer_commit_sha", "0" * 41), "invalid_value"),
    (setting("artifact_identity/producer_commit_sha", "A" * 40), "invalid_value"),
    (setting("artifact_identity/author_role_id", "role-A1"), "invalid_value"),
    (setting("artifact_identity/author_role_id", "seat-a1"), "invalid_value"),
    (setting("artifact_identity/author_role_id", "role-a"), "invalid_value"),
    (setting("artifact_identity/author_role_id", "role-a1\n"), "invalid_value"),
    (setting("artifact_identity/producer_commit_sha", "0" * 40 + "\n"), "invalid_value"),
    (setting("artifact_identity", None), "wrong_type"),
    (setting("node_kind", "claim"), "unknown_kind"),
    (setting("node_kind", 1), "unknown_kind"),
    (setting("payload", []), "wrong_type"),
    (setting("record_id", "x"), "unexpected_field"),
]

#: Changes of the edge between the digests of ``a`` and ``b``, each with the code of its refusal.
EDGE_REFUSALS: list[tuple[Change, str]] = [
    (setting("edge_kind", "supports"), "unknown_kind"),
    (setting("edge_kind", None), "unknown_kind"),
    (setting("from_sha256", digest("b")), "edge_to_itself"),
    (setting("from_sha256", digest("a").upper()), "invalid_value"),
    (setting("anchor_reference", {}), "missing_field"),
    (setting("anchor_reference", "author_clock"), "wrong_type"),
    (deleting("anchor_reference"), "missing_field"),
    (deleting("to_sha256"), "missing_field"),
    (setting("node_kind", "hypothesis"), "unexpected_field"),
    (setting("payload", {}), "unexpected_field"),
]

#: Changed payload fields that break one rule of a kind, each with the code of its refusal.
PAYLOAD_REFUSALS: list[tuple[str, dict[str, Any], str]] = [
    ("admission_receipt", {"admission_status": "accepted"}, "invalid_value"),
    (
        "admission_receipt",
        {"ceiling": {"reference": "simulator", "strength": "none"}},
        "invalid_value",
    ),
    ("admission_receipt", {"verified_digests": [VERIFIED[0], VERIFIED[0]]}, "duplicate_member"),
    (
        "admission_receipt",
        {"attested_digests": [{**SCORES, "sha256": VERIFIED[0]}]},
        "duplicate_occurrence",
    ),
    (
        "admission_receipt",
        {"attested_digests": _order([SCORES, {**SCORES, "signed": True}])},
        "duplicate_occurrence",
    ),
    ("admission_receipt", {"outward_verifiable": 1}, "wrong_type"),
    (
        "admission_receipt",
        {"ground": "custody_stale_without_existence_anchor"},
        "field_state_mismatch",
    ),
    ("admission_receipt", {"affected_sha256s": [digest("envelope")]}, "field_state_mismatch"),
    ("admission_receipt", {**REFUSED, "affected_sha256s": None}, "field_state_mismatch"),
    ("admission_receipt", {**REFUSED, "affected_sha256s": []}, "empty_set"),
    ("admission_receipt", {**REFUSED, "affected_sha256s": ["envelope"]}, "invalid_value"),
    (
        "admission_receipt",
        {**REFUSED, "affected_sha256s": [digest("envelope")] * 2},
        "duplicate_member",
    ),
    ("admission_receipt", {"pending_reason": "awaiting_review"}, "field_state_mismatch"),
    ("admission_receipt", {"submission_sha256": None}, "field_state_mismatch"),
    ("admission_receipt", {"submission_sha256": "submission"}, "invalid_value"),
    ("admission_receipt", {"decided_utc": None}, "wrong_type"),
    ("admission_receipt", {"decided_utc": "2026-12-26T21:00:00"}, "invalid_value"),
    ("admission_receipt", {"ceiling": None}, "field_state_mismatch"),
    ("attempt_ref", {"ancestry": _order([*ANCESTRY, SHARED])}, "cross_role_lineage_overlap"),
    ("attempt_ref", {"ancestry": _order([*ANCESTRY, OTHER_OWNER])}, "duplicate_occurrence"),
    ("attempt_ref", {"ancestry": [OWN_RECORDS[0]]}, "duplicate_occurrence"),
    ("attempt_ref", {"ancestry": [OWN_RECORDS[1]]}, "duplicate_occurrence"),
    ("attempt_ref", {"independence_key": None}, "not_exactly_one"),
    ("attempt_ref", {"independence_state": "independence_unavailable"}, "not_exactly_one"),
    (
        "attempt_ref",
        {"independence_key": None, "independence_state": "independent"},
        "invalid_value",
    ),
    (
        "attempt_ref",
        {"record": {**domain_record("attempt"), "owner": "Alpha"}},
        "invalid_value",
    ),
    (
        "attempt_ref",
        {"record": {**domain_record("attempt"), "schema_id": "alpha"}},
        "invalid_value",
    ),
    ("cost_record", {"own_costs": None}, "not_exactly_one"),
    ("cost_record", {"domain_spend": domain_record("spend")}, "not_exactly_one"),
    ("cost_record", {"own_costs": []}, "empty_set"),
    (
        "cost_record",
        {"own_costs": _order([COST, {**COST, "quantity": "2"}])},
        "duplicate_occurrence",
    ),
    ("decision", {"decision": "declined"}, "invalid_value"),
    ("disposition", {"replacement_artifact_sha256": digest("next")}, "field_state_mismatch"),
    ("disposition", {"disposition": "superseded"}, "field_state_mismatch"),
    (
        "disposition",
        {"disposition": "superseded", "replacement_artifact_sha256": digest("target")},
        "duplicate_occurrence",
    ),
    ("disposition", {"effective_utc": "2026-02-30T00:00:00Z"}, "invalid_value"),
    ("disposition", {"effective_utc": "2026-12-26T16:45:00+00:00"}, "invalid_value"),
    ("disposition", {"effective_utc": "2026-12-31T24:00:00Z"}, "invalid_value"),
    ("disposition", {"effective_utc": "2026-12-31T23:59:60Z"}, "invalid_value"),
    ("disposition", {"reason_code": "Wrong calibration"}, "invalid_value"),
    ("domain_decision", {"decision": "rejected"}, "invalid_value"),
    ("domain_decision", {"reason": " \t"}, "empty_text"),
    ("forecast", {"forecast_count": 0}, "invalid_value"),
    ("forecast", {"forecast_count": True}, "wrong_type"),
    ("frame_review", {"verdict": "LAND"}, "invalid_value"),
    ("frame_review", {"points": [""]}, "empty_text"),
    ("frame_review", {"points": [None]}, "wrong_type"),
    ("freeze_record", {"frozen_items": []}, "empty_set"),
    (
        "freeze_record",
        {"frozen_items": _order([ITEMS[0], {**ITEMS[1], "name": ITEMS[0]["name"]}])},
        "duplicate_occurrence",
    ),
    (
        "freeze_record",
        {"frozen_items": _order([ITEMS[0], {**ITEMS[1], "sha256": ITEMS[0]["sha256"]}])},
        "duplicate_occurrence",
    ),
    ("model_update_proposal", {"admitted_receipt_sha256s": []}, "empty_set"),
    ("opening_record", {"outcome_sha256s": []}, "empty_set"),
    (
        "opening_record",
        {"anchor": {"tier": "trusted", "reference_sha256": digest("x")}},
        "invalid_value",
    ),
    ("outcome_ref", {"observation_basis": []}, "empty_set"),
    (
        "outcome_ref",
        {"observation_basis": _order([BASIS[0], {**BASIS[0], "basis": "blocked_missing_source"}])},
        "duplicate_occurrence",
    ),
    (
        "outcome_ref",
        {"observation_basis": [{**BASIS[0], "source_coordinate": {}}]},
        "empty_set",
    ),
    (
        "outcome_ref",
        {"observation_basis": [{**BASIS[0], "source_coordinate": {"Job": 1}}]},
        "invalid_value",
    ),
    (
        "outcome_ref",
        {"observation_basis": [{**BASIS[0], "source_coordinate": {"job": None}}]},
        "wrong_type",
    ),
    (
        "outcome_ref",
        {"observation_basis": [{**BASIS[0], "source_coordinate": {"job": True}}]},
        "wrong_type",
    ),
    ("outcome_ref", {"observation_basis": [{**BASIS[0], "basis": "assumed"}]}, "invalid_value"),
    ("outcome_ref", {"observation_basis": [{**BASIS[0], "reason": " "}]}, "empty_text"),
    (
        "outcome_ref",
        {"observation_basis": [{**BASIS[0], "verification_sha256": digest("receipt")}]},
        "field_state_mismatch",
    ),
    (
        "outcome_ref",
        {"observation_basis": [{**BASIS[1], "verification_sha256": None}]},
        "field_state_mismatch",
    ),
    (
        "outcome_ref",
        {"observation_basis": [{**BASIS[0], "derived_from": BASIS[0]["derived_from"] * 2}]},
        "duplicate_member",
    ),
    (
        "outcome_ref",
        {"unavailability": UNAVAILABLE, "interval_custody": CUSTODY},
        "field_state_mismatch",
    ),
    (
        "outcome_ref",
        {"interval_custody": {**CUSTODY, "issued_artifact_sha256": digest("interval subject")}},
        "duplicate_occurrence",
    ),
    (
        "outcome_ref",
        {"unavailability": {**UNAVAILABLE, "reason_code": "Ambiguous modes"}},
        "invalid_value",
    ),
    (
        "protocol_frame",
        {
            "replay_capsule": {
                **PAYLOADS["protocol_frame"]["replay_capsule"],
                "source_date_epoch": -1,
            }
        },
        "invalid_value",
    ),
    (
        "protocol_frame",
        {
            "replay_capsule": {
                **PAYLOADS["protocol_frame"]["replay_capsule"],
                "environment_kind": "host",
            }
        },
        "invalid_value",
    ),
    ("replication_bundle", {"member_sha256s": []}, "empty_set"),
    ("verdict_ref", {"pointer": "result"}, "invalid_value"),
    ("verdict_ref", {"pointer": "/a~2"}, "invalid_value"),
    ("verdict_ref", {"pointer": "\n"}, "invalid_value"),
    (
        "outcome_ref",
        {"observation_basis": [{**BASIS[0], "source_coordinate": {"job\n": 1}}]},
        "invalid_value",
    ),
]

#: Changed payload fields that a kind also accepts.
OTHER_FORMS: list[tuple[str, dict[str, Any]]] = [
    ("attempt_ref", {"ancestry": []}),
    ("cost_record", {"own_costs": _order([COST, {**COST, "unit": "CHF"}])}),
    ("disposition", {"disposition": "restored", "effective_utc": "2028-02-29T23:59:59Z"}),
    ("frame_review", {"verdict": "CLEAR", "points": []}),
    ("frame_review", {"points": ["Twice.", "Twice."]}),
    ("outcome_ref", {"opening_record_sha256": None}),
    ("outcome_ref", {"observation_basis": [{**BASIS[0], "source_coordinate": {"shot": -3}}]}),
    (
        "outcome_ref",
        {
            "observation_basis": _order(
                [
                    BASIS[0],
                    {**BASIS[0], "source_coordinate": {"job": "job-8"}},
                    {**BASIS[0], "predicate": "archived_histogram_total"},
                ]
            )
        },
    ),
    ("outcome_ref", {"unavailability": {**UNAVAILABLE, "diagnostics": None}}),
    ("verdict_ref", {"pointer": ""}),
    ("verdict_ref", {"pointer": "/a\n"}),
    ("verdict_ref", {"pointer": "/a~0b/c~1d//0"}),
    ("hypothesis", {"statement": "Útlm módu je nižší. \U0001f4c9"}),
]
