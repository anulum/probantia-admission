# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-ADMISSION — schemas of the submission and of the loop outcome
"""Hold the shipped JSON Schemas and the readers to the same accepted and refused documents."""

from __future__ import annotations

import json
from importlib import resources
from pathlib import Path
from typing import Any

import pytest
from jsonschema import Draft202012Validator

import outcome_documents
import submission_documents
from probantia_admission import outcome, submission
from record_documents import digest, encode, node
from submission_documents import (
    BAD_NAMES,
    NO_ENVELOPE,
    REPAIRS,
    REPLAYED,
    RESCORED,
    SOUND,
    UNLISTED,
    artefacts,
    at_every_place,
    stated,
)

ROOT = Path(__file__).resolve().parents[1]


def _schema(name: str) -> dict[str, Any]:
    """Return a schema of the repository."""
    path = ROOT / "schemas" / f"probantia_admission.{name}.v1.schema.json"
    schema: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return schema


SUBMISSION, OUTCOME = _schema("submission"), _schema("loop_outcome")
#: What the schema's own description leaves to the reader: agreement between artefacts.
BEYOND = {"duplicate_occurrence"}
#: Sound submissions whose members have another of their allowed forms.
OTHER_SUBMISSIONS: list[dict[str, Any]] = [
    NO_ENVELOPE,
    {"envelope__state": "stale", "envelope__older_anchor": True},
    {"envelope__state": "stale", "envelope__older_anchor": False},
    {"submitted_as": "replay", **REPLAYED},
    {"submitted_as": "reanalysis", **RESCORED},
    *({"artifacts__1__signed_statement": word} for word in ("none", "unchecked", "invalid")),
    {"repairs": REPAIRS},
    {"grants": []},
    {"procedure__openings__missing": 1_000_000 - 9},
    {**NO_ENVELOPE, "artifacts__1__attestation__signed": False},
]
#: Combinations that only the model of a submission refuses, and the schema too.
UNSOUND_SUBMISSIONS: list[tuple[str, dict[str, Any]]] = [
    ("an issued envelope without a digest", {"envelope__sha256": None}),
    ("a digest of no envelope", {"envelope__state": "no_envelope"}),
    ("an answer that nobody needs", {"envelope__older_anchor": True}),
    ("a stale envelope without the answer", {"envelope__state": "stale"}),
    ("a replay without its record", {"submitted_as": "replay"}),
    *((row[0], row[1]) for row in UNLISTED if row[3]),
]
#: Sound outcomes, and those whose finding is no fault of the document.
OTHER_OUTCOMES: list[dict[str, Any]] = [
    {"loop_status": "admitted", "ground": None},
    {"loop_status": "pending", "ground": None, "pending_reason": "awaiting_review"},
    {"loop_status": "not_submitted", "ground": None, "submission_sha256": None},
    {"ground": "The rights are missing."},
    {"owner_update": "accepted"},
    {"proposal_sha256": digest("proposal")},
]
#: No envelope was issued, and the targets have all three openings.
UNISSUED: dict[str, Any] = stated(
    **NO_ENVELOPE,
    procedure__openings={
        "sealed_until_after_registration": 3,
        "opened_before_registration": 3,
        "missing": 3,
    },
)
#: One value of every form, near misses of each, and the borders of the counts.
VALUES: list[Any] = [
    *(None, True, False, [], {}, [None], [[]], -1, 0, 1, 1.5),
    *(1_000_000, 1_000_001, 2**53 - 1, 2**53),
    *("", " ", "\n", "\ufeff", "any text", "any\ntext", "Verified", "verified\n"),
    *("a" * 64, "a" * 64 + "\n", "a" * 63, "A" * 64),
    *("role-au1", "role-au1\n", "role-", "Role-au1"),
    *("scores.csv", "scores.csv\n", "SCORES", "../scores.csv"),
    *("alpha-domain", "alpha-domain\n", "Alpha", "alpha.run.v1", "alpha.run.v1\n"),
    *("/result", "/result\n", "result", "/~2"),
    *(["a.json"], ["a.json", "b.json"], ["a.json", "a.json"], [1], ["../a.json"]),
]
#: What a refusal says that no schema can: another file, or a fact of several members.
READER_ALONE = ("not listed", "does not list", "not one JSON value", "counts more than")


def _decided(folder: Path, document: dict[str, Any], **files: bytes) -> int:
    """Return the exit code of the decision on a submission that lies with its files."""
    for name, data in {**submission_documents.FILES, **files}.items():
        (folder / name.replace("__", ".")).write_bytes(data)
    return _decided_again(folder, document)


def _decided_again(folder: Path, document: dict[str, Any]) -> int:
    """Return the exit code of the decision in a folder whose other files stay as they are."""
    path = folder / "submission.json"
    path.write_bytes(encode(document))
    with (folder / "report.json").open("w", encoding="utf-8") as stream:
        return submission.main(["decide", str(path), "2026-12-27T09:00:00Z"], output=stream)


def _checked(folder: Path, document: dict[str, Any]) -> int:
    """Return the exit code of the check of an outcome that lies with the verdict."""
    paths = [folder / "outcome.json", folder / "verdict.json"]
    for path, content in zip(paths, (document, node("verdict_ref")), strict=True):
        path.write_bytes(encode(content))
    with (folder / "report.json").open("w", encoding="utf-8") as stream:
        return outcome.main(["check", *map(str, paths)], output=stream)


@pytest.mark.parametrize(
    ("schema", "name"), [(SUBMISSION, "submission"), (OUTCOME, "loop_outcome")]
)
def test_the_schemas_are_valid_and_shipped(schema: dict[str, Any], name: str) -> None:
    """Ship the reviewed schema byte for byte, named like the documents it describes."""
    Draft202012Validator.check_schema(schema)
    assert schema["$id"] == f"probantia_admission.{name}.v1"
    reviewed = ROOT / "schemas" / f"{schema['$id']}.schema.json"
    shipped = resources.files("probantia_admission") / f"schemas/{name}.v1.schema.json"
    assert shipped.read_bytes() == reviewed.read_bytes()


@pytest.mark.parametrize("changes", [{}, *OTHER_SUBMISSIONS])
def test_both_accept_a_submission(tmp_path: Path, changes: dict[str, Any]) -> None:
    """Read and decide what the schema accepts, or miss only a file of the repair."""
    document = stated(**changes)
    assert Draft202012Validator(SUBMISSION).is_valid(document)
    assert _decided(tmp_path, document) in ((3,) if "repairs" in changes else (0, 5))


@pytest.mark.parametrize(
    ("changes", "code"),
    [(row[1], row[2]) for row in submission_documents.BROKEN],
    ids=[row[0] for row in submission_documents.BROKEN],
)
def test_both_refuse_a_broken_submission(
    tmp_path: Path, changes: dict[str, Any], code: str
) -> None:
    """Refuse in both what breaks a rule of one member, and leave the rest to the reader."""
    document = stated(**changes)
    assert _decided(tmp_path, document) == 2
    assert Draft202012Validator(SUBMISSION).is_valid(document) == (code in BEYOND)


@pytest.mark.parametrize(
    "changes",
    [row[1] for row in UNSOUND_SUBMISSIONS],
    ids=[row[0] for row in UNSOUND_SUBMISSIONS],
)
def test_both_refuse_members_that_disagree(tmp_path: Path, changes: dict[str, Any]) -> None:
    """Refuse an envelope or a replay whose members do not belong together."""
    document = stated(**changes)
    assert _decided(tmp_path, document) == 2
    assert not Draft202012Validator(SUBMISSION).is_valid(document)


@pytest.mark.parametrize(
    "changes",
    [row[1] for row in UNLISTED if not row[3]],
    ids=[row[0] for row in UNLISTED if not row[3]],
)
def test_only_the_reader_compares_digests_and_roles(
    tmp_path: Path, changes: dict[str, Any]
) -> None:
    """Leave to the reader whether the listed artefacts are the ones that are cited."""
    document = stated(**changes)
    assert _decided(tmp_path, document) == 2
    assert Draft202012Validator(SUBMISSION).is_valid(document)


def test_the_schema_counts_the_scorers(tmp_path: Path) -> None:
    """Take the used, the frozen and the recorded scorer, of which the reader knows the last."""
    three = artefacts(("scorer", "another scorer"), ("scorer", "a third scorer"))
    document = stated(scorer_sha256=digest("another scorer"), artifacts=three)
    assert Draft202012Validator(SUBMISSION).is_valid(document)
    judged = encode(
        node(
            "evaluation_ref",
            result_sha256=SOUND["artifacts"][0]["sha256"],
            scorer_sha256=digest("a third scorer"),
        )
    )
    assert _decided(tmp_path, document) == 2
    assert _decided(tmp_path, document, judged__json=judged) == 5
    document["artifacts"].append(artefacts(("scorer", "a fourth scorer"))[-1])
    assert not Draft202012Validator(SUBMISSION).is_valid(document)
    assert _decided(tmp_path, document, judged__json=judged) == 2


def test_only_the_reader_adds_up_the_targets(tmp_path: Path) -> None:
    """Refuse one target too many in the reader when no single count is too large."""
    document = stated(procedure__openings__missing=1_000_000 - 8)
    assert Draft202012Validator(SUBMISSION).is_valid(document)
    assert _decided(tmp_path, document) == 2
    document = stated(procedure__openings__missing=1_000_001)
    assert not Draft202012Validator(SUBMISSION).is_valid(document)
    assert _decided(tmp_path, document) == 2


@pytest.mark.parametrize("name", BAD_NAMES.values(), ids=BAD_NAMES)
def test_the_schemas_refuse_the_same_file_names(name: str) -> None:
    """Refuse a name that leads elsewhere at every place of both documents."""
    for changes in at_every_place(name):
        assert not Draft202012Validator(SUBMISSION).is_valid(stated(**changes))
    document = {**outcome_documents.SOUND, "owner_decision": name}
    assert not Draft202012Validator(OUTCOME).is_valid(document)


@pytest.mark.parametrize("changes", [{}, *OTHER_OUTCOMES])
def test_both_accept_an_outcome(tmp_path: Path, changes: dict[str, Any]) -> None:
    """Check what the schema accepts; an unknown word is a finding and no fault of the form."""
    document = {**outcome_documents.SOUND, **changes}
    assert Draft202012Validator(OUTCOME).is_valid(document)
    assert _checked(tmp_path, document) in (0, 5)


@pytest.mark.parametrize(
    "changes",
    [row[1] for row in outcome_documents.BROKEN],
    ids=[row[0] for row in outcome_documents.BROKEN],
)
def test_both_refuse_a_broken_outcome(tmp_path: Path, changes: dict[str, Any]) -> None:
    """Refuse in both what no outcome may say."""
    document = {**outcome_documents.SOUND, **changes}
    assert _checked(tmp_path, document) == 2
    assert not Draft202012Validator(OUTCOME).is_valid(document)


def test_both_close_every_object(tmp_path: Path) -> None:
    """Refuse each document without any one of its members, or with one more, at every depth."""
    replay = {"submitted_as": "replay", **REPLAYED}
    for schema, sound, decide in (
        (SUBMISSION, SOUND, _decided),
        (SUBMISSION, stated(repairs=REPAIRS, **replay), _decided),
        (OUTCOME, outcome_documents.SOUND, _checked),
    ):
        validator = Draft202012Validator(schema)
        for path in _members(sound):
            for further in (False, True):
                document = json.loads(json.dumps(sound))
                place = document
                for part in path[:-1]:
                    place = place[part]
                if further:
                    place["further"] = None
                else:
                    del place[path[-1]]
                assert not validator.is_valid(document), path
                assert decide(tmp_path, document) == 2, path


@pytest.mark.parametrize(
    ("schema", "sound", "known", "decide"),
    [
        (SUBMISSION, SOUND, {}, _decided_again),
        (
            SUBMISSION,
            stated(submitted_as="replay", repairs=REPAIRS, **REPLAYED),
            SOUND,
            _decided_again,
        ),
        (SUBMISSION, UNISSUED, SOUND, _decided_again),
        (OUTCOME, outcome_documents.SOUND, {}, _checked),
    ],
    ids=["a submission", "a repaired replay", "no envelope", "an outcome"],
)
def test_both_agree_at_every_place(
    tmp_path: Path, schema: dict[str, Any], sound: Any, known: Any, decide: Any
) -> None:
    """Put a value of every form at every place, and ask the schema and the reader.

    Places that differ only in their position in a list are tried once. Of a further sound document
    those are tried that the first one lacks, and those that a rule between members can reach.
    """
    assert _decided(tmp_path, SOUND) == 0
    validator = Draft202012Validator(schema)
    tried = {_kind(known, path) for path in _places(known) if len(path) > 1}
    tried = {place for place in tried if place[0][0] not in ("envelope", "procedure")}
    accepted = 0
    for path in _places(sound):
        if _kind(sound, path) in tried and path[-1] != "signed":
            continue
        tried.add(_kind(sound, path))
        for value in VALUES:
            document = json.loads(json.dumps(sound))
            place = document
            for part in path[:-1]:
                place = place[part]
            place[path[-1]] = value
            valid, code = validator.is_valid(document), decide(tmp_path, document)
            accepted += valid
            if valid and code == 2:
                report = json.loads((tmp_path / "report.json").read_text(encoding="utf-8"))
                assert any(words in report["detail"] for words in READER_ALONE), (path, value)
            assert valid or code == 2, (path, value)
    assert accepted


def _places(value: Any, path: tuple[Any, ...] = ()) -> list[tuple[Any, ...]]:
    """Return the path of every member and of every item in a document."""
    inner = value.items() if isinstance(value, dict) else enumerate(value)
    return [
        found
        for name, one in inner
        for found in (
            (*path, name),
            *(_places(one, (*path, name)) if isinstance(one, dict | list) else ()),
        )
    ]


def _kind(document: Any, path: tuple[Any, ...]) -> tuple[tuple[Any, ...], type]:
    """Return a place without its position in a list, and the type of what stands there."""
    for part in path:
        document = document[part]
    return tuple("" if isinstance(part, int) else part for part in path), type(document)


@pytest.mark.parametrize("document", [None, True, 1, "text", [], [SOUND]])
def test_both_refuse_what_is_no_object(tmp_path: Path, document: Any) -> None:
    """Refuse every other JSON value in place of a whole document."""
    for schema, decide in ((SUBMISSION, _decided), (OUTCOME, _checked)):
        assert not Draft202012Validator(schema).is_valid(document)
        assert decide(tmp_path, document) == 2


def _members(value: Any, path: tuple[Any, ...] = ()) -> list[tuple[Any, ...]]:
    """Return the path of every member of every object in a document."""
    if isinstance(value, dict):
        own = [(*path, name) for name in value]
        return own + [found for name in value for found in _members(value[name], (*path, name))]
    if isinstance(value, list):
        return [found for at, one in enumerate(value) for found in _members(one, (*path, at))]
    return []
