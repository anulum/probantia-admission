# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-ADMISSION — hand-stated record documents for tests
"""State one accepted payload of every node kind and build record documents around them.

Every value is written out here and none is taken from the package, so a test that accepts these
documents compares the package with an independent statement of the record form.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from copy import deepcopy
from typing import Any

SCHEMA_ID = "probantia_admission.record_identity.v1"


def digest(name: str) -> str:
    """Return a digest that stands for a named thing outside the record."""
    return hashlib.sha256(name.encode("utf-8")).hexdigest()


def domain_record(name: str) -> dict[str, Any]:
    """Return a reference to a record that another owner keeps."""
    return {
        "owner": "alpha-domain",
        "schema_id": "alpha.outcome-record.v2",
        "canonical_sha256": digest(f"{name} canonical"),
        "full_byte_sha256": digest(f"{name} as received"),
    }


COORDINATE: dict[str, Any] = {"archive_sha256": digest("archive"), "job": "job-7", "pub": 0}

#: One accepted payload per node kind. Each set stands in the order of its members' canonical bytes.
PAYLOADS: dict[str, dict[str, Any]] = {
    "admission_receipt": {
        "submission_sha256": digest("submission"),
        "decided_utc": "2026-12-26T21:00:00Z",
        "admission_status": "admitted",
        "pending_reason": None,
        "ground": None,
        "affected_sha256s": None,
        "ceiling": {"reference": "simulator", "strength": "feasibility"},
        "verified_digests": sorted([digest("projection"), digest("replay")]),
        "attested_digests": [
            {"sha256": digest("scores"), "attesting_role_id": "role-ev1", "signed": False}
        ],
        "outward_verifiable": False,
        "trust_policy_sha256": digest("trust policy"),
    },
    "attempt_ref": {
        "record": domain_record("attempt"),
        "attempt_id": "sweep-0007",
        "terminal_state": "completed",
        "ancestry": sorted(
            [
                {
                    "role": "calibration",
                    "parent_sha256": digest("calibration run"),
                    "parent_owner": "alpha-domain",
                },
                {
                    "role": "test",
                    "parent_sha256": digest("test set"),
                    "parent_owner": "beta-domain",
                },
            ],
            key=lambda parent: json.dumps(parent, sort_keys=True, separators=(",", ":")),
        ),
        "independence_key": digest("device and day"),
        "independence_state": None,
    },
    "cost_record": {
        "domain_spend": None,
        "own_costs": [{"resource": "processor time", "quantity": "12.5", "unit": "h"}],
    },
    "decision": {
        "proposal_sha256": digest("proposal"),
        "decision": "rejected",
        "owner_role_id": "role-ow1",
    },
    "disposition": {
        "target_artifact_sha256": digest("target"),
        "disposition": "withdrawn",
        "reason_code": "wrong_calibration",
        "effective_utc": "2026-12-26T16:45:00Z",
        "authority_reference": "approval record 12",
        "replacement_artifact_sha256": None,
    },
    "domain_decision": {
        "request_sha256": digest("request"),
        "decision": "declined",
        "reason": "The register is not calibrated.",
        "owner_role_id": "role-ow1",
    },
    "evaluation_ref": {
        "scorer_sha256": digest("scorer"),
        "metric": "Mean absolute error, in Hz.",
        "result_sha256": digest("result"),
        "evaluator_role_id": "role-ev1",
    },
    "forecast": {
        "frame_sha256": digest("frame"),
        "forecast_count": 12,
        "forecast_set_sha256": digest("forecasts"),
        "author_role_id": "role-au1",
    },
    "frame_review": {
        "frame_sha256": digest("frame"),
        "verdict": "CHANGES_REQUESTED",
        "points": ["State the unit.", "Fix the seed."],
        "reviewer_role_id": "role-re1",
    },
    "freeze_record": {
        "frame_sha256": digest("frame"),
        "previous_freeze_sha256": None,
        "frozen_items": [
            {"name": "analysis plan", "sha256": digest("analysis plan")},
            {"name": "scorer", "sha256": digest("scorer")},
        ],
        "owner_word_sha256": digest("owner word"),
        "role_assignment": {
            "author": "role-au1",
            "executor": "role-ex1",
            "custodian": "role-cu1",
            "evaluator": "role-ev1",
        },
    },
    "freeze_ref": {"record": domain_record("preregistration")},
    "hypothesis": {
        "statement": "The mode is damped.",
        "scope": "One model of one grid.",
        "origin": "A review of earlier runs.",
    },
    "hypothesis_ref": {"record": domain_record("hypothesis")},
    "model_update_proposal": {
        "model": "damping surrogate",
        "model_version": "0.3.0",
        "admitted_receipt_sha256s": [digest("receipt")],
        "expected_effect": "The error of the third mode falls.",
        "validity_window_change": "None.",
    },
    "opening_record": {
        "forecast_sha256": digest("forecast"),
        "outcome_sha256s": sorted([digest("outcome one"), digest("outcome two")]),
        "custodian_role_id": "role-cu1",
        "anchor": {
            "tier": "isolated_internal_anchor",
            "reference_sha256": digest("registration head"),
        },
    },
    "outcome_ref": {
        "record": domain_record("outcome"),
        "holder": "alpha-domain",
        "rights_sha256": digest("rights statement"),
        "opening_record_sha256": digest("opening"),
        "unavailability": None,
        "interval_custody": None,
        "observation_basis": [
            {
                "predicate": "measured_observable",
                "source_coordinate": COORDINATE,
                "basis": "conditional_recomputation",
                "reason": "Holds if the archived bits are the bits of the named detector.",
                "verification_sha256": None,
                "derived_from": [
                    {
                        "outcome_sha256": digest("archived outcome"),
                        "predicate": "archived_histogram",
                        "source_coordinate": COORDINATE,
                    }
                ],
            },
            {
                "predicate": "archived_histogram_total",
                "source_coordinate": COORDINATE,
                "basis": "independently_verified",
                "reason": "The counts were added again from the archive.",
                "verification_sha256": digest("receipt of the second count"),
                "derived_from": [],
            },
        ],
    },
    "protocol_frame": {
        "version": "0.6",
        "text_sha256": digest("frame text"),
        "domain_choices_sha256": digest("domain choices"),
        "verdict_sha256s": [],
        "replay_capsule": {
            "environment_kind": "wheelhouse",
            "environment_sha256": digest("wheels"),
            "source_date_epoch": 315532800,
            "schema_version": "1.0.0",
        },
    },
    "replication_bundle": {
        "member_sha256s": sorted([digest("frame"), digest("attempt")]),
        "environment_sha256": digest("wheels"),
        "release_decision_sha256": None,
    },
    "request": {
        "frame_sha256": digest("frame"),
        "question": "Does the damping fall below one per cent?",
        "requested_adapter": "oscillation",
        "expected_result_type": "damping ratio with interval",
    },
    "rights_grant": {
        "artifact_sha256": digest("artefact"),
        "derivative_scope": "scores only",
        "permitted_use": "score",
        "audience": "internal",
        "purpose": "one comparison",
        "approving_reference": "approval record 9",
    },
    "verdict_ref": {
        "record": domain_record("verdict"),
        "pointer": "/result/verdict",
        "verdict": "NOT_SUPPORTED",
        "scope": "One register on one day.",
        "authority": "the domain's review board",
    },
}


def identity() -> dict[str, Any]:
    """Return the producer of the test records."""
    return {
        "schema_id": SCHEMA_ID,
        "producer_distribution": "example-producer",
        "producer_version": "1.2.0",
        "producer_commit_sha": "0123456789abcdef0123456789abcdef01234567",
        "author_role_id": "role-au1",
    }


def node(kind: str, **changes: Any) -> dict[str, Any]:
    """Return a node document of the kind, with some fields of its payload changed."""
    payload = {**deepcopy(PAYLOADS[kind]), **changes}
    return {"artifact_identity": identity(), "node_kind": kind, "payload": payload}


def edge(kind: str, source: str, target: str, **changes: Any) -> dict[str, Any]:
    """Return an edge document between two digests."""
    return {
        "artifact_identity": identity(),
        "edge_kind": kind,
        "from_sha256": source,
        "to_sha256": target,
        "anchor_reference": None,
        **changes,
    }


def encode(document: object) -> bytes:
    """Return the canonical bytes of an ASCII-keyed document by the standard library alone."""
    return json.dumps(document, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode(
        "utf-8"
    )


def sha256(document: object) -> str:
    """Return the identity of a document from the standard library alone."""
    return hashlib.sha256(encode(document)).hexdigest()


type Change = Callable[[dict[str, Any]], None]


def setting(path: str, value: object) -> Change:
    """Return a change that sets one member, named by its path with slashes."""

    def change(document: dict[str, Any]) -> None:
        *parents, last = path.split("/")
        place: Any = document
        for part in parents:
            place = place[int(part)] if isinstance(place, list) else place[part]
        place[int(last) if isinstance(place, list) else last] = value

    return change


def deleting(path: str) -> Change:
    """Return a change that removes one member of an object."""

    def change(document: dict[str, Any]) -> None:
        *parents, last = path.split("/")
        place: Any = document
        for part in parents:
            place = place[int(part)] if isinstance(place, list) else place[part]
        del place[last]

    return change


def changed(document: dict[str, Any], *changes: Change) -> dict[str, Any]:
    """Return a copy of the document with the changes applied."""
    copy = deepcopy(document)
    for change in changes:
        change(copy)
    return copy
