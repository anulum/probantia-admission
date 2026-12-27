# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-ADMISSION — tests of the outcome command
"""Check outcome documents that lie in a folder as real files, in process and as installed."""

from __future__ import annotations

import hashlib
import io
import json
import os
import subprocess
import sys
from copy import deepcopy
from itertools import permutations
from pathlib import Path
from typing import Any

import pytest

import probantia_admission
from outcome_documents import BROKEN, SOUND
from probantia_admission import outcome
from probantia_admission.outcome import main
from record_documents import PAYLOADS, digest, encode, identity, node, sha256

VERDICT = node("verdict_ref")
OWNER = "role-ow1"
PROPOSAL = digest("proposal")
ALTERED = {**PAYLOADS["verdict_ref"], "verdict": "SUPPORTED"}
#: Each diagnostic with one change that causes it and the member that it names, in agreed order.
FAULTS: dict[str, tuple[dict[str, Any], str]] = {
    "domain_verdict_altered": ({"domain_verdict": ALTERED}, "domain_verdict"),
    "domain_update_authority": ({"owner_update": "accepted_by_owner"}, "owner_update"),
    "refusal_ground_not_closed": ({"ground": "The rights are missing."}, "ground"),
}
ARRANGEMENTS = [order for size in range(4) for order in permutations(FAULTS, size)]


def decision(answer: str, author: str = OWNER, proposal: str = PROPOSAL) -> bytes:
    """Return the record of an answer about a model update, written in some role."""
    record = node("decision", decision=answer, owner_role_id=OWNER, proposal_sha256=proposal)
    record["artifact_identity"] = {**identity(), "author_role_id": author}
    return encode(record)


def run(
    folder: Path, document: object, verdict: object = VERDICT, **files: bytes
) -> tuple[int, dict[str, Any]]:
    """Store the documents, check them in process and return exit code and report."""
    (folder / "outcome.json").write_bytes(encode(document))
    (folder / "verdict.json").write_bytes(encode(verdict))
    for name, data in files.items():
        (folder / f"{name}.json").write_bytes(data)
    stream = io.StringIO()
    code = main(
        ["check", str(folder / "outcome.json"), str(folder / "verdict.json")], output=stream
    )
    return code, json.loads(stream.getvalue())


def test_a_sound_outcome_is_reported_with_both_digests(tmp_path: Path) -> None:
    """Exit zero without a diagnostic and name the bytes that were compared."""
    assert run(tmp_path, SOUND) == (
        0,
        {
            "status": "sound",
            "full_byte_sha256": sha256(SOUND),
            "verdict_sha256": sha256(VERDICT),
            "verdict_author_role_id": identity()["author_role_id"],
            "owner_decision": None,
            "diagnostics": [],
        },
    )


@pytest.mark.parametrize("arrangement", ARRANGEMENTS, ids="-".join)
def test_every_arrangement_of_the_faults_gives_one_report(
    tmp_path: Path, arrangement: tuple[str, ...]
) -> None:
    """Break them with the changed members first in the document, in every order of the changes."""
    document = deepcopy(SOUND)
    for code in arrangement:
        change = FAULTS[code][0]
        document = {**change, **{key: document[key] for key in document if key not in change}}
    exit_code, report = run(tmp_path, document)
    assert report["diagnostics"] == [
        {"code": code, "field": FAULTS[code][1]} for code in FAULTS if code in arrangement
    ]
    assert (exit_code, report["status"]) == ((5, "malformed") if arrangement else (0, "sound"))


ANSWERS: list[tuple[str, str, str | None, str, bool]] = [
    ("the owner accepts", "accepted_by_owner", "accepted", OWNER, True),
    ("the owner rejects", "rejected_by_owner", "rejected", OWNER, True),
    ("an acceptance without a decision", "accepted_by_owner", None, OWNER, False),
    ("a rejection without a decision", "rejected_by_owner", None, OWNER, False),
    ("an acceptance written by somebody else", "accepted_by_owner", "accepted", "role-au1", False),
    ("an acceptance over a rejection", "accepted_by_owner", "rejected", OWNER, False),
    ("a rejection over an acceptance", "rejected_by_owner", "accepted", OWNER, False),
    ("an acceptance over a delay", "accepted_by_owner", "deferred", OWNER, False),
    ("a proposal", "proposal_pending_owner_decision", None, OWNER, True),
    ("a proposal with a decision", "proposal_pending_owner_decision", "accepted", OWNER, False),
    ("no update with a decision", "none", "accepted", OWNER, False),
    ("an unknown word", "promoted", None, OWNER, False),
    ("an unknown word with a decision", "promoted", "accepted", OWNER, False),
]


@pytest.mark.parametrize(
    ("update", "answer", "author", "sound"),
    [row[1:] for row in ANSWERS],
    ids=[row[0] for row in ANSWERS],
)
def test_only_the_record_of_the_owner_gives_an_answer(
    tmp_path: Path, update: str, answer: str | None, author: str, sound: bool
) -> None:
    """Read who answered and what from the record of the decision, never from the outcome."""
    document = {**SOUND, "owner_update": update}
    if update != "none":
        document["proposal_sha256"] = PROPOSAL
    files: dict[str, bytes] = {}
    if answer is not None:
        document["owner_decision"] = "decision.json"
        files["decision"] = decision(answer, author)
    code, report = run(tmp_path, document, **files)
    assert code == (0 if sound else 5)
    assert report["diagnostics"] == (
        [] if sound else [{"code": "domain_update_authority", "field": "owner_update"}]
    )


def test_an_answer_is_about_the_proposal_of_the_outcome(tmp_path: Path) -> None:
    """Refuse the owner's acceptance of another proposal, and report whose record was read."""
    document = {
        **SOUND,
        "owner_update": "accepted_by_owner",
        "proposal_sha256": PROPOSAL,
        "owner_decision": "decision.json",
    }
    code, report = run(tmp_path, document, decision=decision("accepted"))
    assert (code, report["owner_decision"]) == (
        0,
        {
            "record_sha256": hashlib.sha256(decision("accepted")).hexdigest(),
            "author_role_id": OWNER,
            "owner_role_id": OWNER,
            "proposal_sha256": PROPOSAL,
        },
    )
    other = decision("accepted", "role-au1", digest("another proposal"))
    for data in (decision("accepted", proposal=digest("another proposal")), other):
        code, report = run(tmp_path, document, decision=data)
        assert (code, [one["code"] for one in report["diagnostics"]]) == (
            5,
            ["domain_update_authority"],
        )
        assert report["owner_decision"]["proposal_sha256"] == digest("another proposal")
    assert report["owner_decision"]["author_role_id"] == "role-au1"


STATUSES: list[tuple[str, dict[str, Any]]] = [
    ("admitted", {"ground": None}),
    ("pending", {"ground": None, "pending_reason": "awaiting_review"}),
    ("not_submitted", {"ground": None, "submission_sha256": None}),
]


@pytest.mark.parametrize(("status", "changes"), STATUSES, ids=[row[0] for row in STATUSES])
def test_the_other_statuses_are_sound_without_a_ground(
    tmp_path: Path, status: str, changes: dict[str, Any]
) -> None:
    """Accept each with what belongs to it, and report a ground beside it as malformed."""
    document = {**SOUND, "loop_status": status, **changes}
    assert run(tmp_path, document)[0] == 0
    code, report = run(tmp_path, {**document, "ground": "custody_invalid"})
    assert (code, [one["code"] for one in report["diagnostics"]]) == (
        5,
        ["refusal_ground_not_closed"],
    )


@pytest.mark.parametrize(
    ("changes", "code", "place"), [row[1:] for row in BROKEN], ids=[row[0] for row in BROKEN]
)
def test_an_outcome_of_another_form_is_refused(
    tmp_path: Path, changes: dict[str, Any], code: str, place: str
) -> None:
    """Exit 2 with code and place, which is another answer than a diagnostic."""
    exit_code, report = run(tmp_path, {**SOUND, **changes})
    assert (exit_code, report["status"], report["code"]) == (2, "refused", code)
    assert report["file"] == "OUTCOME"
    assert place in report["detail"]


@pytest.mark.parametrize("name", sorted(SOUND))
def test_every_member_is_required(tmp_path: Path, name: str) -> None:
    """Refuse an outcome that leaves one member out."""
    code, report = run(tmp_path, {key: value for key, value in SOUND.items() if key != name})
    assert (code, report["code"], report["file"]) == (2, "missing_field", "OUTCOME")
    assert name in report["detail"]


def test_a_file_that_stops_the_check_is_named(tmp_path: Path) -> None:
    """Name the verdict, the decision or the outcome that is of another kind or is not there."""
    code, report = run(tmp_path, SOUND, verdict=node("hypothesis"))
    assert (code, report["code"], report["file"]) == (2, "endpoint_kind_mismatch", "VERDICT")
    named = {**SOUND, "owner_update": "accepted_by_owner", "owner_decision": "decision.json"}
    code, report = run(tmp_path, named, decision=encode(node("hypothesis")))
    assert (code, report["code"], report["file"]) == (2, "endpoint_kind_mismatch", "decision.json")
    (tmp_path / "decision.json").unlink()
    code, report = run(tmp_path, named)
    assert (code, report["status"], report["file"]) == (3, "unavailable", "decision.json")
    stream = io.StringIO()
    assert main(["check", str(tmp_path / "none.json"), "verdict.json"], output=stream) == 3
    assert json.loads(stream.getvalue())["file"] == "OUTCOME"


USAGE = """usage: probantia-admission outcome check OUTCOME VERDICT
VERDICT is the record of the domain's own verdict.
Exit 0 sound, 5 malformed, 2 no valid outcome, 3 unavailable file, 4 invalid invocation.
"""


def test_usage_and_invalid_invocations() -> None:
    """Print the usage for help alone or after the word, and refuse anything else with exit 4."""
    for arguments in (["--help"], ["-h"], ["check", "--help"], ["check", "-h"]):
        stream = io.StringIO()
        assert main(arguments, output=stream) == 0
        assert stream.getvalue() == USAGE
    for arguments in ([], ["check"], ["check", "one"], ["verify", "one", "two"], ["check", *"abc"]):
        stream = io.StringIO()
        assert main(arguments, output=stream) == 4
        assert json.loads(stream.getvalue()) == {
            "code": "invalid_arguments",
            "status": "invalid_invocation",
        }


#: What the installed command does.
PROCESS = "import sys; from probantia_admission.command import run; sys.exit(run())"


def test_the_installed_command_checks(tmp_path: Path) -> None:
    """Report an altered verdict in a process of its own through the project's command."""
    run(tmp_path, {**SOUND, "domain_verdict": ALTERED})
    paths = [str(tmp_path / "outcome.json"), str(tmp_path / "verdict.json")]
    result = subprocess.run(
        [sys.executable, "-c", PROCESS, "outcome", "check", *paths],
        env={**os.environ, "PYTHONPATH": str(Path(outcome.__file__).parents[1])},
        capture_output=True,
        text=True,
        timeout=300,
        check=False,
    )
    assert (result.returncode, result.stderr) == (5, "")
    assert json.loads(result.stdout)["diagnostics"] == [
        {"code": "domain_verdict_altered", "field": "domain_verdict"}
    ]


def test_the_main_function_takes_the_arguments_and_the_output_of_its_process() -> None:
    """Call it in a real process without an argument, as the entry point of a console script does."""
    called = subprocess.run(
        [
            sys.executable,
            "-c",
            "import probantia_admission.outcome as m; raise SystemExit(m.main())",
            "-h",
        ],
        env={**os.environ, "PYTHONPATH": str(Path(probantia_admission.__file__).parents[1])},
        capture_output=True,
        text=True,
        check=False,
    )
    assert (called.returncode, called.stderr) == (0, "")
    assert called.stdout.startswith("usage: ")
