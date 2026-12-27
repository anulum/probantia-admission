# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-ADMISSION — record edge behaviour
"""Hold the table of edges to an independent statement of it, for every pair of node kinds."""

from __future__ import annotations

from dataclasses import replace
from typing import Any

import pytest

from probantia_admission.payload import RecordError
from probantia_admission.record import ArtifactIdentity, Edge, Node, parse_record, verify_edge
from record_cases import NOT_SUBMITTED, PENDING, REFUSED, STATUSES, UNAVAILABLE
from record_documents import (
    COORDINATE,
    PAYLOADS,
    digest,
    domain_record,
    edge,
    encode,
    node,
    sha256,
)

JUDGED = ["attempt_ref", "evaluation_ref"]

#: For each edge kind: its source kinds, its target kinds, and the source field that names the
#: target, or ``None`` where the two kinds are all that the relation asks for.
TABLE: dict[str, list[tuple[list[str], list[str], str | None]]] = {
    "admits": [(["admission_receipt"], JUDGED, None)],
    "attempts": [(["attempt_ref"], ["request"], None)],
    "bundles": [
        (
            ["replication_bundle"],
            [
                "admission_receipt",
                "attempt_ref",
                "evaluation_ref",
                "forecast",
                "freeze_record",
                "opening_record",
                "outcome_ref",
                "protocol_frame",
                "verdict_ref",
            ],
            "member_sha256s",
        )
    ],
    "chains": [(["freeze_record"], ["freeze_record"], "previous_freeze_sha256")],
    "costs": [(["cost_record"], ["attempt_ref", "request"], None)],
    "decides": [
        (["domain_decision"], ["request"], "request_sha256"),
        (["decision"], ["model_update_proposal"], "proposal_sha256"),
    ],
    "derives": [(["outcome_ref"], ["outcome_ref"], None)],
    "disposes": [
        (["disposition"], sorted(set(PAYLOADS) - {"disposition"}), "target_artifact_sha256")
    ],
    "evaluates": [(["evaluation_ref"], ["outcome_ref"], None)],
    "forecasts": [(["forecast"], ["protocol_frame"], "frame_sha256")],
    "frames": [(["hypothesis"], ["protocol_frame"], None)],
    "freezes": [(["freeze_record"], ["protocol_frame"], "frame_sha256")],
    "grants": [
        (
            ["rights_grant"],
            ["attempt_ref", "evaluation_ref", "outcome_ref", "replication_bundle"],
            "artifact_sha256",
        )
    ],
    "holds": [(["admission_receipt"], JUDGED, None)],
    "judges": [(["verdict_ref"], ["attempt_ref"], None)],
    "opened_in": [(["outcome_ref"], ["opening_record"], "opening_record_sha256")],
    "opens": [(["opening_record"], ["forecast"], "forecast_sha256")],
    "produces": [(["attempt_ref"], ["outcome_ref"], None)],
    "proposes": [(["model_update_proposal"], ["admission_receipt"], "admitted_receipt_sha256s")],
    "references": [
        (["hypothesis"], ["hypothesis_ref"], None),
        (["protocol_frame"], ["freeze_ref"], None),
    ],
    "refuses": [(["admission_receipt"], JUDGED, None)],
    "repairs": [(["admission_receipt"], ["admission_receipt"], None)],
    "requests": [(["request"], ["protocol_frame"], "frame_sha256")],
    "reviews": [(["frame_review"], ["protocol_frame"], "frame_sha256")],
    "supersedes": [
        ([kind], [kind], None)
        for kind in (
            "forecast",
            "hypothesis",
            "model_update_proposal",
            "protocol_frame",
            "replication_bundle",
            "request",
        )
    ],
}
ROWS = [
    (kind, source, target, field)
    for kind, rows in TABLE.items()
    for sources, targets, field in rows
    for source in sources
    for target in targets
]


def _node(document: dict[str, Any]) -> Node:
    record = parse_record(encode(document))
    assert isinstance(record, Node)
    return record


def _edge(kind: str, source: dict[str, Any], target: dict[str, Any]) -> Edge:
    record = parse_record(encode(edge(kind, sha256(source), sha256(target))))
    assert isinstance(record, Edge)
    return record


def refusal(kind: str, source: dict[str, Any], target: dict[str, Any]) -> str:
    """Return the code with which the edge between two documents is refused."""
    with pytest.raises(RecordError) as error:
        verify_edge(_edge(kind, source, target), _node(source), _node(target))
    return error.value.code


def _statement(predicate: str, basis: str, *inputs: tuple[dict[str, Any], str]) -> dict[str, Any]:
    """Return a statement of the basis, derived from statements of other outcomes."""
    verified = basis == "independently_verified"
    return {
        "predicate": predicate,
        "source_coordinate": COORDINATE,
        "basis": basis,
        "reason": "Stated for this test.",
        "verification_sha256": digest("receipt") if verified else None,
        "derived_from": sorted(
            (
                {
                    "outcome_sha256": sha256(outcome),
                    "predicate": cited,
                    "source_coordinate": COORDINATE,
                }
                for outcome, cited in inputs
            ),
            key=encode,
        ),
    }


def _outcome(*statements: dict[str, Any], **changes: Any) -> dict[str, Any]:
    """Return an outcome that makes the statements."""
    return node("outcome_ref", observation_basis=sorted(statements, key=encode), **changes)


def _agreeing(
    kind: str, source: str, target: str, field: str | None
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Return two node documents that say what the relation asks for."""
    reached = node(target)
    if kind == "repairs":
        reached = node(target, **REFUSED)
    elif source == target and field is None:
        reached["artifact_identity"]["producer_version"] = "1.1.0"  # the earlier of two versions
    elif kind == "opened_in":
        reached = node(target, outcome_sha256s=[domain_record("outcome")["canonical_sha256"]])
    if kind == "derives":
        cited = (reached, "measured_observable")
        return _outcome(_statement("label", "conditional_recomputation", cited)), reached
    changes: dict[str, Any] = {"refuses": REFUSED, "holds": PENDING}.get(kind, {})
    if kind == "admits":
        read = {"attempt_ref": digest("attempt as received"), "evaluation_ref": digest("result")}
        changes = {"verified_digests": [read[target]]}
    if field is not None:
        named = sha256(reached)
        changes = {field: [named] if field.endswith("s") else named}
    return node(source, **changes), reached


def test_the_table_has_25_kinds() -> None:
    """Accept every kind of the stated table, and name exactly these when an edge is of another."""
    with pytest.raises(RecordError) as error:
        parse_record(encode({**edge("admits", digest("a"), digest("b")), "edge_kind": "unknown"}))
    assert len(TABLE) == 25
    assert error.value.detail == f"record.edge_kind is none of: {', '.join(sorted(TABLE))}"
    for kind in TABLE:
        assert parse_record(encode(edge(kind, digest("a"), digest("b"))))


@pytest.mark.parametrize(("kind", "source", "target", "field"), ROWS)
def test_every_stated_relation_holds(
    kind: str, source: str, target: str, field: str | None
) -> None:
    """Accept each row, and refuse it when the source names another target than the edge."""
    left, right = _agreeing(kind, source, target, field)
    verify_edge(_edge(kind, left, right), _node(left), _node(right))
    if field is not None:
        other = digest("another record")
        left["payload"][field] = [other] if field.endswith("s") else other
        assert refusal(kind, left, right) == "edge_payload_mismatch"


@pytest.mark.parametrize("kind", sorted(TABLE))
def test_no_other_pair_of_kinds_is_joined(kind: str) -> None:
    """Refuse every pair of node kinds that the stated table does not name for the edge kind."""
    later = {name: node(name) for name in PAYLOADS}
    earlier = {name: node(name) for name in PAYLOADS}
    for document in earlier.values():
        document["artifact_identity"]["producer_version"] = "1.1.0"
    sources = {name: _node(document) for name, document in later.items()}
    targets = {name: _node(document) for name, document in earlier.items()}
    ends = {name: sha256(document) for name, document in earlier.items()}
    stated = {(source, target) for row, source, target, _ in ROWS if row == kind}
    for source in PAYLOADS:
        joined = _edge(kind, later[source], earlier[source])
        for target in PAYLOADS:
            if (source, target) in stated:
                continue
            with pytest.raises(RecordError) as error:
                verify_edge(
                    replace(joined, to_sha256=ends[target]), sources[source], targets[target]
                )
            assert error.value.code == "endpoint_kind_mismatch", (source, target)


@pytest.mark.parametrize(
    ("kind", "status"),
    [
        ("admits", REFUSED),
        ("admits", PENDING),
        ("refuses", {}),
        ("refuses", PENDING),
        ("holds", {}),
        ("holds", REFUSED),
        ("holds", NOT_SUBMITTED),
    ],
)
def test_a_receipt_judges_only_as_its_status_says(kind: str, status: dict[str, Any]) -> None:
    """Refuse an edge that states another outcome than the receipt from which it starts."""
    receipt = node("admission_receipt", **status)
    assert refusal(kind, receipt, node("attempt_ref")) == "edge_payload_mismatch"


def test_only_a_refused_receipt_is_repaired_and_only_an_admitted_one_proposes() -> None:
    """Look at the status of the receipt at which the edge ends."""
    later = node("admission_receipt")
    for status in ({}, *STATUSES):
        receipt = node("admission_receipt", outward_verifiable=True, **status)
        proposal = node("model_update_proposal", admitted_receipt_sha256s=[sha256(receipt)])
        if status == REFUSED:
            verify_edge(_edge("repairs", later, receipt), _node(later), _node(receipt))
        else:
            assert refusal("repairs", later, receipt) == "edge_payload_mismatch"
        if status == {}:
            verify_edge(_edge("proposes", proposal, receipt), _node(proposal), _node(receipt))
        else:
            assert refusal("proposes", proposal, receipt) == "edge_payload_mismatch"


@pytest.mark.parametrize("judged", JUDGED)
def test_a_receipt_admits_only_what_it_read(judged: str) -> None:
    """Ask that the digest of the admitted bytes is verified or attested in the receipt."""
    target = node(judged)
    read = digest("attempt as received" if judged == "attempt_ref" else "result")
    attested = [{"sha256": read, "attesting_role_id": "role-ev1", "signed": True}]
    for changes in ({"verified_digests": [read]}, {"attested_digests": attested}):
        receipt = node("admission_receipt", **changes)
        verify_edge(_edge("admits", receipt, target), _node(receipt), _node(target))
    assert refusal("admits", node("admission_receipt"), target) == "edge_payload_mismatch"
    refused = node("admission_receipt", verified_digests=[read], **REFUSED)
    assert refusal("admits", refused, target) == "edge_payload_mismatch"


#: The four bases, each stronger than the one before it.
BASES = [
    "blocked_missing_source",
    "conditional_recomputation",
    "historical_as_reported",
    "independently_verified",
]


@pytest.mark.parametrize("given", BASES)
def test_nothing_derived_is_stronger_than_what_it_cites(given: str) -> None:
    """Accept a derived statement up to the basis of the cited one and refuse a stronger one."""
    source = _outcome(_statement("total", given))
    for claimed in BASES:
        derived = _outcome(_statement("label", claimed, (source, "total")))
        if BASES.index(claimed) <= BASES.index(given):
            verify_edge(_edge("derives", derived, source), _node(derived), _node(source))
        else:
            assert refusal("derives", derived, source) == "edge_payload_mismatch", claimed


def test_a_join_is_as_weak_as_its_weakest_input() -> None:
    """Hold one derived statement against each of its inputs, and refuse at the weakest one."""
    inputs = {basis: _outcome(_statement(basis, basis)) for basis in BASES}
    for claimed in BASES:
        cited = [(outcome, basis) for basis, outcome in inputs.items()]
        derived = _outcome(_statement("label", claimed, *cited))
        for basis, source in inputs.items():
            if BASES.index(claimed) <= BASES.index(basis):
                verify_edge(_edge("derives", derived, source), _node(derived), _node(source))
            else:
                assert refusal("derives", derived, source) == "edge_payload_mismatch"


def test_a_derived_outcome_cites_a_statement_that_exists() -> None:
    """Refuse an outcome that cites nothing of the other one, another predicate or another place."""
    source = _outcome(_statement("total", "independently_verified"))
    blocked = "blocked_missing_source"
    moved = _statement("label", blocked, (source, "total"))
    moved["derived_from"][0]["source_coordinate"] = {"job": "job-8"}
    for statement in (
        _statement("label", blocked),
        _statement("label", blocked, (source, "mean")),
        _statement("label", blocked, (source, "total"), (source, "mean")),
        moved,
    ):
        assert refusal("derives", _outcome(statement), source) == "edge_payload_mismatch"


def test_an_unavailable_outcome_supports_no_value() -> None:
    """Refuse every derived statement of it but a blocked one, however well it was verified."""
    source = _outcome(
        _statement("energy_rank", "independently_verified"), unavailability=UNAVAILABLE
    )
    for claimed in BASES:
        derived = _outcome(_statement("frequency", claimed, (source, "energy_rank")))
        if claimed == "blocked_missing_source":
            verify_edge(_edge("derives", derived, source), _node(derived), _node(source))
        else:
            assert refusal("derives", derived, source) == "edge_payload_mismatch", claimed


def test_an_outcome_is_opened_only_where_its_record_is_listed() -> None:
    """Refuse an opening record that does not list the owner's digest of the outcome."""
    opening = node("opening_record")
    outcome = node("outcome_ref", opening_record_sha256=sha256(opening))
    assert refusal("opened_in", outcome, opening) == "edge_payload_mismatch"


def test_an_edge_made_by_hand_is_checked_before_its_nodes() -> None:
    """Refuse an edge that no received record could give, and a record in the wrong place."""
    document = node("admission_receipt", **REFUSED)
    receipt = _node(document)
    identity = ArtifactIdentity("example-producer", "1.2.0", "0" * 40, "role-au1")
    loop = Edge(identity, "repairs", sha256(document), sha256(document), None)
    nobody = replace(loop, artifact_identity=ArtifactIdentity("", "", "", ""))
    for edge_, target, code in (
        (loop, receipt, "edge_to_itself"),
        (nobody, receipt, "invalid_value"),
        (receipt, receipt, "wrong_type"),
        (loop, loop, "wrong_type"),
    ):
        with pytest.raises(RecordError) as error:
            verify_edge(edge_, receipt, target)
        assert error.value.code == code


def test_an_edge_is_held_against_its_own_nodes() -> None:
    """Refuse nodes in the other order, and a node beside the one the edge names."""
    left, right = node("hypothesis"), node("protocol_frame")
    joined = _edge("frames", left, right)
    other = node("protocol_frame", version="0.7")
    for source, target in ((right, left), (left, other), (node("hypothesis", scope="Two."), right)):
        with pytest.raises(RecordError) as error:
            verify_edge(joined, _node(source), _node(target))
        assert error.value.code == "endpoint_digest_mismatch"
