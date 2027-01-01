# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2027 Miroslav Šotek. All rights reserved.
# © Code 2020–2027 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-ADMISSION — tests of the refusal of planted files
"""Hold a submission against the sealed sets of planted challenges.

``planted_challenge_set.json`` is a set as Probantia Experiments seals it. That repository
keeps the same file and holds its own reader against it. The first of its made-up files has the
bytes of the scores of the sound submission.
"""

from __future__ import annotations

import io
import json
from copy import deepcopy
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from probantia_admission import __version__, receipts, submission
from probantia_admission.gates import Refusal, decide
from probantia_admission.payload import AdmissionReceipt, RecordError
from probantia_admission.receipts import admit, verify_receipt
from probantia_admission.record import ArtifactIdentity, Node, load_record
from probantia_admission.submission import load_submission
from record_documents import digest
from submission_documents import SCORES, SOUND, artefacts, of_bytes, stated, write

AT = "2026-12-27T09:00:00Z"
OUTSIDE = Path(__file__).resolve().with_name("planted_challenge_set.json")
SEALED: dict[str, Any] = json.loads(OUTSIDE.read_bytes())
#: What the package that sealed the set printed as its digest.
SEALED_SHA256 = "7dfc57b4c8bd9698675362b6954504a00f1107d72425dc4a37eb26ce65a42e9e"
ADMITTER = ArtifactIdentity("probantia-admission", __version__, "a" * 40, "role-ad1")


def planted(path: Path, *cases: str) -> Path:
    """Store a set with the given files and none of the sealed one."""
    path.write_text(json.dumps({**SEALED, "cases": sorted(cases)}), encoding="utf-8")
    return path


def decided(path: Path, *sets: Path) -> tuple[int, dict[str, Any]]:
    """Decide at the command; return the exit code and the report."""
    stream = io.StringIO()
    code = submission.main(["decide", str(path), AT, *map(str, sets)], output=stream)
    return code, json.loads(stream.getvalue())


def ran(*arguments: str | Path) -> tuple[int, dict[str, Any]]:
    """Run the receipt command; return the exit code and the report."""
    stream = io.StringIO()
    code = receipts.main([*map(str, arguments)], output=stream)
    return code, json.loads(stream.getvalue())


def test_a_planted_file_is_no_evidence(tmp_path: Path) -> None:
    """Refuse the sound submission as soon as its scores are a file of a sealed challenge."""
    path = write(tmp_path, SOUND)
    assert decided(path)[0] == 0
    code, report = decided(path, OUTSIDE)
    scores = of_bytes(SCORES)
    assert scores in SEALED["cases"]
    assert (code, report["admission_status"], report["eligibility"]) == (5, "refused", None)
    assert report["refusals"] == [
        {
            "ground": "attempt_identity_mismatch",
            "affected": [{"name": "scores", "sha256": scores}],
        }
    ]
    assert report["planted_sha256s"] == [scores]
    assert report["planted_sets"] == [{"sha256": SEALED_SHA256, "cases": 10}]


def test_a_report_says_against_which_sets_it_was_held(tmp_path: Path) -> None:
    """Admit when no file is planted, name every set in one order, and none when there was none."""
    path = write(tmp_path, SOUND)
    sets = [planted(tmp_path / f"{name}.json", digest(name)) for name in ("one", "two", "three")]
    code, report = decided(path, *sets)
    assert (code, report["planted_sha256s"]) == (0, [])
    assert [one["cases"] for one in report["planted_sets"]] == [1, 1, 1]
    named = [one["sha256"] for one in report["planted_sets"]]
    assert named == sorted(named)
    assert decided(path, *reversed(sets)) == (code, report)
    without = decided(path)[1]
    assert (without["planted_sets"], without["planted_sha256s"]) == ([], [])
    assert {**report, "planted_sets": []} == without


@pytest.mark.parametrize("role", ["evidence", "approval", "envelope", "counts", "scorer"])
def test_a_planted_file_is_refused_in_every_role(tmp_path: Path, role: str) -> None:
    """Look at everything that the submission rests on, not only at its evidence."""
    [sha256, *_] = [one["sha256"] for one in SOUND["artifacts"] if one["role"] == role]
    code, report = decided(write(tmp_path, SOUND), planted(tmp_path / "set.json", sha256))
    assert (code, report["planted_sha256s"]) == (5, [sha256])
    assert "attempt_identity_mismatch" in [one["ground"] for one in report["refusals"]]


def test_other_bytes_do_not_hide_a_planted_file(tmp_path: Path) -> None:
    """Compare the bytes that were read too, and name the artefact as the submission does."""
    path = write(tmp_path, SOUND)
    name = next(one["file"] for one in SOUND["artifacts"] if one["name"] == "scores")
    (tmp_path / name).write_bytes(b"target,score\n0,\n1,0.5\n")
    lost = of_bytes((tmp_path / name).read_bytes())
    assert lost in SEALED["cases"]
    report = decided(path, planted(tmp_path / "set.json", lost))[1]
    assert report["planted_sha256s"] == [of_bytes(SCORES)]
    assert [one["ground"] for one in report["refusals"]] == [
        "custody_digest_mismatch",
        "attempt_identity_mismatch",
    ]


def test_every_set_counts(tmp_path: Path) -> None:
    """Name the planted files of all sets, because each of them is refused by one set alone."""
    cited = sorted(one["sha256"] for one in SOUND["artifacts"])
    sets = [planted(tmp_path / f"{number}.json", one) for number, one in enumerate(cited)]
    code, report = decided(write(tmp_path, SOUND), *sets)
    assert len(report["planted_sets"]) == len(cited) > 2
    assert (code, report["planted_sha256s"]) == (5, cited)


def test_a_file_that_somebody_vouches_for_can_be_planted(tmp_path: Path) -> None:
    """Need no bytes: the digest that the submission cites is enough."""
    [trace] = [one["sha256"] for one in SOUND["artifacts"] if one["name"] == "trace"]
    code, report = decided(write(tmp_path, SOUND), planted(tmp_path / "set.json", trace))
    assert (code, report["planted_sha256s"]) == (5, [trace])


def test_the_function_decides_like_the_command(tmp_path: Path) -> None:
    """Give the facts to a caller, who may also state planted files without any set."""
    path = write(tmp_path, SOUND)
    loaded = load_submission(path, AT, [OUTSIDE])
    [held] = loaded.planted_sets
    assert (held.sha256, held.cases) == (SEALED_SHA256, tuple(SEALED["cases"]))
    refused = Refusal("attempt_identity_mismatch", (of_bytes(SCORES),))
    assert decide(loaded.submission) == refused
    alone = load_submission(path, AT)
    assert (alone.planted_sets, alone.submission.planted_sha256s) == ((), frozenset())
    assert decide(replace(alone.submission, planted_sha256s=frozenset(SEALED["cases"]))) == refused
    with pytest.raises(RecordError) as caught:
        replace(alone.submission, planted_sha256s=frozenset({"scores"}))
    assert (caught.value.code, "planted_sha256s" in caught.value.detail) == ("invalid_value", True)


@pytest.mark.parametrize(
    ("changes", "code", "place"),
    [
        ({"schema_id": "example.set.v1"}, "wrong_schema", "set.schema_id"),
        ({"cases": []}, "empty_set", "set.cases"),
        ({"cases": [SEALED["cases"][0]] * 2}, "duplicate_member", "set.cases"),
        ({"cases": ["scores"]}, "invalid_value", "set.cases[0]"),
        ({"cases": "scores"}, "wrong_type", "set.cases"),
        ({"cases": None}, "missing_field", "set lacks cases"),
    ],
    ids=["schema", "no file", "twice", "no digest", "no list", "no member"],
)
def test_a_set_that_names_no_files_is_refused(
    tmp_path: Path, changes: dict[str, Any], code: str, place: str
) -> None:
    """Decide nothing on a set that cannot be read, because a planted file could be missed."""
    document = {**SEALED, **changes}
    if document["cases"] is None:
        del document["cases"]
    broken = tmp_path / "set.json"
    broken.write_text(json.dumps(document), encoding="utf-8")
    exit_code, report = decided(write(tmp_path, SOUND), OUTSIDE, broken)
    assert (exit_code, report["status"], report["code"]) == (2, "refused", code)
    assert report["file"] == "SET 2"
    assert report["detail"].startswith(place)


def test_a_set_is_a_file_of_its_own(tmp_path: Path) -> None:
    """Refuse one set twice, whatever its layout is, and name a set that is not there."""
    path = write(tmp_path, SOUND)
    again = tmp_path / "again.json"
    again.write_text(json.dumps(SEALED, indent=2), encoding="utf-8")
    code, report = decided(path, OUTSIDE, again)
    assert (code, report["code"], report["file"]) == (2, "duplicate_occurrence", "SET 2")
    code, report = decided(path, tmp_path / "missing.json")
    assert (code, report["status"], report["file"]) == (3, "unavailable", "SET 1")
    with pytest.raises(RecordError, match="SET 2: the set is given twice"):
        load_submission(path, AT, [OUTSIDE, again])


def test_what_the_set_says_besides_is_not_judged_here(tmp_path: Path) -> None:
    """Read the files of a set whose rule another edition states; more refusals are the safe side."""
    later = deepcopy(SEALED)
    later["rule"], later["note"] = {"alpha": 1}, "A later edition."
    path = tmp_path / "set.json"
    path.write_text(json.dumps(later), encoding="utf-8")
    code, report = decided(write(tmp_path, SOUND), path)
    assert (code, report["planted_sha256s"]) == (5, [of_bytes(SCORES)])
    assert report["planted_sets"][0]["sha256"] != SEALED_SHA256


def test_a_receipt_holds_the_sets_that_it_rests_on(tmp_path: Path) -> None:
    """Store one decision for each group of sets, and verify it only with the same ones."""
    folder, store, policy = tmp_path / "submission", tmp_path / "store", tmp_path / "policy.txt"
    folder.mkdir()
    store.mkdir()
    policy.write_bytes(b"The policy of the tests.\n")
    path = write(folder, SOUND)
    before = admit(path, AT, policy, store, ADMITTER)
    after = admit(path, AT, policy, store, ADMITTER, [OUTSIDE])
    assert (before.receipt.admission_status, after.receipt.admission_status) == (
        "admitted",
        "refused",
    )
    assert before.context_sha256 != after.context_sha256
    assert set(after.receipt.verified_digests) - set(before.receipt.verified_digests) == {
        SEALED_SHA256
    }
    assert after.receipt.affected_sha256s == (of_bytes(SCORES),)
    kept = store / f"{after.context_sha256}.receipt.json"
    record = load_record(kept)
    assert isinstance(record, Node) and isinstance(record.payload, AdmissionReceipt)
    assert record.payload == after.receipt
    assert verify_receipt(kept, path, policy, [OUTSIDE]).receipt == after.receipt
    with pytest.raises(RecordError, match="receipt_mismatch"):
        verify_receipt(kept, path, policy)
    assert ran("verify", kept, path, policy, OUTSIDE)[0] == 0
    code, report = ran("verify", kept, path, policy)
    assert (code, report["code"], report["file"]) == (2, "receipt_mismatch", "RECEIPT")
    delivery = ("write", path, AT, policy, store, "role-ad1", "a" * 40)
    assert ran(*delivery, OUTSIDE)[1]["status"] == "found"
    assert ran(*delivery)[1]["context_sha256"] == before.context_sha256
    code, report = ran(*delivery, tmp_path / "missing.json")
    assert (code, report["file"]) == (3, "SET 1")


def test_a_planted_file_can_stand_beside_other_faults(tmp_path: Path) -> None:
    """Let the first gate decide and name the planted file all the same."""
    document = stated(requested_use__audience="public", artifacts=artefacts())
    code, report = decided(write(tmp_path, document), OUTSIDE)
    assert code == 5
    assert [one["ground"] for one in report["refusals"]] == [
        "attempt_identity_mismatch",
        "use_not_covered_by_rights",
    ]
