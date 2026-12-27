# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-ADMISSION — agreement of the adapter schema
"""Hold the shipped JSON Schema and the reader to the same accepted and refused documents."""

from __future__ import annotations

import json
from importlib import resources
from pathlib import Path
from typing import Any

import pytest
from jsonschema import Draft202012Validator

from adapter_documents import BROKEN, OTHERS, SCHEMA_ID, SOUND
from probantia_admission.adapter import (
    Comparison,
    Declaration,
    Inspection,
    Outcome,
    answer_bytes,
    parse_answer,
)
from probantia_admission.payload import RecordError
from record_documents import Change, changed, deleting, digest, encode, setting

ROOT = Path(__file__).resolve().parents[1]
SCHEMA_FILE = ROOT / "schemas" / f"{SCHEMA_ID}.schema.json"
SCHEMA: dict[str, Any] = json.loads(SCHEMA_FILE.read_text(encoding="utf-8"))
VALIDATOR = Draft202012Validator(SCHEMA)
#: The schema of each kind alone, which is quicker than all.
SHAPES = {
    kind: Draft202012Validator({"$defs": SCHEMA["$defs"], "$ref": f"#/$defs/{kind}"})
    for kind in SOUND
}
#: What the schema's own description leaves to the reader: one name under members that differ.
BEYOND = {"duplicate_occurrence"}
CLASSES: dict[str, Any] = {
    "declaration": Declaration,
    "inspection": Inspection,
    "outcome": Outcome,
    "comparison": Comparison,
}
#: One value of every form, the words of every closed list, and the borders of the forms.
VALUES: list[Any] = [
    *(None, True, False, [], {}, [None], [[]], {"name": "a"}, {"name": "a", "parent": None}),
    *(-1, 0, 1, 2**53 - 1),
    *("", " ", "\n", "\ufeff", "\u200b", "any text", SCHEMA_ID, *SOUND),
    *("scored", "abstained", "excluded", "missing", "experiment", "domain"),
    *("agrees", "differs", "undecided", "Scored", "scored\n", "domain "),
    *("a" * 64, "a" * 64 + "\n", "a" * 63, "a" * 65, "A" * 64, "g" * 64),
    *(["a"], ["a", "a"], ["a", "b"], [" "], [1], ["a" * 64], [digest("a"), digest("a")]),
    [{"name": "a", "parent": None}],
    [{"name": "a", "parent": None}, {"name": "a", "parent": "b"}],
    [{"unit": "a", "state": "scored", "reason": None}],
    [{"unit": "a", "state": "missing", "reason": None}],
]


def _agree(document: dict[str, Any], change: Change, what: object) -> bool:
    """Ask the reader and the schema for one answer about the changed document, and return it."""
    altered = changed(document, change)
    valid = SHAPES[document["document_kind"]].is_valid(altered)
    try:
        answer = parse_answer(encode(altered), CLASSES[document["document_kind"]])
    except RecordError as error:
        assert not valid or error.code in BEYOND, (what, str(error))
        return False
    assert valid, what
    assert answer_bytes(answer) == encode(altered), what
    return True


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


def test_the_schema_is_valid_and_shipped_in_the_package() -> None:
    """Ship the reviewed schema byte for byte, named like the documents it describes."""
    Draft202012Validator.check_schema(SCHEMA)
    assert SCHEMA["$id"] == SCHEMA_ID
    shipped = resources.files("probantia_admission") / "schemas/adapter_protocol.v1.schema.json"
    assert shipped.read_bytes() == SCHEMA_FILE.read_bytes()


@pytest.mark.parametrize(("kind", "changes"), [*((kind, {}) for kind in SOUND), *OTHERS])
def test_both_accept_a_sound_document(kind: str, changes: dict[str, Any]) -> None:
    """Read, write again and validate every sound document."""
    assert VALIDATOR.is_valid({**SOUND[kind], **changes})
    assert _agree({**SOUND[kind], **changes}, setting("document_kind", kind), kind)


@pytest.mark.parametrize(
    ("kind", "change", "code"),
    [(row[1], row[2], row[3]) for row in BROKEN],
    ids=[row[0] for row in BROKEN],
)
def test_both_refuse_a_broken_document(kind: str, change: Change, code: str) -> None:
    """Refuse in both what breaks a rule of a member, and leave two names to the reader."""
    document = changed(SOUND[kind], change)
    with pytest.raises(RecordError) as error:
        parse_answer(encode(document), CLASSES[kind])
    assert error.value.code == code
    assert VALIDATOR.is_valid(document) == (code in BEYOND)


@pytest.mark.parametrize("kind", SOUND)
def test_both_agree_at_every_place(kind: str) -> None:
    """Put a value of every form and every word at every place.

    A place of another sound form that says the same as the first is tried in the first alone.
    """
    accepted, settled = 0, list[tuple[str, Any]]()
    for changes in ({}, *(new for of, new in OTHERS if of == kind)):
        document = {**SOUND[kind], **changes}
        for path, present in _places(document):
            if (path, present) in settled:
                continue
            for value in VALUES:
                accepted += _agree(document, setting(path, value), (path, value))
        settled += _places(document)
    assert accepted


@pytest.mark.parametrize("kind", SOUND)
def test_both_close_every_object(kind: str) -> None:
    """Refuse a document that lacks one member anywhere, and one with a member more anywhere."""
    for path, present in [("", SOUND[kind]), *_places(SOUND[kind])]:
        if not isinstance(present, dict):
            continue
        inner = f"{path}/" if path else ""
        for change in (setting(f"{inner}note", "x"), *(deleting(inner + own) for own in present)):
            assert not _agree(SOUND[kind], change, path)


def test_both_refuse_what_is_no_object() -> None:
    """Refuse every other JSON value in place of a whole document."""
    for value in (None, True, 1, "text", [], [SOUND["outcome"]]):
        assert not VALIDATOR.is_valid(value)
        for expected in CLASSES.values():
            with pytest.raises(RecordError):
                parse_answer(json.dumps(value).encode(), expected)


def test_both_refuse_a_repeated_state() -> None:
    """Refuse an inspection that says the same of one unit twice."""
    state = {"unit": "a", "state": "scored", "reason": None}
    document = {**SOUND["inspection"], "units": [state, state]}
    assert VALIDATOR.is_valid({**document, "units": [state]})
    assert not VALIDATOR.is_valid(document)
    with pytest.raises(RecordError, match="duplicate|twice|repeat"):
        parse_answer(encode(document), Inspection)


def test_both_know_the_largest_integer() -> None:
    """Take 9007199254740991 zero scores and not one more."""
    outcome = SOUND["outcome"]
    assert _agree(outcome, setting("scored_zero", 2**53 - 1), "largest")
    assert not _agree(outcome, setting("scored_zero", 2**53), "one more")
    assert not VALIDATOR.is_valid({**outcome, "scored_zero": 2**53})
