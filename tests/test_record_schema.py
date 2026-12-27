# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-ADMISSION — agreement of the record schema
"""Hold the shipped JSON Schema and the reader to the same accepted and refused records."""

from __future__ import annotations

import json
import unicodedata
from importlib import resources
from pathlib import Path
from typing import Any

import pytest
from jsonschema import Draft202012Validator

from probantia_admission.payload import RecordError
from probantia_admission.record import SCHEMA_ID, parse_record, project_record
from record_cases import (
    EDGE_REFUSALS,
    NODE_REFUSALS,
    OTHER_FORMS,
    PAYLOAD_REFUSALS,
    RECORDS,
    STATUSES,
)
from record_documents import PAYLOADS, changed, deleting, digest, edge, encode, node, setting

ROOT = Path(__file__).resolve().parents[1]
SCHEMA_FILE = ROOT / "schemas" / f"{SCHEMA_ID}.schema.json"
SCHEMA: dict[str, Any] = json.loads(SCHEMA_FILE.read_text(encoding="utf-8"))
VALIDATOR = Draft202012Validator(SCHEMA)
#: What the schema's own description leaves to the reader: agreement between members.
BEYOND = {"cross_role_lineage_overlap", "duplicate_occurrence", "edge_to_itself"}
IMPOSSIBLE_DAY = {"effective_utc": "2026-02-30T00:00:00Z"}


def _refused(document: dict[str, Any], code: str) -> None:
    """Refuse the document in the reader, and in the schema unless the rule lies beyond it."""
    with pytest.raises(RecordError) as error:
        parse_record(encode(document))
    assert error.value.code == code
    assert VALIDATOR.is_valid(document) == (code in BEYOND), code


def test_the_schema_is_valid_and_shipped_in_the_package() -> None:
    """Ship the reviewed schema byte for byte, named like the records it describes."""
    Draft202012Validator.check_schema(SCHEMA)
    assert SCHEMA["$id"] == SCHEMA_ID
    shipped = resources.files("probantia_admission") / "schemas/record_identity.v1.schema.json"
    assert shipped.read_bytes() == SCHEMA_FILE.read_bytes()


@pytest.mark.parametrize("kind", sorted(PAYLOADS))
def test_the_schema_accepts_every_node_kind(kind: str) -> None:
    """Accept each stated payload under its own kind and under no other of another form."""
    assert VALIDATOR.is_valid(node(kind))
    alike = {"freeze_ref", "hypothesis_ref"}  # both hold one reference to a domain's record
    for other in set(PAYLOADS) - (alike if kind in alike else {kind}):
        mixed = {**node(kind), "node_kind": other}
        with pytest.raises(RecordError):
            parse_record(encode(mixed))
        assert not VALIDATOR.is_valid(mixed), other


def test_the_schema_accepts_what_the_reader_accepts() -> None:
    """Accept every stated record and the other forms of the kinds."""
    documents = [*RECORDS.values()]
    documents += [node(kind, **changes) for kind, changes in OTHER_FORMS]
    documents += [node("admission_receipt", **changes) for changes in STATUSES]
    for document in documents:
        parse_record(encode(document))
        assert VALIDATOR.is_valid(document)


@pytest.mark.parametrize(("change", "code"), NODE_REFUSALS)
def test_the_schema_refuses_the_same_nodes(change: Any, code: str) -> None:
    """Refuse a wrong producer, role, kind or member in both."""
    _refused(changed(node("hypothesis"), change), code)


@pytest.mark.parametrize(("change", "code"), EDGE_REFUSALS)
def test_the_schema_refuses_the_same_edges(change: Any, code: str) -> None:
    """Refuse a wrong relation or member in both."""
    _refused(changed(edge("frames", digest("a"), digest("b")), change), code)


@pytest.mark.parametrize(
    ("kind", "changes", "code"),
    [case for case in PAYLOAD_REFUSALS if case[1] != IMPOSSIBLE_DAY],
)
def test_the_schema_refuses_the_same_payloads(
    kind: str, changes: dict[str, Any], code: str
) -> None:
    """Refuse in both what breaks a rule of a kind, except agreement between members."""
    _refused(node(kind, **changes), code)


@pytest.mark.parametrize(
    ("kind", "field"), [("disposition", "effective_utc"), ("admission_receipt", "decided_utc")]
)
def test_only_the_reader_knows_the_calendar(kind: str, field: str) -> None:
    """Refuse a day that does not exist, whose form the schema accepts."""
    document = node(kind, **{field: IMPOSSIBLE_DAY["effective_utc"]})
    assert VALIDATOR.is_valid(document)
    with pytest.raises(RecordError) as error:
        parse_record(encode(document))
    assert error.value.code == "invalid_value"


#: A text that no refusal may repeat.
CONTENT = "private-content-7f3a"
#: Values for a place that holds an object or an array.
GROUPS: list[Any] = [None, True, 1, CONTENT, [], {}, [None], {"name": 1}, {"Name": 1}]
#: Values for any other place: one of each form, so that no place takes the form of another.
VALUES: list[Any] = [
    *(None, True, 1, [], {}, "", CONTENT, "Anna", "alpha-domain", "alpha_word", "a.b"),
    *("role-ab", "a" * 64, "a" * 40, "0.5", "/", "2026-12-31T23:59:59Z"),
]
#: One place of each form with values at its borders.
BORDERS: list[tuple[str, str, list[Any]]] = [
    ("decision", "proposal_sha256", ["a" * 63, "a" * 65, "A" * 64, "g" * 64, "a" * 64 + "\n"]),
    (
        "decision",
        "owner_role_id",
        ["role-a", "role-" + "a" * 16, "role-" + "a" * 17, "role-Ab", "role-ab\n", "role-a-b"],
    ),
    ("outcome_ref", "holder", ["a", "a" * 64, "a" * 65, "9a", "-a", "aB", "a\n"]),
    ("disposition", "reason_code", ["a", "a" * 64, "a" * 65, "9a", "_a", "aB", "a\n"]),
    ("freeze_ref", "record/schema_id", ["a" + ".b" * 7, "a" + ".b" * 8, "a.B", "a.", "9.a", "a.9"]),
    (
        "cost_record",
        "own_costs/0/quantity",
        ["0", "0.50", "1" + "0" * 39, "1" + "0" * 40, "0." + "0" * 39 + "1", "0." + "0" * 40 + "1"],
    ),
    ("verdict_ref", "pointer", ["", "/~", "/~1", "/~2", "a/", "//", "/\n", "\n"]),
    (
        "disposition",
        "effective_utc",
        [
            f"2026-12-31T{time}"
            for time in (
                "00:00:00Z",
                "24:00:00Z",
                "23:60:00Z",
                "23:59:60Z",
                "23:59:59",
                "23:59:59Z\n",
            )
        ],
    ),
    ("forecast", "forecast_count", [0, 1, -1, 2**53 - 1, 2**53]),
    ("protocol_frame", "replay_capsule/source_date_epoch", [0, -1, 2**53 - 1, 2**53]),
    (
        "outcome_ref",
        "observation_basis/0/source_coordinate/pub",
        [0, -(2**53) + 1, -(2**53), 2**53 - 1, 2**53],
    ),
]


def _words(schema: Any) -> set[str]:
    """Return every word of every closed list in the schema."""
    if isinstance(schema, list):
        return {word for item in schema for word in _words(item)}
    if not isinstance(schema, dict):
        return set()
    own = {word for word in schema.get("enum", ()) if word is not None}
    return own.union(*(_words(item) for item in schema.values()))


def _places(value: Any, path: str = "") -> list[tuple[str, Any]]:
    """Return the path and the value of every member and item below a value."""
    if isinstance(value, dict):
        inner = list(value.items())
    elif isinstance(value, list):
        inner = [(str(at), item) for at, item in enumerate(value)]
    else:
        return []
    return [
        found
        for name, item in inner
        for found in [(path + name, item), *_places(item, f"{path}{name}/")]
    ]


def _agree(shape: Draft202012Validator, document: dict[str, Any], path: str, value: Any) -> None:
    """Put the value at the place and ask the reader and the schema for one answer."""
    altered = changed(document, setting(path, value))
    valid = shape.is_valid(altered)
    try:
        project_record(encode(altered))
    except RecordError as error:
        assert CONTENT not in str(error), path
        assert not valid or error.code in BEYOND, (path, value, str(error))
    else:
        assert valid, (path, value)


def _shape(document: dict[str, Any]) -> Draft202012Validator:
    """Return the schema of the one shape that takes the document, which is quicker than all."""
    shapes = [SCHEMA["$defs"]["edge"], *SCHEMA["oneOf"][:-1]]
    validators = [Draft202012Validator({"$defs": SCHEMA["$defs"], **shape}) for shape in shapes]
    (found,) = [validator for validator in validators if validator.is_valid(document)]
    return found


@pytest.mark.parametrize("name", sorted(RECORDS))
def test_the_schema_and_the_reader_agree_at_every_place(name: str) -> None:
    """Put a value of every form, and every word of a closed list, at every place of a record.

    A place that says the same in the plain record of its kind is tried there alone, and the
    producer, which every record names in the same way, with the hypothesis.
    """
    document = RECORDS[name]
    kind = document.get("node_kind", "edge")
    settled = [("node_kind", kind)]  # it names the shape and has tests of its own
    settled += [] if name == kind else _places(RECORDS[kind])
    if name != "hypothesis":
        settled += _places({"artifact_identity": document["artifact_identity"]})
    shape, words = _shape(document), _words(SCHEMA)
    for path, present in _places(document):
        if (path, present) in settled:
            continue
        if isinstance(present, dict | list):
            values = GROUPS
        else:
            values = [*VALUES, *(sorted(words) if present in words else ())]
        for value in values:
            _agree(shape, document, path, value)


@pytest.mark.parametrize("name", sorted(RECORDS))
def test_the_schema_closes_every_object(name: str) -> None:
    """Refuse a record that lacks one member anywhere, and one with a member more in any object."""
    document = RECORDS[name]
    shape = _shape(document)
    for path, present in [("", document), *_places(document)]:
        if not isinstance(present, dict) or path.endswith("/source_coordinate"):
            continue  # the names of a coordinate are the owner's own
        inner = f"{path}/" if path else ""
        for change in (
            setting(f"{inner}further", "x"),
            *(deleting(inner + own) for own in present),
        ):
            assert not shape.is_valid(changed(document, change)), path


@pytest.mark.parametrize(("kind", "path", "values"), BORDERS)
def test_the_schema_and_the_reader_agree_at_the_borders(
    kind: str, path: str, values: list[Any]
) -> None:
    """Try the first value inside and the first outside of every form."""
    document = RECORDS[kind]
    for value in values:
        _agree(_shape(document), document, f"payload/{path}", value)


def test_a_text_of_blank_characters_is_no_text() -> None:
    """Refuse in both what Python or ECMAScript counts as white space, and no other invisible one."""
    text = Draft202012Validator(SCHEMA["$defs"]["text"])
    invisible = [
        character
        for character in map(chr, range(0x110000))
        if unicodedata.category(character) in {"Cc", "Cf", "Zl", "Zp", "Zs"}
    ]
    assert len(invisible) > 200
    for character in invisible:
        blank = character.isspace() or character == "\ufeff"
        assert text.is_valid(character) != blank, hex(ord(character))
        try:
            parse_record(encode(node("hypothesis", scope=character)))
        except RecordError as error:
            assert blank and error.code == "empty_text", hex(ord(character))
        else:
            assert not blank, hex(ord(character))


def test_the_schema_names_the_same_edge_kinds() -> None:
    """Name exactly the edge kinds of the schema when an edge is of another."""
    kinds = SCHEMA["$defs"]["edge"]["properties"]["edge_kind"]["enum"]
    with pytest.raises(RecordError) as error:
        parse_record(encode({**edge("admits", digest("a"), digest("b")), "edge_kind": "unknown"}))
    assert len(kinds) == 25
    assert error.value.detail == f"record.edge_kind is none of: {', '.join(kinds)}"
