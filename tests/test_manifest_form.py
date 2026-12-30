# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-ADMISSION — tests of the form of an evidence manifest
"""Hold the reader of a manifest to the schema of the tool that writes it, and to the rules beside it."""

from __future__ import annotations

import hashlib
import json
from copy import deepcopy
from pathlib import Path
from typing import Any, get_args

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from hypothesis.configuration import set_hypothesis_home_dir
from jsonschema import Draft202012Validator

from manifest_documents import CHECKED, REPRODUCED, SOUND_CLAIMS, claim, manifest, reference
from probantia_admission._manifest_form import (
    SCHEMA_ID,
    SCHEMA_SHA256,
    DigestBasis,
    Maturity,
    Origin,
    StatedVerdict,
    ValidationStatus,
    manifest_document,
)
from probantia_admission.payload import RecordError

# Hypothesis keeps its character tables in a directory; the ignored tool cache holds it, not the public tree.
set_hypothesis_home_dir(Path(__file__).resolve().parents[1] / ".tool-cache/hypothesis")

SCHEMA = Path(__file__).parent / "outside/evidence_manifest_toolkit.manifest.v1.schema.json"
STATED: dict[str, Any] = json.loads(SCHEMA.read_text(encoding="utf-8"))
VALIDATOR = Draft202012Validator(STATED)
#: Values of every type, none of which a member of a manifest may have in the place of another.
VALUES: list[Any] = [None, True, 7, "", "x", [], ["x"], {}, {"x": 1}]


def refusal(document: Any) -> str | None:
    """Return the code with which a document is refused, or ``None`` when it is read."""
    try:
        manifest_document(document)
    except RecordError as error:
        return error.code
    return None


def places(value: Any, path: tuple[str | int, ...] = ()) -> list[tuple[str | int, ...]]:
    """Return the path of every member and item inside a value."""
    inside: list[tuple[str | int, Any]] = []
    if isinstance(value, dict):
        inside = list(value.items())
    elif isinstance(value, list):
        inside = list(enumerate(value))
    return [one for key, item in inside for one in ((*path, key), *places(item, (*path, key)))]


def changed(document: Any, path: tuple[str | int, ...], value: Any) -> Any:
    """Return a copy with another value at one place, or without the place for ``...``."""
    copy = deepcopy(document)
    holder = copy
    for key in path[:-1]:
        holder = holder[key]
    if value is ...:
        del holder[path[-1]]
    else:
        holder[path[-1]] = value
    return copy


def test_the_schema_is_the_one_that_the_reader_names() -> None:
    """Compare the digest of the file, and its identifier."""
    assert hashlib.sha256(SCHEMA.read_bytes()).hexdigest() == SCHEMA_SHA256
    assert STATED["properties"]["schema_id"] == {"const": SCHEMA_ID}


@pytest.mark.parametrize("made", SOUND_CLAIMS.values(), ids=SOUND_CLAIMS)
def test_a_sound_manifest_is_read_word_for_word(made: dict[str, Any]) -> None:
    """Find every member of the document in what was read."""
    document = manifest(
        made,
        claim("executed", claim_id="another"),
        derived_from=[reference(b"an older manifest", "jcs_content")],
    )
    assert VALIDATOR.is_valid(document)
    read = manifest_document(document)
    assert (read.producer.tool, read.producer.version) == ("example-runner", "1.0")
    assert (read.producer.principal, read.created_at) == ("alpha-domain", "2026-12-30T09:00:00Z")
    first, second = read.claims
    assert (first.claim_id, first.statement) == (made["claim_id"], made["statement"])
    assert (first.origin, first.evidence_maturity, first.verdict) == (
        made["origin"],
        made["evidence_maturity"],
        made["verdict"],
    )
    assert first.limitations == tuple(made["limitations"])
    assert first.scope.exclusions == ("another temperature",)
    assert (first.scope.input_class, first.scope.observation_window) == ("one board", "one day")
    assert first.validation.status == made["validation"]["status"]
    assert first.validation.runner_id == made["validation"].get("runner_id")
    stated = made["validation"].get("independent_of_producer")
    assert first.validation.independent_of_producer is stated
    assert (first.validation.record is None) == ("record_ref" not in made["validation"])
    assert (first.measurement is None) == (made["origin"] != "measured")
    assert second.claim_id == "another"
    payload = document["payload_ref"]
    assert (read.payload.sha256, read.payload.byte_length, read.payload.schema_id) == (
        payload["digest"].removeprefix("sha256:"),
        int(payload["byte_length"]),
        "example.payload.v1",
    )
    assert (read.source.digest_basis, read.source.schema_id) == ("raw_bytes", None)
    assert [one.digest_basis for one in read.derived_from] == ["jcs_content"]


FULL = manifest(
    claim("measured", validation=REPRODUCED, evidence_maturity="validated"),
    claim("architecture_only"),
    derived_from=[reference(b"an older manifest")],
)


@pytest.mark.parametrize("path", places(FULL), ids=lambda path: "/".join(map(str, path)))
def test_the_reader_and_the_schema_agree_at_every_place(path: tuple[str | int, ...]) -> None:
    """Leave out each member, and put a value of every type and a stranger into its place."""
    assert VALIDATOR.is_valid(FULL) and refusal(FULL) is None
    assert refusal({**FULL, "unknown": "x"}) == "unexpected_field"
    for value in (..., *VALUES):
        document = changed(FULL, path, value)
        assert (refusal(document) is None) == VALIDATOR.is_valid(document), value
    holder: Any = FULL
    for key in path:
        holder = holder[key]
    if isinstance(holder, dict):
        assert refusal(changed(FULL, (*path, "unknown"), "x")) == "unexpected_field"


DIGEST = "ab" * 32


@pytest.mark.parametrize(
    ("member", "values"),
    [
        (
            "digest",
            [f"sha256:{DIGEST.upper()}", f"sha256:{DIGEST[1:]}", f"sha256:{DIGEST}a", DIGEST],
        ),
        ("byte_length", ["01", "-1", "1.0", " 1", "1" * 257]),
        ("digest_basis", ["raw", "RAW_BYTES"]),
    ],
)
def test_another_spelling_is_refused_as_the_schema_refuses_it(
    member: str, values: list[str]
) -> None:
    """Take a digest in small letters and a length without a sign or a leading zero, and nothing else."""
    for value in values:
        document = manifest(source_ref={**reference(b""), member: value})
        assert not VALIDATOR.is_valid(document), value
        assert refusal(document) == "invalid_value", value


def test_the_words_of_the_reader_are_those_of_the_schema() -> None:
    """Accept each word that the schema lists at a place, and no word beside them."""
    claims = STATED["properties"]["claims"]["items"]["properties"]
    for words, listed in (
        (Origin, claims["origin"]),
        (Maturity, claims["evidence_maturity"]),
        (StatedVerdict, claims["verdict"]),
        (ValidationStatus, claims["validation"]["properties"]["status"]),
        (DigestBasis, STATED["properties"]["payload_ref"]["properties"]["digest_basis"]),
    ):
        assert get_args(words.__value__) == tuple(listed["enum"])


ORIGINS = ("architecture_only", "executed", "simulated", "measured")
VERDICTS = ("not_evaluated", "agree", "unclassifiable", "pass", "fail")
VALIDATIONS: list[dict[str, Any]] = [
    {"status": "not_claimed"},
    {"status": "not_claimed", "runner_id": "beta-domain"},
    {"status": "not_claimed", "record_ref": CHECKED["record_ref"]},
    {"status": "not_claimed", "independent_of_producer": False},
    CHECKED,
    {**CHECKED, "independent_of_producer": True},
    {key: value for key, value in CHECKED.items() if key != "runner_id"},
    {key: value for key, value in CHECKED.items() if key != "record_ref"},
    REPRODUCED,
    {**REPRODUCED, "independent_of_producer": False},
    {**CHECKED, "status": "independently_reproduced"},
    {key: value for key, value in REPRODUCED.items() if key != "runner_id"},
    {key: value for key, value in REPRODUCED.items() if key != "record_ref"},
]


@pytest.mark.parametrize(
    "validation", VALIDATIONS, ids=lambda one: "-".join(map(str, one.values()))[:40]
)
@pytest.mark.parametrize("origin", ORIGINS)
def test_words_that_contradict_each_other_are_refused_as_the_schema_refuses_them(
    origin: str, validation: dict[str, Any]
) -> None:
    """Combine each origin and each check with every maturity, verdict and measurement."""
    measurement = claim("measured")["measurement"]
    for maturity in (*ORIGINS, "validated"):
        for verdict in VERDICTS:
            made = claim(origin, validation=validation, evidence_maturity=maturity, verdict=verdict)
            other = dict(made)
            if other.pop("measurement", None) is None:
                other["measurement"] = measurement
            for one in (made, other):
                document = manifest(one)
                code = refusal(document)
                assert (code is None) == VALIDATOR.is_valid(document)
                assert code in (None, "field_state_mismatch")


@pytest.mark.parametrize(
    ("made", "code"),
    [
        (manifest(claim("executed"), claim("executed")), "duplicate_occurrence"),
        (
            manifest(
                claim(
                    validation={**REPRODUCED, "runner_id": "alpha-domain"},
                    evidence_maturity="validated",
                )
            ),
            "field_state_mismatch",
        ),
        (manifest(created_at="2026-02-30T09:00:00Z"), "invalid_value"),
        (manifest(created_at="2026-12-30T09:00:60Z"), "invalid_value"),
        (manifest(created_at="the first day, Z"), "invalid_value"),
        (manifest(created_at="2026-12-30T09:00:00+01:00Z"), "invalid_value"),
        (manifest(created_at="2026-12-30T09:00:00.Z"), "invalid_value"),
    ],
    ids=[
        "one name twice",
        "own reproduction",
        "no such day",
        "a leap second",
        "no time",
        "an offset",
        "an empty fraction",
    ],
)
def test_what_the_schema_cannot_say_is_refused(made: dict[str, Any], code: str) -> None:
    """Refuse a repeated name, a reproduction by the producer, and a time that no clock shows."""
    assert VALIDATOR.is_valid(made)
    assert refusal(made) == code


@pytest.mark.parametrize("schema", ["evidence_manifest_toolkit.manifest.v2", "x"])
def test_another_version_is_refused_by_name(schema: str) -> None:
    """Say that the schema is another one, before anything else is read."""
    assert refusal({"schema_id": schema}) == "wrong_schema"
    assert refusal(manifest(canonical_profile=schema)) == "wrong_schema"


def test_a_time_with_a_fraction_is_kept_as_it_is_written() -> None:
    """Keep every digit, because nothing is compared with the time here."""
    written = "2026-12-30T09:00:00.1234567890Z"
    assert manifest_document(manifest(created_at=written)).created_at == written


@settings(database=None, deadline=None, max_examples=60)
@given(length=st.integers(0, 10**255), text=st.text(min_size=1))
def test_any_length_and_any_text_are_read(length: int, text: str) -> None:
    """Read lengths of up to 256 digits, and texts of any characters, also of spaces alone."""
    source = {**reference(b""), "byte_length": str(length), "media_type": text}
    document = manifest(source_ref=source)
    assert VALIDATOR.is_valid(document)
    read = manifest_document(document)
    assert (read.source.byte_length, read.source.media_type) == (length, text)
