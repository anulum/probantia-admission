# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2027 Miroslav Šotek. All rights reserved.
# © Code 2020–2027 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-ADMISSION — tests of the receipts
"""Store one receipt for each decision, find it again and notice every other content of the store."""

from __future__ import annotations

import io
import json
import os
import shutil
import subprocess
import sys
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

import probantia_admission
from probantia_admission import submission
from probantia_admission.payload import ANCHOR_TIERS, AdmissionReceipt, RecordError
from probantia_admission.receipts import admit, main, verify_receipt
from probantia_admission.record import ArtifactIdentity, Edge, Node, load_record, verify_edge
from record_documents import digest, encode, identity, node
from submission_documents import (
    APPROVAL,
    BETA,
    COUNTS,
    ENVELOPE,
    FILES,
    GAMMA,
    NO_ENVELOPE,
    REPAIRS,
    SCORER,
    SCORES,
    SOUND,
    TRACE,
    artefacts,
    attempt,
    disposition,
    grant,
    of_bytes,
    stated,
    write,
)

AT, LATER = "2026-12-27T09:00:00Z", "2026-12-28T17:30:00Z"
ROLE, COMMIT = "role-ad1", "a" * 40
POLICY = b"The policy of the tests.\n"
ENDINGS = (".judges.json", ".receipt.json", ".receipt.json.sha256", ".receipt.md")


class Desk:
    """A submission in one folder, a trust policy, and a store beside them."""

    def __init__(self, folder: Path, document: object = SOUND, **files: bytes) -> None:
        self.folder, self.store = folder / "submission", folder / "store"
        for made in (self.folder, self.store):
            made.mkdir(exist_ok=True)
        self.policy = folder / "policy.txt"
        self.policy.write_bytes(POLICY)
        self.path = write(self.folder, document, **files)

    def arguments(self, at: str = AT, role: str = ROLE, commit: str = COMMIT) -> list[str]:
        """Return the arguments that deliver the submission."""
        return ["write", str(self.path), at, str(self.policy), str(self.store), role, commit]

    def deliver(self, **changes: str) -> tuple[int, dict[str, Any]]:
        """Deliver the submission in process; return the exit code and the report."""
        return run(self.arguments(**changes))

    def verify(self, context: str) -> tuple[int, dict[str, Any]]:
        """Verify the receipt of a context against the submission."""
        receipt = self.store / f"{context}.receipt.json"
        return run(["verify", str(receipt), str(self.path), str(self.policy)])

    def kept(self) -> dict[str, bytes]:
        """Return every file of the store with its content."""
        return {one.name: one.read_bytes() for one in sorted(self.store.iterdir())}

    def receipts(self) -> list[str]:
        """Return the names of the receipts."""
        return [name for name in self.kept() if name.endswith(".receipt.json")]


def run(arguments: list[str]) -> tuple[int, dict[str, Any]]:
    """Run the command in process; return the exit code and the parsed report."""
    stream = io.StringIO()
    code = main(arguments, output=stream)
    return code, json.loads(stream.getvalue())


def read(path: Path) -> tuple[Node, AdmissionReceipt]:
    """Return the receipt at a path."""
    record = load_record(path)
    assert isinstance(record, Node)
    assert isinstance(record.payload, AdmissionReceipt)
    return record, record.payload


def edge(path: Path) -> Edge:
    """Return the edge at a path."""
    record = load_record(path)
    assert isinstance(record, Edge)
    return record


def test_an_admission_is_stored_with_everything_that_was_read(tmp_path: Path) -> None:
    """Keep the submission, the time, the policy, both lists of digests and the ceiling."""
    desk = Desk(tmp_path)
    code, report = desk.deliver()
    context = report["context_sha256"]
    path = desk.store / f"{context}.receipt.json"
    assert (code, report) == (
        0,
        {
            "status": "stored",
            "admission_status": "admitted",
            "ground": None,
            "decided_utc": AT,
            "context_sha256": context,
            "receipt_sha256": of_bytes(path.read_bytes()),
        },
    )
    record, receipt = read(path)
    assert record.artifact_identity == ArtifactIdentity(
        "probantia-admission", probantia_admission.__version__, COMMIT, ROLE
    )
    records = [FILES[name] for name in ("judged.json", *SOUND["grants"])]
    computed = [SCORES, APPROVAL, ENVELOPE, COUNTS, *records]
    decided = io.StringIO()
    assert submission.main(["decide", str(desk.path), AT], output=decided) == 0
    assert receipt.submission_sha256 == json.loads(decided.getvalue())["submission_sha256"]
    assert receipt.verified_digests == tuple(sorted(map(of_bytes, computed)))
    assert [
        (one.sha256, one.attesting_role_id, one.signed) for one in receipt.attested_digests
    ] == [(TRACE, BETA, True), (SCORER, GAMMA, True)]
    assert receipt.trust_policy_sha256 == of_bytes(POLICY)
    assert (receipt.decided_utc, receipt.outward_verifiable) == (AT, True)
    assert receipt.ceiling is not None
    assert (receipt.ceiling.reference, receipt.ceiling.strength) == (
        "physical",
        "prospective_confirmed",
    )


def test_a_refusal_is_stored_with_its_first_ground(tmp_path: Path) -> None:
    """Exit 5 and keep the ground of the gate that comes first, with what it is about."""
    wrong = b"target,score\n1,0.9\n"
    desk = Desk(tmp_path, stated(grants=["grant-trace.json"]), scores__csv=wrong)
    code, report = desk.deliver()
    assert (code, report["status"], report["ground"]) == (5, "stored", "custody_digest_mismatch")
    _, receipt = read(desk.store / f"{report['context_sha256']}.receipt.json")
    assert (receipt.admission_status, receipt.ground) == ("refused", "custody_digest_mismatch")
    assert (receipt.affected_sha256s, receipt.ceiling) == ((of_bytes(SCORES),), None)
    assert of_bytes(SCORES) not in receipt.verified_digests
    assert of_bytes(wrong) not in receipt.verified_digests


@pytest.mark.parametrize(("grants", "kind"), [(SOUND["grants"], "admits"), ([], "refuses")])
def test_four_files_say_the_same(tmp_path: Path, grants: list[str], kind: str) -> None:
    """Write the digest as the usual tool does, and hold the edge against the judged record."""
    desk = Desk(tmp_path, stated(grants=grants))
    _, report = desk.deliver()
    context = report["context_sha256"]
    assert [*desk.kept()] == [context + ending for ending in ENDINGS]
    name = f"{context}.receipt.json"
    written = subprocess.run(["sha256sum", name], cwd=desk.store, capture_output=True, check=True)
    assert desk.kept()[f"{name}.sha256"] == written.stdout
    checked = subprocess.run(
        ["sha256sum", "--check", "--strict", f"{name}.sha256"],
        cwd=desk.store,
        capture_output=True,
        text=True,
        check=False,
    )
    assert (checked.returncode, checked.stdout) == (0, f"{name}: OK\n")
    joined = edge(desk.store / f"{context}.judges.json")
    assert joined.edge_kind == kind
    receipt, _ = read(desk.store / f"{context}.receipt.json")
    verify_edge(joined, receipt, load_record(desk.folder / "judged.json"))
    page = (desk.store / f"{context}.receipt.md").read_text(encoding="utf-8")
    assert report["receipt_sha256"] in page


def test_the_page_for_people_says_what_the_record_says(tmp_path: Path) -> None:
    """Show each member of an admission and of a refusal, and every digest with who vouches."""
    desk = Desk(tmp_path)
    _, admitted = desk.deliver()
    page = (desk.store / f"{admitted['context_sha256']}.receipt.md").read_text(encoding="utf-8")
    for text in (
        "| Decision | admitted |",
        "| Ground | none |",
        "| Ceiling | prospective_confirmed (physical) |",
        f"| As of | {AT} |",
        "| Verifiable from outside | yes |",
        f"| Role | {ROLE} |",
        f"| Program | probantia-admission {probantia_admission.__version__} |",
        f"| Commit | `{COMMIT}` |",
        "## Affected\n\nNone.\n",
        f"- `{of_bytes(SCORES)}`\n",
        f"- `{TRACE}` by {BETA}, signed\n- `{SCORER}` by {GAMMA}, signed\n",
    ):
        assert text in page
    changes: dict[str, Any] = {
        **NO_ENVELOPE,
        "artifacts__1__attestation__signed": False,
        "procedure__anchor_tier": "author_clock",
        "grants": [],
    }
    desk.path = write(desk.folder, stated(**changes))
    _, refused = desk.deliver()
    page = (desk.store / f"{refused['context_sha256']}.receipt.md").read_text(encoding="utf-8")
    for text in (
        "| Decision | refused |",
        "| Ground | `use_not_covered_by_rights` |",
        "| Ceiling | none |",
        "| Verifiable from outside | no |",
        f"## Affected\n\n- `{min(TRACE, of_bytes(SCORES))}`\n",
        f"- `{TRACE}` by {BETA}, not signed\n",
    ):
        assert text in page


def test_the_same_delivery_finds_the_first_receipt(tmp_path: Path) -> None:
    """Return the original to another role, with another commit and on a later day."""
    desk = Desk(tmp_path)
    _, first = desk.deliver()
    before = {one.name: one.stat() for one in desk.store.iterdir()}
    for changes in ({}, {"role": "role-zz9"}, {"commit": "b" * 40}, {"at": LATER}):
        code, report = desk.deliver(**changes)
        assert (code, report) == (0, {**first, "status": "found"})
    after = {one.name: one.stat() for one in desk.store.iterdir()}
    assert {name: (one.st_ino, one.st_mtime_ns) for name, one in after.items()} == {
        name: (one.st_ino, one.st_mtime_ns) for name, one in before.items()
    }


WITHDRAWN = {"withdrawal__json": disposition(TRACE, "withdrawn", "2026-12-20T00:00:00Z")}
OTHERS: list[tuple[str, dict[str, Any], dict[str, bytes], int]] = [
    ("a grant less", {"grants": ["grant-trace.json"]}, {}, 5),
    ("a withdrawal", {"dispositions": ["withdrawal.json"]}, WITHDRAWN, 5),
    ("other bytes of an approval", {}, {"approval__txt": b"Approved, or not.\n"}, 5),
    ("other bytes of the evidence", {}, {"scores__csv": b"target,score\n1,1\n"}, 5),
    ("another audience", {"requested_use__audience": "public"}, {}, 5),
    (
        "a grant of the same use again",
        {},
        {"grant-trace__json": encode(grant(TRACE, purpose="x"))},
        5,
    ),
    ("another record of the attempt", {}, {"judged__json": b""}, 0),
]


@pytest.mark.parametrize(
    ("changes", "files", "code"), [row[1:] for row in OTHERS], ids=[row[0] for row in OTHERS]
)
def test_another_context_is_another_decision(
    tmp_path: Path, changes: dict[str, Any], files: dict[str, bytes], code: int
) -> None:
    """Store a second receipt beside the first when anything that is read has changed."""
    desk = Desk(tmp_path)
    _, first = desk.deliver()
    before = desk.kept()
    if "judged__json" in files:
        other = attempt("run-7", TRACE)
        other["payload"]["terminal_state"] = "stopped"
        files = {"judged__json": encode(other)}
    desk.path = write(desk.folder, stated(**changes), **files)
    found, second = desk.deliver()
    assert (found, second["status"]) == (code, "stored")
    assert second["context_sha256"] != first["context_sha256"]
    assert len(desk.receipts()) == 2
    assert before.items() <= desk.kept().items()


def test_the_context_is_the_digest_of_everything_that_was_read(tmp_path: Path) -> None:
    """Compute the name of a receipt from the files, without the package."""
    withdrawal = disposition(TRACE, "withdrawn", LATER)
    desk = Desk(tmp_path, stated(dispositions=["withdrawal.json"]), withdrawal__json=withdrawal)
    _, report = desk.deliver()
    _, receipt = read(desk.store / f"{report['context_sha256']}.receipt.json")
    cited = [of_bytes(one) for one in (SCORES, APPROVAL, ENVELOPE, COUNTS)]
    grants = sorted(of_bytes(FILES[name]) for name in SOUND["grants"])
    context = {
        "artifacts": sorted([[one, one] for one in cited] + [[TRACE, None], [SCORER, None]]),
        "dispositions": [{"sha256": of_bytes(withdrawal), "in_effect": False}],
        "grants": [{"sha256": one, "in_effect": True} for one in grants],
        "repairs": None,
        "rules": "evidence-admission-contract.v1.0",
        "subject_sha256": of_bytes(FILES["judged.json"]),
        "submission_sha256": receipt.submission_sha256,
        "trust_policy_sha256": of_bytes(POLICY),
    }
    assert report["context_sha256"] == of_bytes(encode(context))
    read_here = {*cited, *grants, of_bytes(withdrawal), of_bytes(FILES["judged.json"])}
    assert set(receipt.verified_digests) == read_here


@pytest.mark.parametrize("grants", [SOUND["grants"], []], ids=["admitted", "refused"])
@pytest.mark.parametrize("tier", ANCHOR_TIERS)
def test_only_an_independent_anchor_is_verifiable_from_outside(
    tmp_path: Path, tier: str, grants: list[str]
) -> None:
    """Say so for every anchor alike, whether the submission is admitted or refused."""
    desk = Desk(tmp_path, stated(procedure__anchor_tier=tier, grants=grants))
    _, report = desk.deliver()
    _, receipt = read(desk.store / f"{report['context_sha256']}.receipt.json")
    assert receipt.admission_status == ("admitted" if grants else "refused")
    assert receipt.outward_verifiable == (tier == "external_independent")


def test_what_was_computed_here_needs_nobody_who_vouches(tmp_path: Path) -> None:
    """List a digest once, as computed, when somebody vouches for a record that is read here."""
    judged = of_bytes(FILES["judged.json"])
    trace = SOUND["artifacts"][1]
    vouched = {**trace, "name": "judged-record"}
    document = stated(
        artifacts=[*SOUND["artifacts"], {**vouched, "sha256": judged}],
        grants=[*SOUND["grants"], "grant-judged.json"],
    )
    files = {"grant-judged__json": encode(grant(judged))}
    desk = Desk(tmp_path, document, **files)
    code, report = desk.deliver()
    _, receipt = read(desk.store / f"{report['context_sha256']}.receipt.json")
    assert (code, report["status"]) == (0, "stored")
    assert judged in receipt.verified_digests
    assert [one.sha256 for one in receipt.attested_digests] == [TRACE, SCORER]


def test_every_cited_digest_is_in_the_receipt(tmp_path: Path) -> None:
    """List what the submission cites in any role as computed here or as attested by others."""
    replay = {"record_sha256": digest("replay"), "agreed": True}
    document = stated(replay=replay, artifacts=artefacts(("replay", "replay")))
    desk = Desk(tmp_path, document)
    _, report = desk.deliver()
    _, receipt = read(desk.store / f"{report['context_sha256']}.receipt.json")
    attested = {one.sha256: one.attesting_role_id for one in receipt.attested_digests}
    assert attested == {TRACE: BETA, SCORER: GAMMA, digest("replay"): GAMMA}
    cited = {
        document["envelope"]["sha256"],
        document["cohort"]["record_sha256"],
        document["scorer_sha256"],
        document["frozen_scorer_sha256"],
        document["replay"]["record_sha256"],
        *(one["sha256"] for one in document["artifacts"]),
    }
    assert cited <= {*receipt.verified_digests, *attested}


def test_a_digest_that_is_not_listed_leaves_no_receipt(tmp_path: Path) -> None:
    """Exit 2 before anything is decided, since the receipt could not list the scorer."""
    desk = Desk(tmp_path, stated(artifacts=artefacts(without=("scorer",))))
    code, report = desk.deliver()
    assert (code, report["code"], report["file"]) == (2, "field_state_mismatch", "SUBMISSION")
    assert report["detail"] == f"submission.artifacts does not list scorer {SCORER}"
    assert desk.kept() == {}


def test_a_judged_record_of_another_attempt_is_refused_with_a_receipt(tmp_path: Path) -> None:
    """Keep the refusal, whose affected digest is the record that the edge refuses."""
    judged = encode(attempt("run-6", TRACE))
    desk = Desk(tmp_path, SOUND, judged__json=judged)
    code, report = desk.deliver()
    assert (code, report["status"], report["ground"]) == (5, "stored", "attempt_identity_mismatch")
    record, receipt = read(desk.store / f"{report['context_sha256']}.receipt.json")
    assert receipt.affected_sha256s == (of_bytes(judged),)
    joined = edge(desk.store / f"{report['context_sha256']}.judges.json")
    assert joined.edge_kind == "refuses"
    verify_edge(joined, record, load_record(desk.folder / "judged.json"))
    assert desk.verify(report["context_sha256"])[0] == 0


def test_a_signed_statement_that_fails_is_refused_with_a_receipt(tmp_path: Path) -> None:
    """Keep the ground of the second gate, and admit what nobody could check."""
    desk = Desk(tmp_path, stated(artifacts__1__signed_statement="invalid"))
    code, refused = desk.deliver()
    assert (code, refused["ground"]) == (5, "custody_invalid")
    _, receipt = read(desk.store / f"{refused['context_sha256']}.receipt.json")
    assert receipt.affected_sha256s == (TRACE,)
    desk.path = write(desk.folder, stated(artifacts__1__signed_statement="unchecked"))
    code, admitted = desk.deliver()
    assert (code, admitted["admission_status"]) == (0, "admitted")
    assert admitted["context_sha256"] != refused["context_sha256"]


def test_another_trust_policy_is_another_context(tmp_path: Path) -> None:
    """Decide again under a new policy, and find the old decision under the old one."""
    desk = Desk(tmp_path)
    _, first = desk.deliver()
    desk.policy.write_bytes(b"Another policy.\n")
    code, second = desk.deliver()
    assert (code, second["status"], len(desk.receipts())) == (0, "stored", 2)
    desk.policy.write_bytes(POLICY)
    assert desk.deliver() == (0, {**first, "status": "found"})


def test_only_what_takes_effect_changes_the_context(tmp_path: Path) -> None:
    """Find the admission until the withdrawal takes effect, and again as of an earlier time."""
    withdrawal = {"withdrawal__json": disposition(TRACE, "withdrawn", "2026-12-28T00:00:00Z")}
    desk = Desk(tmp_path, stated(dispositions=["withdrawal.json"]), **withdrawal)
    _, first = desk.deliver()
    assert desk.deliver(at="2026-12-27T23:59:59Z") == (0, {**first, "status": "found"})
    code, second = desk.deliver(at=LATER)
    assert (code, second["status"], second["ground"]) == (5, "stored", "withdrawn_active")
    assert desk.deliver() == (0, {**first, "status": "found"})
    assert len(desk.receipts()) == 2
    for one in (first, second):
        assert desk.verify(one["context_sha256"])[0] == 0


#: The attempt as another role recorded it first, so that a repair judges other bytes than the refusal.
FIRST_ATTEMPT = encode(
    {**attempt("run-7", TRACE), "artifact_identity": {**identity(), "author_role_id": "role-au2"}}
)


def earlier(desk: Desk, context: str, judged: bytes) -> dict[str, bytes]:
    """Return the files of a stored refusal, as a repair of it names them."""
    kept = desk.kept()
    return {
        "refusal__json": kept[f"{context}.receipt.json"],
        "attempt__json": judged,
        "refuses__json": kept[f"{context}.judges.json"],
    }


def test_a_repair_of_another_refusal_is_another_decision(tmp_path: Path) -> None:
    """Tell two refusals apart that lie under one name in the folder of the submission."""
    contexts = set()
    for role in ("role-ad1", "role-ad2"):
        (tmp_path / role).mkdir()
        desk = Desk(tmp_path / role, stated(grants=[]))
        _, refused = desk.deliver(role=role)
        files = earlier(desk, refused["context_sha256"], FILES["judged.json"])
        desk.path = write(desk.folder, stated(repairs=REPAIRS), **files)
        code, admitted = desk.deliver()
        assert (code, admitted["status"]) == (0, "stored")
        contexts.add(admitted["context_sha256"])
    assert len(contexts) == 2


def test_a_repair_is_joined_to_the_refusal_that_it_answers(tmp_path: Path) -> None:
    """Refuse, repair and admit in one store, then deliver the refused submission once more."""
    desk = Desk(tmp_path, stated(grants=[]), judged__json=FIRST_ATTEMPT)
    code, refused = desk.deliver()
    assert (code, refused["ground"]) == (5, "use_not_covered_by_rights")
    first = desk.kept()
    files = earlier(desk, refused["context_sha256"], FIRST_ATTEMPT)
    repaired = tmp_path / "repaired"
    repaired.mkdir()
    again = Desk(repaired, stated(repairs=REPAIRS), **files)
    again.store = desk.store
    code, admitted = again.deliver(at=LATER)
    assert (code, admitted["status"], admitted["admission_status"]) == (0, "stored", "admitted")
    assert admitted["receipt_sha256"] != refused["receipt_sha256"]
    joined = edge(desk.store / f"{admitted['context_sha256']}.repairs.json")
    ends = [
        read(desk.store / f"{one['context_sha256']}.receipt.json")[0] for one in (admitted, refused)
    ]
    assert joined.edge_kind == "repairs"
    verify_edge(joined, *ends)
    receipt = ends[0].payload
    assert isinstance(receipt, AdmissionReceipt)
    judged = {of_bytes(FIRST_ATTEMPT), of_bytes(FILES["judged.json"])}
    assert {refused["receipt_sha256"], *judged} <= {*receipt.verified_digests}
    before = desk.kept()
    assert desk.deliver(at=LATER) == (5, {**refused, "status": "found"})
    assert desk.kept() == before
    assert first.items() <= before.items()
    assert again.verify(admitted["context_sha256"]) == (0, {**admitted, "status": "verified"})


#: Deliver once the test says so; the arguments are those of the command.
CHILD = """
import sys
from probantia_admission.receipts import main
print("ready", flush=True)
sys.stdin.readline()
sys.exit(main(sys.argv[1:]))
"""


def started(arguments: list[str]) -> subprocess.Popen[str]:
    """Start a program that has loaded everything and waits for a line before it delivers."""
    child = subprocess.Popen(
        [sys.executable, "-c", CHILD, *arguments],
        env={**os.environ, "PYTHONPATH": str(Path(submission.__file__).parents[1])},
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
    )
    assert child.stdout is not None
    assert child.stdout.readline() == "ready\n"
    return child


def test_programs_that_deliver_at_once_share_one_receipt(tmp_path: Path) -> None:
    """Let one of eight programs store its receipt, and give that receipt to all of them."""
    desk = Desk(tmp_path)
    children = [
        started(desk.arguments(at=f"2026-12-27T09:00:0{at}Z", role=f"role-ad{at}"))
        for at in range(8)
    ]
    for child in children:
        assert child.stdin is not None
        child.stdin.write("\n")
        child.stdin.flush()
    answers = [json.loads(child.communicate(timeout=300)[0]) for child in children]
    assert [child.returncode for child in children] == [0] * 8
    assert sorted(one["status"] for one in answers) == ["found"] * 7 + ["stored"]
    winner = next(one for one in answers if one["status"] == "stored")
    assert all({**one, "status": "stored"} == winner for one in answers)
    context = winner["context_sha256"]
    assert [*desk.kept()] == [context + ending for ending in ENDINGS]
    assert desk.verify(context) == (0, {**winner, "status": "verified"})


def test_a_program_that_is_killed_leaves_only_whole_files(tmp_path: Path) -> None:
    """Kill the delivery at thirty moments; the next one always ends with the four files."""
    desk = Desk(tmp_path)
    seen = set()
    for moment in range(30):
        child = started(desk.arguments())
        assert child.stdin is not None
        child.stdin.write("\n")
        child.stdin.flush()
        time.sleep(moment / 500)
        child.kill()
        child.communicate(timeout=300)
        left = desk.kept()
        seen.add(len(left))
        code, report = desk.deliver(at=LATER)
        context = report["context_sha256"]
        kept = desk.kept()
        assert (code, [*kept]) == (0, [context + ending for ending in ENDINGS])
        assert report["status"] == ("found" if f"{context}.receipt.json" in left else "stored")
        assert left.items() <= kept.items()
        assert desk.verify(context)[0] == 0
        shutil.rmtree(desk.store)
        desk.store.mkdir()
    assert seen <= {0, 1, 2, 3, 4}


@pytest.mark.parametrize("ending", [one for one in ENDINGS if one != ".receipt.json"])
def test_a_missing_companion_is_added_and_nothing_else_changes(tmp_path: Path, ending: str) -> None:
    """Complete what an interrupted delivery left; verifying only reports the gap."""
    desk = Desk(tmp_path)
    _, first = desk.deliver()
    whole = desk.kept()
    context = first["context_sha256"]
    (desk.store / f"{context}{ending}").unlink()
    assert desk.verify(context) == (
        3,
        {"status": "unavailable", "code": "file_unavailable", "file": f"{context}{ending}"},
    )
    assert f"{context}{ending}" not in desk.kept()
    assert desk.deliver(at=LATER) == (0, {**first, "status": "found"})
    assert desk.kept() == whole


@pytest.mark.parametrize(
    "change", [lambda data: data + b"\n", bytes.swapcase], ids=["longer", "as long"]
)
@pytest.mark.parametrize("ending", [one for one in ENDINGS if one != ".receipt.json"])
def test_an_altered_companion_is_reported_and_stays(
    tmp_path: Path, ending: str, change: Callable[[bytes], bytes]
) -> None:
    """Name the file that does not follow from its receipt, and change nothing."""
    desk = Desk(tmp_path)
    _, first = desk.deliver()
    context = first["context_sha256"]
    path = desk.store / f"{context}{ending}"
    path.write_bytes(change(path.read_bytes()))
    altered = desk.kept()
    expected = {
        "status": "refused",
        "code": "companion_mismatch",
        "detail": "the file does not follow from its receipt",
        "file": path.name,
    }
    assert desk.deliver() == (2, expected)
    assert desk.verify(context) == (2, expected)
    assert desk.kept() == altered


#: Members of a receipt that is well formed and that this submission does not give.
ALTERED: dict[str, dict[str, Any]] = {
    "another ceiling": {"ceiling": {"reference": "physical", "strength": "feasibility"}},
    "a refusal": {
        "admission_status": "refused",
        "ground": "custody_invalid",
        "affected_sha256s": [TRACE],
        "ceiling": None,
    },
    "another submission": {"submission_sha256": digest("another")},
    "another policy": {"trust_policy_sha256": digest("another")},
    "nothing verified": {"verified_digests": []},
    "nobody attested": {"attested_digests": []},
    "only from inside": {"outward_verifiable": False},
}


@pytest.mark.parametrize("members", ALTERED.values(), ids=ALTERED)
def test_an_altered_receipt_is_reported_and_stays(tmp_path: Path, members: dict[str, Any]) -> None:
    """Decide again and refuse a receipt that says something else, however well it is formed."""
    desk = Desk(tmp_path)
    _, first = desk.deliver()
    context = first["context_sha256"]
    path = desk.store / f"{context}.receipt.json"
    document = json.loads(path.read_bytes())
    document["payload"].update(members)
    path.write_bytes(encode(document))
    altered = desk.kept()
    code, report = desk.deliver()
    assert (code, report["code"], report["file"]) == (2, "receipt_mismatch", path.name)
    code, report = desk.verify(context)
    assert (code, report["code"], report["file"]) == (2, "receipt_mismatch", "RECEIPT")
    assert desk.kept() == altered


def test_only_a_receipt_may_stand_under_the_name_of_one(tmp_path: Path) -> None:
    """Refuse another record, a broken file and a folder in the place of the receipt."""
    desk = Desk(tmp_path)
    _, first = desk.deliver()
    path = desk.store / f"{first['context_sha256']}.receipt.json"
    for data, expected in (
        (encode(node("hypothesis")), "endpoint_kind_mismatch"),
        (
            (desk.store / f"{first['context_sha256']}.judges.json").read_bytes(),
            "endpoint_kind_mismatch",
        ),
        (b"{", "not_json"),
    ):
        path.write_bytes(data)
        code, report = desk.deliver()
        assert (code, report["code"], report["file"]) == (2, expected, path.name)
    path.unlink()
    path.mkdir()
    code, report = desk.deliver()
    assert (code, report["code"]) == (2, "not_regular_file")


def test_a_receipt_under_another_name_is_not_verified(tmp_path: Path) -> None:
    """Hold the name against the context, so that no receipt passes for another decision."""
    desk = Desk(tmp_path)
    _, first = desk.deliver()
    context = first["context_sha256"]
    (desk.store / f"{context}.receipt.json").rename(desk.store / f"{'0' * 64}.receipt.json")
    code, report = desk.verify("0" * 64)
    assert (code, report["code"]) == (2, "receipt_mismatch")
    assert report["detail"] == f"the files give the decision {context}.receipt.json"


NO_ADMISSION: list[tuple[str, dict[str, Any], dict[str, bytes]]] = [
    ("no approval", {"artifacts": SOUND["artifacts"][:2]}, {}),
    ("another audience", {"requested_use__audience": "public"}, {}),
    ("another attempt", {}, {"judged__json": encode(attempt("run-8", TRACE))}),
    ("a verdict in place of the attempt", {}, {"judged__json": encode(node("verdict_ref"))}),
    ("no record of the attempt", {}, {"judged__json": b""}),
]


@pytest.mark.parametrize(
    ("changes", "files"), [row[1:] for row in NO_ADMISSION], ids=[row[0] for row in NO_ADMISSION]
)
def test_no_admission_is_stored_for_a_submission_that_does_not_hold(
    tmp_path: Path, changes: dict[str, Any], files: dict[str, bytes]
) -> None:
    """Store a refusal or nothing at all."""
    desk = Desk(tmp_path, stated(**changes), **files)
    code, report = desk.deliver()
    assert code in (2, 5)
    kept = [read(desk.store / name)[1].admission_status for name in desk.receipts()]
    assert kept == (["refused"] if code == 5 else [])
    assert ("context_sha256" in report) == (code == 5)
    if code == 2:
        assert desk.kept() == {}


def test_each_file_that_cannot_be_used_is_named(tmp_path: Path) -> None:
    """Tell the policy, the store, the submission and the receipt apart, and store nothing."""
    desk = Desk(tmp_path)
    sound = desk.arguments()
    missing = str(tmp_path / "missing")
    for place, name in ((1, "SUBMISSION"), (3, "TRUST_POLICY"), (4, "STORE")):
        arguments = [*sound]
        arguments[place] = missing
        assert run(arguments) == (
            3,
            {"status": "unavailable", "code": "file_unavailable", "file": name},
        )
    assert run([*sound[:4], str(desk.policy), *sound[5:]])[1]["file"] == "STORE"
    assert desk.kept() == {}
    code, report = run(["verify", missing, str(desk.path), str(desk.policy)])
    assert (code, report["file"]) == (3, "RECEIPT")
    code, report = run(["verify", missing, str(desk.path), missing])
    assert (code, report["file"]) == (3, "TRUST_POLICY")


def test_a_store_that_takes_no_file_is_named_with_the_file(tmp_path: Path) -> None:
    """Report the receipt that could not be stored."""
    desk = Desk(tmp_path)
    desk.store.chmod(0o500)
    try:
        code, report = desk.deliver()
    finally:
        desk.store.chmod(0o700)
    assert (code, report["status"]) == (3, "unavailable")
    assert report["file"].endswith(".receipt.json")
    assert desk.kept() == {}


@pytest.mark.parametrize(
    "arguments",
    [
        [],
        ["write"],
        ["admit", "a"],
        ["verify", "a", "b"],
        ["write", "a", "2026-12-27", "b", "c", ROLE, COMMIT],
        ["write", "a", "2026-02-30T09:00:00Z", "b", "c", ROLE, COMMIT],
        ["write", "a", AT, "b", "c", "Anna", COMMIT],
        ["write", "a", AT, "b", "c", ROLE, "main"],
        ["write", "a", AT, "b", "c", "Anna", COMMIT, "d"],
        ["write", "--help", "a"],
    ],
)
def test_an_invocation_that_the_usage_does_not_know(arguments: list[str]) -> None:
    """Refuse the arguments before any file is opened."""
    assert run(arguments) == (4, {"status": "invalid_invocation", "code": "invalid_arguments"})


@pytest.mark.parametrize("arguments", [["--help"], ["-h"], ["write", "--help"], ["verify", "-h"]])
def test_help_prints_the_usage(arguments: list[str]) -> None:
    """Print both commands and the exit codes."""
    stream = io.StringIO()
    assert main(arguments, output=stream) == 0
    for text in ("receipt write SUBMISSION AT", "receipt verify RECEIPT", "Exit 0"):
        assert text in stream.getvalue()


def test_a_report_that_cannot_be_written_leaves_the_receipt(tmp_path: Path) -> None:
    """Exit 3 for a closed destination; the next delivery finds the decision."""
    desk = Desk(tmp_path)
    closed = io.StringIO()
    closed.close()
    assert main(desk.arguments(), output=closed) == 3
    assert len(desk.receipts()) == 1
    assert desk.deliver()[1]["status"] == "found"


def test_the_functions_give_the_receipt_and_raise_what_stops_them(tmp_path: Path) -> None:
    """Use the package without its command."""
    desk = Desk(tmp_path)
    admitter = ArtifactIdentity("another-program", "2.1.0", COMMIT, ROLE)
    stored = admit(desk.path, AT, desk.policy, desk.store, admitter)
    path = desk.store / f"{stored.context_sha256}.receipt.json"
    assert (stored.created, stored.record.artifact_identity) == (True, admitter)
    assert (stored.record, stored.receipt) == read(path)
    assert stored.receipt_sha256 == of_bytes(path.read_bytes())
    found = verify_receipt(path, desk.path, desk.policy)
    assert (found.created, found.record) == (False, stored.record)
    with pytest.raises(RecordError) as error:
        admit(desk.path, AT, desk.policy, desk.store, ArtifactIdentity("P", "1", COMMIT, ROLE))
    assert error.value.detail.startswith("artifact_identity.producer_distribution")
    with pytest.raises(FileNotFoundError):
        admit(desk.path, AT, desk.policy, tmp_path / "missing", admitter)
    page = desk.store / f"{stored.context_sha256}.receipt.md"
    page.write_bytes(b"Another page.\n")
    with pytest.raises(RecordError) as error:
        admit(desk.path, AT, desk.policy, desk.store, admitter)
    assert str(error.value).startswith(f"companion_mismatch: {page.name}: ")
    with pytest.raises(RecordError) as error:
        verify_receipt(path, desk.path, desk.policy)
    assert str(error.value).startswith(f"companion_mismatch: {page.name}: ")


def test_the_main_function_takes_the_arguments_and_the_output_of_its_process() -> None:
    """Call it in a real process without an argument, as the entry point of a console script does."""
    called = subprocess.run(
        [
            sys.executable,
            "-c",
            "import probantia_admission.receipts as m; raise SystemExit(m.main())",
            "-h",
        ],
        env={**os.environ, "PYTHONPATH": str(Path(probantia_admission.__file__).parents[1])},
        capture_output=True,
        text=True,
        check=False,
    )
    assert (called.returncode, called.stderr) == (0, "")
    assert called.stdout.startswith("usage: ")
