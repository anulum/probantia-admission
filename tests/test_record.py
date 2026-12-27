# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-ADMISSION — record form behaviour
"""Hold every node kind to an independent statement of its form, field by field."""

from __future__ import annotations

import hashlib
import json
import random
import tracemalloc
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from multiprocessing import get_context
from typing import Any

import pytest
from syrupy.assertion import SnapshotAssertion
from typeguard import suppress_type_checks

from probantia_admission.payload import (
    BasisStatement,
    Hypothesis,
    OutcomeRef,
    RecordError,
    ReplicationBundle,
    SourceCoordinate,
)
from probantia_admission.record import (
    ArtifactIdentity,
    Edge,
    Node,
    parse_record,
    project_record,
    record_bytes,
    record_sha256,
)
from record_cases import (
    BASIS,
    EDGE_REFUSALS,
    NODE_REFUSALS,
    OTHER_FORMS,
    PAYLOAD_REFUSALS,
    RECORDS,
    STATUSES,
)
from record_documents import (
    COORDINATE,
    PAYLOADS,
    Change,
    changed,
    deleting,
    digest,
    edge,
    encode,
    node,
    setting,
    sha256,
)


def refusal(document: object) -> str:
    """Return the code with which the canonical bytes of a document are refused."""
    with pytest.raises(RecordError) as error:
        parse_record(encode(document))
    return error.value.code


@pytest.mark.parametrize("name", sorted(RECORDS))
def test_every_record_keeps_its_bytes_and_its_identity(name: str) -> None:
    """Accept each stated record and give back the bytes and the digest of the standard library."""
    document = RECORDS[name]
    record = parse_record(encode(document))
    if isinstance(record, Edge):
        assert record.edge_kind == document["edge_kind"]
    else:
        assert record.payload.kind == document["node_kind"]
    assert record_bytes(record) == encode(document)
    assert record_sha256(record) == sha256(document)


def test_the_node_kinds_are_the_stated_ones() -> None:
    """Name exactly the stated kinds when a record is of another."""
    with pytest.raises(RecordError) as error:
        parse_record(encode({**node("hypothesis"), "node_kind": "unknown"}))
    assert error.value.detail == f"record.node_kind is none of: {', '.join(sorted(PAYLOADS))}"


def _fields(value: Any, path: str = "") -> list[str]:
    """Return the path of every object member below a value."""
    if isinstance(value, list):
        return [found for at, item in enumerate(value) for found in _fields(item, f"{path}{at}/")]
    if not isinstance(value, dict):
        return []
    own = [f"{path}{name}" for name in value]
    return own + [
        found for name, item in value.items() for found in _fields(item, f"{path}{name}/")
    ]


@pytest.mark.parametrize("name", sorted(RECORDS))
def test_every_field_is_required_and_no_other_is_taken(name: str) -> None:
    """Refuse a record that lacks one member anywhere, and one with a member more in any object."""
    document = RECORDS[name]
    free = "/source_coordinate/"  # the names of a coordinate are the owner's own
    for path in _fields(document):
        if free not in path:
            assert refusal(changed(document, deleting(path))) == "missing_field", path
    objects = {path.rpartition("/")[0] for path in _fields(document) if free not in path}
    for path in objects:
        extra = setting(f"{path}/zusatz" if path else "zusatz", "x")
        assert refusal(changed(document, extra)) == "unexpected_field", path


@pytest.mark.parametrize("name", sorted(RECORDS))
def test_no_field_takes_a_value_of_another_type(name: str) -> None:
    """Refuse an object where a scalar or an array belongs, and a scalar where an object belongs."""
    document = RECORDS[name]
    for path in _fields(document):
        value: Any = document
        for part in path.split("/"):
            value = value[int(part)] if isinstance(value, list) else value[part]
        wrong: object = True if value is None or isinstance(value, dict) else {}
        expected = "unknown_kind" if path in {"node_kind", "edge_kind"} else "wrong_type"
        assert refusal(changed(document, setting(path, wrong))) == expected, path


LONG_COMMIT = "0123456789abcdef" * 4


@pytest.mark.parametrize(("change", "code"), NODE_REFUSALS)
def test_the_frame_of_a_node_is_closed(change: Change, code: str) -> None:
    """Refuse a producer, a role or a kind of another form, and an identifier inside the bytes."""
    assert refusal(changed(node("hypothesis"), change)) == code


@pytest.mark.parametrize("commit", ["0" * 40, LONG_COMMIT])
def test_a_commit_has_forty_or_sixty_four_characters(commit: str) -> None:
    """Accept the identifiers of both hash functions of the version control system."""
    change = setting("artifact_identity/producer_commit_sha", commit)
    record = parse_record(encode(changed(node("hypothesis"), change)))
    assert record.artifact_identity.producer_commit_sha == commit


@pytest.mark.parametrize(("change", "code"), EDGE_REFUSALS)
def test_the_form_of_an_edge_is_closed(change: Change, code: str) -> None:
    """Refuse an unknown relation, a node joined to itself and a record that is both shapes."""
    assert refusal(changed(edge("frames", digest("a"), digest("b")), change)) == code


@pytest.mark.parametrize("value", [None, True, 7, "record", []])
def test_a_record_is_an_object(value: object) -> None:
    """Refuse every other JSON value."""
    assert refusal(value) == "wrong_type"


@pytest.mark.parametrize("changes", STATUSES)
def test_a_receipt_says_what_its_status_asks_and_no_more(changes: dict[str, Any]) -> None:
    """Accept the other three statuses, and refuse each with a field that belongs to another one."""
    document = node("admission_receipt", **changes)
    assert record_bytes(parse_record(encode(document))) == encode(document)
    others = {
        "ground": "custody_stale_without_existence_anchor",
        "affected_sha256s": [digest("envelope")],
        "pending_reason": "awaiting_review",
        "ceiling": {"reference": "simulator", "strength": "feasibility"},
        "submission_sha256": digest("submission"),
    }
    for name, value in others.items():
        turned = None if document["payload"][name] is not None else value
        change = setting(f"payload/{name}", turned)
        assert refusal(changed(document, change)) == "field_state_mismatch", name


@pytest.mark.parametrize(("kind", "changes", "code"), PAYLOAD_REFUSALS)
def test_the_rules_of_a_kind(kind: str, changes: dict[str, Any], code: str) -> None:
    """Refuse, for its own reason, a payload that breaks one rule of its kind."""
    assert refusal(node(kind, **changes)) == code


@pytest.mark.parametrize(("kind", "changes"), OTHER_FORMS)
def test_the_other_accepted_forms_of_a_kind(kind: str, changes: dict[str, Any]) -> None:
    """Accept what a field may also say, and keep its bytes."""
    document = node(kind, **changes)
    assert record_bytes(parse_record(encode(document))) == encode(document)


@pytest.mark.parametrize(
    ("quantity", "accepted"),
    [
        ("0", True),
        ("12", True),
        ("0.5", True),
        ("10.05", True),
        ("0.0", False),
        ("12.50", False),
        ("012", False),
        ("-1", False),
        ("+1", False),
        ("1e3", False),
        (".5", False),
        ("1.", False),
        ("", False),
        ("1" + "0" * 40, False),
    ],
)
def test_a_quantity_has_one_spelling(quantity: str, accepted: bool) -> None:
    """Accept the shortest decimal text only, so that one amount has one identity."""
    costs = [{"resource": "processor time", "quantity": quantity, "unit": "h"}]
    document = node("cost_record", own_costs=costs)
    if accepted:
        assert record_bytes(parse_record(encode(document))) == encode(document)
    else:
        assert refusal(document) == "invalid_value"


def test_a_number_with_a_fraction_has_no_place_in_a_record() -> None:
    """Refuse a binary fraction before any rule of the kind is asked."""
    assert refusal(node("forecast", forecast_count=1.5)) == "float_not_allowed"


@pytest.mark.parametrize("sign", [1, -1])
def test_an_integer_is_bounded_where_every_reader_keeps_it_exact(sign: int) -> None:
    """Accept the largest integer that every JSON reader keeps, and refuse the next one."""
    for number, accepted in ((2**53 - 1, True), (2**53, False)):
        coordinate = {"shot": sign * number}
        document = node(
            "outcome_ref", observation_basis=[{**BASIS[0], "source_coordinate": coordinate}]
        )
        if accepted:
            assert record_bytes(parse_record(encode(document))) == encode(document)
        else:
            assert refusal(document) == "integer_out_of_range"


@pytest.mark.parametrize(
    ("kind", "path", "least"),
    [
        ("forecast", "payload/forecast_count", 1),
        ("protocol_frame", "payload/replay_capsule/source_date_epoch", 0),
    ],
)
def test_a_count_starts_at_its_least_value(kind: str, path: str, least: int) -> None:
    """Accept a single forecast and the epoch itself, and refuse the number below each."""
    accepted = changed(node(kind), setting(path, least))
    assert record_bytes(parse_record(encode(accepted))) == encode(accepted)
    assert refusal(changed(node(kind), setting(path, least - 1))) == "invalid_value"


def test_other_layouts_are_projected_and_refused_as_records() -> None:
    """Give one identity to every layout of a record, and accept only its one form as the record."""
    document = node("outcome_ref")
    turned = changed(document, setting("payload/observation_basis", list(reversed(BASIS))))
    layouts = [
        json.dumps(document, indent=2).encode(),
        json.dumps(document, sort_keys=True, separators=(",", ":")).encode() + b"\n",
        encode(turned),
    ]
    for data in layouts:
        projection = project_record(data)
        assert projection.record_sha256 == sha256(document)
        assert projection.full_byte_sha256 == hashlib.sha256(data).hexdigest()
        assert record_bytes(projection.record) == encode(document)
        with pytest.raises(RecordError) as error:
            parse_record(data)
        assert error.value.code == "record_not_canonical"
    exact = project_record(encode(document))
    assert exact.full_byte_sha256 == exact.record_sha256 == sha256(document)


def test_one_order_of_a_set_is_the_record() -> None:
    """Give the same identity to every order of a set's members and accept one of them."""
    generator = random.Random(20261226)
    members = [digest(f"member {number}") for number in range(6)]
    expected = sha256(node("replication_bundle", member_sha256s=sorted(members)))
    for _ in range(20):
        generator.shuffle(members)
        data = encode(node("replication_bundle", member_sha256s=list(members)))
        assert project_record(data).record_sha256 == expected


@pytest.mark.parametrize(
    ("data", "code"),
    [
        (b"", "not_json"),
        (b"\xef\xbb\xbf{}", "byte_order_mark"),
        (b"\xff", "not_utf8"),
        (b'{"node_kind":"hypothesis","node_kind":"hypothesis"}', "duplicate_key"),
        (b'{"node_kind":"\\ud800"}', "invalid_unicode"),
        (b"[" * 65 + b"]" * 65, "nesting_too_deep"),
        (b" " * (16 * 1024 * 1024 + 1), "document_too_large"),
    ],
)
def test_what_is_no_strict_document_is_no_record(data: bytes, code: str) -> None:
    """Carry the refusal of the strict reader through both entry points."""
    for read in (parse_record, project_record):
        with pytest.raises(RecordError) as error:
            read(data)
        assert error.value.code == code


IDENTITY = ArtifactIdentity("example-producer", "1.2.0", "0" * 40, "role-au1")


def test_a_record_made_by_hand_is_held_to_the_same_rules() -> None:
    """Refuse the bytes of an instance that no received record could give."""
    good = Node(IDENTITY, Hypothesis("The mode is damped.", "One model.", "A review."))
    assert parse_record(record_bytes(good)) == good
    turned = Node(IDENTITY, ReplicationBundle((digest("a"), digest("b")), digest("wheels"), None))
    assert parse_record(record_bytes(turned)) != turned  # its set is put into the one order
    outcome = parse_record(encode(node("outcome_ref")))
    assert isinstance(outcome, Node) and isinstance(outcome.payload, OutcomeRef)
    twice = SourceCoordinate((("job", 1), ("job", 2)))
    said = (BasisStatement("total", twice, "historical_as_reported", "Printed.", None, ()),)
    broken: list[tuple[Node | Edge, str]] = [
        (replace(good, artifact_identity=replace(IDENTITY, schema_id="other")), "wrong_schema"),
        (replace(good, payload=Hypothesis("", "One model.", "A review.")), "empty_text"),
        (replace(good, payload=Hypothesis("\ud800", "One model.", "A review.")), "invalid_unicode"),
        (
            replace(outcome, payload=replace(outcome.payload, observation_basis=said)),
            "duplicate_occurrence",
        ),
        (Edge(IDENTITY, "frames", digest("a"), digest("a"), None), "edge_to_itself"),
    ]
    for record, code in broken:
        with pytest.raises(RecordError) as error:
            record_bytes(record)
        assert error.value.code == code


@pytest.mark.parametrize("value", [1.5, b"bytes", {"a": 1}, Hypothesis, object()])
def test_a_value_without_a_place_in_json_is_refused(value: Any) -> None:
    """Refuse an instance made by hand that holds what no JSON document can."""
    record = Node(IDENTITY, Hypothesis("The mode is damped.", "One model.", "A review."))
    with suppress_type_checks():
        broken = replace(record, payload=Hypothesis(value, "One model.", "A review."))
        with pytest.raises(RecordError) as error:
            record_bytes(broken)
    assert error.value.code == "wrong_type"


def test_a_refusal_names_the_place(snapshot: SnapshotAssertion) -> None:
    """Say in every refusal which rule failed and where."""
    broken = [changed(node("hypothesis"), change) for change, _ in NODE_REFUSALS]
    broken += [
        changed(edge("frames", digest("a"), digest("b")), change) for change, _ in EDGE_REFUSALS
    ]
    broken += [node(kind, **changes) for kind, changes, _ in PAYLOAD_REFUSALS]
    lines = []
    for document in broken:
        with pytest.raises(RecordError) as error:
            parse_record(encode(document))
        lines.append(str(error.value))
    assert "\n".join(lines) == snapshot


def test_a_refusal_never_repeats_a_foreign_name() -> None:
    """Keep the name of a member that the record adds out of the text of the refusal."""
    secret = "private-content-7f3a"
    for document in (
        changed(node("hypothesis"), setting(f"payload/{secret}", "x")),
        changed(
            node("outcome_ref"),
            setting("payload/observation_basis/0/source_coordinate", {secret: 1}),
        ),
    ):
        with pytest.raises(RecordError) as error:
            parse_record(encode(document))
        assert secret not in str(error.value)


def test_a_refusal_crosses_to_another_process() -> None:
    """Keep code and detail when a process of a pool refuses the record."""
    data = encode(node("hypothesis", statement=" "))
    with ProcessPoolExecutor(1, get_context("spawn")) as pool:
        there = pool.submit(parse_record, data).exception(timeout=300)
    with pytest.raises(RecordError) as error:
        parse_record(data)
    here = error.value
    assert isinstance(there, RecordError)
    assert (there.code, there.detail, str(there)) == (here.code, here.detail, str(here))
    assert here.code == "empty_text"


def test_a_long_pointer_needs_little_memory() -> None:
    """Check a pointer of 200,000 parts with far less memory than a search that keeps them all."""
    data = encode(node("verdict_ref", pointer="/" * 200_000))
    tracemalloc.start()
    try:
        parse_record(data)
        _, most = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    assert most < 8_000_000


def test_a_coordinate_keeps_the_owner_s_names() -> None:
    """Return the parts of a coordinate in the order of their names."""
    record = parse_record(encode(node("outcome_ref")))
    assert isinstance(record, Node) and isinstance(record.payload, OutcomeRef)
    parts = record.payload.observation_basis[0].source_coordinate.parts
    assert parts == tuple(sorted(COORDINATE.items()))


def test_the_order_of_a_coordinate_s_names_says_nothing() -> None:
    """Find one statement given twice, also when the names of its place stand in another order."""
    turned = {**BASIS[0], "source_coordinate": dict(reversed(COORDINATE.items()))}
    received = json.dumps(node("outcome_ref", observation_basis=[turned])).encode()
    record = project_record(received).record
    assert isinstance(record, Node) and isinstance(record.payload, OutcomeRef)
    parts = record.payload.observation_basis[0].source_coordinate.parts
    assert parts == tuple(sorted(COORDINATE.items()))
    twice = [BASIS[0], {**turned, "basis": "blocked_missing_source"}]
    with pytest.raises(RecordError) as error:
        project_record(json.dumps(node("outcome_ref", observation_basis=twice)).encode())
    assert error.value.code == "duplicate_occurrence"
