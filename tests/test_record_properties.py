# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-ADMISSION — record properties
"""Hold records to properties over generated values, layouts and damaged bytes."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from hypothesis import example, given, settings
from hypothesis import strategies as st
from hypothesis.configuration import set_hypothesis_home_dir

from probantia_admission.payload import RecordError
from probantia_admission.record import parse_record, project_record, record_bytes, record_sha256
from record_documents import PAYLOADS, digest, edge, encode, node, sha256

# Hypothesis keeps its character tables in a directory; the ignored tool cache holds it, not the public tree.
set_hypothesis_home_dir(Path(__file__).resolve().parents[1] / ".tool-cache/hypothesis")
#: No example database: a failure prints the example, and nothing depends on an earlier run.
PROFILE = settings(database=None, deadline=None, max_examples=200)
DOCUMENTS = [
    *(node(kind) for kind in sorted(PAYLOADS)),
    edge("frames", digest("a"), digest("b")),
]
VALUES = st.recursive(
    st.none() | st.booleans() | st.integers(-(2**53) + 1, 2**53 - 1) | st.text(max_size=8),
    lambda inner: (
        st.lists(inner, max_size=3) | st.dictionaries(st.text(max_size=8), inner, max_size=3)
    ),
    max_leaves=8,
)


def _turned(value: Any, draw: st.DrawFn) -> Any:
    """Return the value with the members of every object in a drawn order."""
    if isinstance(value, dict):
        names = draw(st.permutations(list(value)))
        return {name: _turned(value[name], draw) for name in names}
    if isinstance(value, list):
        return [_turned(item, draw) for item in value]
    return value


@st.composite
def layouts(draw: st.DrawFn) -> tuple[dict[str, Any], bytes]:
    """Return a stated document and its bytes in another layout."""
    document = draw(st.sampled_from(DOCUMENTS))
    text = json.dumps(
        _turned(document, draw),
        indent=draw(st.none() | st.integers(0, 3)),
        ensure_ascii=draw(st.booleans()),
    )
    return document, text.encode("utf-8")


@PROFILE
@given(layouts())
def test_the_layout_never_changes_the_identity(drawn: tuple[dict[str, Any], bytes]) -> None:
    """Project every layout to the digest that the standard library gives the one form."""
    document, data = drawn
    projection = project_record(data)
    assert projection.record_sha256 == sha256(document)
    assert record_bytes(projection.record) == encode(document)


@st.composite
def damages(draw: st.DrawFn) -> tuple[dict[str, Any], int, int]:
    """Return a document, a place in its bytes and another byte for that place."""
    document = draw(st.sampled_from(DOCUMENTS))
    data = encode(document)
    at = draw(st.integers(0, len(data) - 1))
    return document, at, draw(st.integers(0, 255).filter(lambda byte: byte != data[at]))


#: The place of a letter in the statement of a hypothesis; another letter there gives another record.
STATEMENT = node("hypothesis", statement="A")
LETTER = encode(STATEMENT).index(b'"A"') + 1


@PROFILE
@given(damages())
@example((STATEMENT, 0, ord("x")))
@example((STATEMENT, LETTER, ord("B")))
def test_a_damaged_record_is_refused_or_another_record(
    damage: tuple[dict[str, Any], int, int],
) -> None:
    """Refuse changed bytes by name, or read a record whose identity is their own digest."""
    document, at, byte = damage
    received = bytearray(encode(document))
    received[at] = byte
    try:
        record = parse_record(bytes(received))
    except RecordError as error:
        assert str(error) == f"{error.code}: {error.detail}"
    else:
        assert record_bytes(record) == bytes(received)
        assert record_sha256(record) != sha256(document)


@st.composite
def fields(draw: st.DrawFn) -> tuple[str, str, Any]:
    """Return a kind of record, one field of its payload and any value for it."""
    kind = draw(st.sampled_from(sorted(PAYLOADS)))
    return kind, draw(st.sampled_from(sorted(node(kind)["payload"]))), draw(VALUES)


@PROFILE
@given(fields())
@example(("hypothesis", "statement", None))
@example(("hypothesis", "statement", "Another statement."))
def test_any_value_in_any_field_is_read_or_refused(changed: tuple[str, str, Any]) -> None:
    """Raise nothing but the package's own refusal, whatever a payload field holds."""
    kind, field, value = changed
    document = node(kind)
    document["payload"][field] = value
    received = json.dumps(document, ensure_ascii=False).encode("utf-8")
    try:
        projection = project_record(received)
    except RecordError as error:
        assert error.code
    else:
        assert parse_record(record_bytes(projection.record)) == projection.record


@PROFILE
@given(st.text(min_size=1))
@example(" ")
@example("A")
def test_a_statement_keeps_every_character(statement: str) -> None:
    """Give a text back unchanged, or refuse it as blank."""
    document = node("hypothesis", statement=statement)
    received = json.dumps(document).encode("ascii")
    try:
        record = project_record(received).record
    except RecordError as error:
        assert error.code == "empty_text" and not statement.strip("\ufeff").strip()
    else:
        assert json.loads(record_bytes(record))["payload"]["statement"] == statement
