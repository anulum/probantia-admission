# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-ADMISSION — schema of the admission receipt
"""Hold the schema of a receipt to the record schema and to the reader of records."""

from __future__ import annotations

import json
from importlib import resources
from pathlib import Path
from typing import Any

import pytest
from jsonschema import Draft202012Validator

from probantia_admission.payload import RecordError
from probantia_admission.record import parse_record
from record_cases import PAYLOAD_REFUSALS, RECORDS, STATUSES
from record_documents import PAYLOADS, changed, deleting, encode, node, setting

ROOT = Path(__file__).resolve().parents[1]


def _schema(name: str) -> dict[str, Any]:
    """Return a schema of the repository."""
    path = ROOT / "schemas" / f"probantia_admission.{name}.v1.schema.json"
    schema: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return schema


SCHEMA, RECORD = _schema("admission_receipt"), _schema("record_identity")
VALIDATOR = Draft202012Validator(SCHEMA)
#: What the description of the record schema leaves to the reader.
BEYOND = {"duplicate_occurrence"}
REFUSED = [row[1:] for row in PAYLOAD_REFUSALS if row[0] == "admission_receipt"]


def test_the_schema_is_valid_and_shipped() -> None:
    """Ship the reviewed schema byte for byte, named like the receipts it describes."""
    Draft202012Validator.check_schema(SCHEMA)
    assert SCHEMA["$id"] == "probantia_admission.admission_receipt.v1"
    reviewed = ROOT / "schemas" / f"{SCHEMA['$id']}.schema.json"
    shipped = resources.files("probantia_admission") / "schemas/admission_receipt.v1.schema.json"
    assert shipped.read_bytes() == reviewed.read_bytes()


def test_the_schema_is_the_receipt_part_of_the_record_schema() -> None:
    """Take every definition and the shape of the node from the record schema, unchanged."""
    shape = next(
        one
        for one in RECORD["oneOf"]
        if one["properties"].get("node_kind") == {"const": "admission_receipt"}
    )
    own = {"$defs", "$id", "$schema", "description", "title"}
    assert {name: part for name, part in SCHEMA.items() if name not in own} == shape
    assert SCHEMA["$defs"] == {name: RECORD["$defs"][name] for name in SCHEMA["$defs"]}


@pytest.mark.parametrize("changes", [{}, *STATUSES])
def test_the_schema_accepts_a_receipt_of_each_status(changes: dict[str, Any]) -> None:
    """Accept what the reader accepts."""
    document = node("admission_receipt", **changes)
    parse_record(encode(document))
    assert VALIDATOR.is_valid(document)


@pytest.mark.parametrize(("changes", "code"), REFUSED)
def test_the_schema_refuses_the_same_receipts(changes: dict[str, Any], code: str) -> None:
    """Refuse what the reader refuses, unless the rule lies beyond a schema."""
    document = node("admission_receipt", **changes)
    with pytest.raises(RecordError) as error:
        parse_record(encode(document))
    assert error.value.code == code
    assert VALIDATOR.is_valid(document) == (code in BEYOND)


def test_the_schema_accepts_no_other_record() -> None:
    """Refuse every other node and every edge, which the record schema accepts."""
    others = [node(kind) for kind in PAYLOADS if kind != "admission_receipt"]
    others += [one for one in RECORDS.values() if "edge_kind" in one]
    assert len(others) > len(PAYLOADS)
    record = Draft202012Validator(RECORD)
    for document in others:
        assert record.is_valid(document)
        assert not VALIDATOR.is_valid(document)


#: Every object of a receipt, by its place.
OBJECTS = ("", "artifact_identity/", "payload/", "payload/ceiling/", "payload/attested_digests/0/")


@pytest.mark.parametrize("place", OBJECTS)
def test_the_schema_closes_every_object(place: str) -> None:
    """Refuse a receipt without any one of its members, or with a further one."""
    sound = node("admission_receipt")
    found: Any = sound
    for part in place.split("/")[:-1]:
        found = found[int(part)] if isinstance(found, list) else found[part]
    for change in (setting(f"{place}further", None), *(deleting(place + name) for name in found)):
        assert not VALIDATOR.is_valid(changed(sound, change))
