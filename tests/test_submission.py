# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-ADMISSION — tests of submissions as documents
"""Decide on submissions that lie in a folder as real files, in process and as installed.

The documents, the reports and the digests are written out here or computed with the standard
library alone, so the tests compare the package with an independent statement of the form.
"""

from __future__ import annotations

import hashlib
import io
import json
import os
import subprocess
import sys
import tracemalloc
from copy import deepcopy
from pathlib import Path
from typing import Any, cast

import pytest

import probantia_admission
from probantia_admission import submission
from probantia_admission.payload import Disposition, DispositionKind, RecordError
from probantia_admission.submission import (
    AuthoredDisposition,
    current_state,
    load_submission,
    main,
)
from record_documents import digest, edge, encode, node, sha256
from submission_documents import (
    ALPHA,
    APPROVAL,
    BAD_NAMES,
    BETA,
    BROKEN,
    COUNTS,
    ENVELOPE,
    FILES,
    GAMMA,
    NO_ENVELOPE,
    OF_THE_AUTHOR,
    REPAIRS,
    REPLAYED,
    RESCORED,
    SCORER,
    SCORES,
    SOUND,
    TRACE,
    UNLISTED,
    VOUCHED,
    artefacts,
    at_every_place,
    attempt,
    disposition,
    grant,
    of_bytes,
    stated,
    write,
)

AT = "2026-12-27T09:00:00Z"


def run(path: Path, at: str = AT) -> tuple[int, dict[str, Any]]:
    """Decide in process; return the exit code and the parsed report."""
    stream = io.StringIO()
    code = main(["decide", str(path), at], output=stream)
    text = stream.getvalue()
    assert text.endswith("}\n")
    assert text.count("\n") == 1
    return code, json.loads(text)


def grounds(report: dict[str, Any]) -> list[tuple[str, list[str | None]]]:
    """Return ground and names of the affected artefacts of every gate that refuses."""
    assert report["status"] == "decided"
    return [
        (one["ground"], [artefact["name"] for artefact in one["affected"]])
        for one in report["refusals"]
    ]


def test_a_sound_submission_is_admitted_with_its_ceiling(tmp_path: Path) -> None:
    """Report every digest, no refusal and the ceiling with the rule that sets it."""
    path = write(tmp_path, SOUND)
    before = {entry.name: entry.read_bytes() for entry in tmp_path.iterdir()}
    code, report = run(path)
    assert code == 0
    ordered = deepcopy(SOUND)
    ordered["artifacts"].sort(key=encode)
    assert report == {
        "status": "decided",
        "admission_status": "admitted",
        "at_utc": AT,
        "submission_sha256": sha256(ordered),
        "full_byte_sha256": of_bytes(encode(SOUND)),
        "subject_sha256": of_bytes(FILES["judged.json"]),
        "repairs": None,
        "grants": [
            {"sha256": identity, "in_effect": True}
            for identity in sorted(of_bytes(FILES[name]) for name in SOUND["grants"])
        ],
        "dispositions": [],
        "verified_sha256s": sorted(map(of_bytes, (SCORES, APPROVAL, ENVELOPE, COUNTS))),
        "attested": [
            {"sha256": sha256, "attesting_role_id": role, "signed": True}
            for sha256, role in sorted([(TRACE, BETA), (SCORER, GAMMA)])
        ],
        "without_attempt_sha256s": sorted([of_bytes(APPROVAL), of_bytes(ENVELOPE), SCORER]),
        "unchecked_statement_sha256s": [],
        "planted_sets": [],
        "planted_sha256s": [],
        "refusals": [],
        "eligibility": {
            "ceiling": {"strength": "prospective_confirmed", "reference": "physical"},
            "set_by": "base",
            "limits": [{"rule": "base", "strength": "prospective_confirmed"}],
            "outward_verifiable": True,
        },
    }
    assert {entry.name: entry.read_bytes() for entry in tmp_path.iterdir()} == before


def test_a_study_whose_candidate_always_abstained_is_admitted(tmp_path: Path) -> None:
    """Take a study without one score, judge its procedure, and refuse it with an opening less."""
    counts = {**SOUND["cohort"], "candidate_abstained": 11, "scored_zero": 0, "paired": 0}
    openings = {**SOUND["procedure"]["openings"], "missing": 0}
    for sealed, expected in ((13, 0), (12, 5)):
        openings["sealed_until_after_registration"] = sealed
        code, report = run(write(tmp_path, stated(cohort=counts, procedure__openings=openings)))
        assert code == expected
    assert grounds(report) == [("cohort_accounting_mismatch", ["counts"])]


REFUSED: list[tuple[str, dict[str, Any], list[tuple[str, list[str | None]]]]] = [
    (
        "target data in the trace",
        {"artifacts__1__carries_target_data": True},
        [("target_data_present", ["trace"])],
    ),
    (
        "an invalid envelope",
        {"envelope__state": "invalid"},
        [("custody_invalid", ["envelope"])],
    ),
    (
        "a signed statement in the trace that does not hold, beneath a sound envelope",
        {"artifacts__1__signed_statement": "invalid"},
        [("custody_invalid", ["trace"])],
    ),
    (
        "two signed statements that do not hold, and no envelope",
        {
            **NO_ENVELOPE,
            "artifacts__0__signed_statement": "invalid",
            "artifacts__2__signed_statement": "invalid",
        },
        [("custody_invalid", ["approval", "scores"])],
    ),
    (
        "a key that ended before any other anchor",
        {"envelope__state": "stale", "envelope__older_anchor": False},
        [("custody_stale_without_existence_anchor", ["envelope"])],
    ),
    (
        "an envelope that nobody could check",
        {"envelope__state": "unavailable"},
        [("custody_unavailable_at_admission", ["envelope"])],
    ),
    (
        "no envelope, and only the author vouches for the trace",
        {**NO_ENVELOPE, "artifacts__1__attestation__attested_by": "author"},
        [("custody_unavailable_at_admission", ["trace"])],
    ),
    (
        "no envelope, and only the author vouches for the scorer",
        {**NO_ENVELOPE, "artifacts__4__attestation__attested_by": "author"},
        [("custody_unavailable_at_admission", ["scorer"])],
    ),
    (
        "scores with other bytes than the cited ones",
        {"artifacts__0__sha256": digest("the scores as they were")},
        [
            ("custody_digest_mismatch", ["scores"]),
            ("use_not_covered_by_rights", ["scores"]),
        ],
    ),
    (
        "a trace of another attempt",
        {"artifacts__1__attempt_id": "run-6"},
        [("attempt_identity_mismatch", ["trace"])],
    ),
    (
        "the counts of another attempt",
        {"artifacts__4__attempt_id": "run-6"},
        [("attempt_identity_mismatch", ["counts"])],
    ),
    (
        "another audience than the granted one",
        {"requested_use__audience": "public"},
        [("use_not_covered_by_rights", ["scores", "trace"])],
    ),
    (
        "no grant for the trace",
        {"grants": ["grant-scores.json"]},
        [("use_not_covered_by_rights", ["trace"])],
    ),
    (
        "an abstention without a reason",
        {"cohort__without_reason": 1},
        [("cohort_accounting_mismatch", ["counts"])],
    ),
    (
        "a replay with another result",
        {**REPLAYED, "replay__agreed": False},
        [("replay_not_reproduced", ["replay"])],
    ),
    (
        "an original with another scorer",
        RESCORED,
        [("replay_not_reproduced", ["another scorer"])],
    ),
    (
        "a replay with the same result by another scorer",
        {
            **REPLAYED,
            **RESCORED,
            "submitted_as": "replay",
            "artifacts": artefacts(("replay", "replay"), ("scorer", "another scorer")),
        },
        [("replay_not_reproduced", ["another scorer"])],
    ),
    (
        "an approval that only somebody else has read",
        {"artifacts__2__file": None, "artifacts__2__attestation": VOUCHED},
        [("use_not_covered_by_rights", ["scores", "trace"])],
    ),
    (
        "evidence that is listed as an approval",
        {"artifacts__0__role": "approval"},
        [("use_not_covered_by_rights", ["scores"])],
    ),
    (
        "as many targets as a document may count, and fewer scored ones",
        {"procedure__openings__sealed_until_after_registration": 1_000_000},
        [("cohort_accounting_mismatch", ["counts"])],
    ),
]


@pytest.mark.parametrize(
    ("changes", "expected"), [row[1:] for row in REFUSED], ids=[row[0] for row in REFUSED]
)
def test_each_gate_refuses_at_the_command(
    tmp_path: Path, changes: dict[str, Any], expected: list[tuple[str, list[str | None]]]
) -> None:
    """Exit 5 with the ground and the exact artefacts, and give no ceiling."""
    code, report = run(write(tmp_path, stated(**changes)))
    assert (code, report["admission_status"], report["eligibility"]) == (5, "refused", None)
    found = [(ground, sorted(names, key=str)) for ground, names in grounds(report)]
    assert found == expected


def test_a_refusal_names_every_cited_record_by_its_listed_name(tmp_path: Path) -> None:
    """Give the name and the digest of an envelope, of counts and of a scorer."""
    wrong = stated(**RESCORED, envelope__state="invalid", cohort__paired=8)
    _, report = run(write(tmp_path, wrong))
    assert report["refusals"] == [
        {"ground": ground, "affected": [{"name": name, "sha256": sha256}]}
        for ground, name, sha256 in (
            ("custody_invalid", "envelope", of_bytes(ENVELOPE)),
            ("cohort_accounting_mismatch", "counts", of_bytes(COUNTS)),
            ("replay_not_reproduced", "another scorer", digest("another scorer")),
        )
    ]


def test_an_approval_that_is_not_there_grants_nothing(tmp_path: Path) -> None:
    """Refuse the use without the approval, and the whole document when only its file is gone."""
    path = write(tmp_path, stated(artifacts=artefacts(without=("approval",))))
    code, report = run(path)
    assert (code, grounds(report)) == (5, [("use_not_covered_by_rights", ["scores", "trace"])])
    path = write(tmp_path, SOUND)
    (tmp_path / "approval.txt").unlink()
    assert run(path) == (
        3,
        {"status": "unavailable", "code": "file_unavailable", "file": "approval.txt"},
    )


def test_an_approval_with_other_bytes_is_a_digest_mismatch(tmp_path: Path) -> None:
    """Name the approval, and still count the grants that refer to the cited bytes."""
    path = write(tmp_path, SOUND, approval__txt=b"Approved for everything.\n")
    code, report = run(path)
    assert (code, grounds(report)) == (5, [("custody_digest_mismatch", ["approval"])])
    assert report["verified_sha256s"] == sorted(map(of_bytes, (SCORES, ENVELOPE, COUNTS)))


def test_the_rights_of_the_earlier_scores_do_not_cover_the_revised_ones(tmp_path: Path) -> None:
    """Refuse revised scores that come with the grant of the earlier ones."""
    revised = b"target,score\n1,0.25\n"
    document = stated(artifacts__0__sha256=of_bytes(revised))
    code, report = run(write(tmp_path, document, scores__csv=revised))
    assert (code, grounds(report)) == (5, [("use_not_covered_by_rights", ["scores"])])


EARLY, MIDDLE, LATE = "2026-12-01T00:00:00Z", "2026-12-10T00:00:00Z", "2026-12-20T00:00:00Z"
HISTORIES: list[tuple[str, list[tuple[str, str, str]], str]] = [
    ("nothing", [], "active"),
    ("a withdrawal", [("withdrawn", EARLY, ALPHA)], "withdrawn"),
    ("a withdrawal in this second", [("withdrawn", AT, ALPHA)], "withdrawn"),
    ("a withdrawal a second later", [("withdrawn", "2026-12-27T09:00:01Z", ALPHA)], "active"),
    (
        "a restoration in the same role",
        [("withdrawn", EARLY, ALPHA), ("restored", LATE, ALPHA)],
        "restored",
    ),
    (
        "a restoration in another role",
        [("withdrawn", EARLY, ALPHA), ("restored", LATE, BETA)],
        "withdrawn",
    ),
    (
        "a restoration before the withdrawal",
        [("restored", EARLY, ALPHA), ("withdrawn", LATE, ALPHA)],
        "withdrawn",
    ),
    (
        "two withdrawals and one restoration",
        [("withdrawn", EARLY, ALPHA), ("withdrawn", MIDDLE, BETA), ("restored", LATE, BETA)],
        "withdrawn",
    ),
    (
        "two withdrawals in one role and one restoration",
        [("withdrawn", EARLY, ALPHA), ("withdrawn", MIDDLE, ALPHA), ("restored", LATE, ALPHA)],
        "restored",
    ),
    (
        "a replacement after a withdrawal",
        [("withdrawn", EARLY, ALPHA), ("superseded", LATE, ALPHA)],
        "withdrawn",
    ),
    ("a restoration of nothing", [("restored", EARLY, ALPHA)], "active"),
    ("a replacement", [("superseded", EARLY, ALPHA)], "superseded"),
    (
        "a restoration after a replacement",
        [
            ("superseded", EARLY, ALPHA),
            ("withdrawn", MIDDLE, ALPHA),
            ("restored", LATE, ALPHA),
        ],
        "superseded",
    ),
    (
        "two withdrawals in one second",
        [("withdrawn", EARLY, ALPHA), ("withdrawn", EARLY, BETA)],
        "withdrawn",
    ),
    (
        "a restoration in another role in the second of the withdrawal",
        [("withdrawn", EARLY, ALPHA), ("restored", EARLY, BETA)],
        "withdrawn",
    ),
    (
        "a withdrawal and a restoration in one second beside a withdrawal in another role",
        [("withdrawn", EARLY, ALPHA), ("restored", EARLY, ALPHA), ("withdrawn", LATE, BETA)],
        "withdrawn",
    ),
    (
        "a withdrawal and a restoration in one second before another restoration",
        [("withdrawn", EARLY, ALPHA), ("restored", EARLY, ALPHA), ("restored", LATE, ALPHA)],
        "restored",
    ),
    (
        "a withdrawal and a replacement in one second",
        [("withdrawn", EARLY, ALPHA), ("superseded", EARLY, ALPHA)],
        "withdrawn",
    ),
    (
        "a withdrawal after a replacement",
        [("superseded", EARLY, ALPHA), ("withdrawn", LATE, ALPHA)],
        "withdrawn",
    ),
]


@pytest.mark.parametrize(
    ("history", "expected"), [row[1:] for row in HISTORIES], ids=[row[0] for row in HISTORIES]
)
def test_a_history_gives_one_state_in_whatever_order_it_is_stated(
    history: list[tuple[str, str, str]], expected: str
) -> None:
    """Read the state at a time from the dispositions of one artefact alone."""
    other = AuthoredDisposition(
        Disposition(digest("other"), "withdrawn", "reason", EARLY, "decision", None), ALPHA
    )
    own = [
        AuthoredDisposition(
            Disposition(TRACE, cast("DispositionKind", kind), "reason", at, f"decision {at}", None),
            role,
        )
        for kind, at, role in history
    ]
    assert current_state(TRACE, [other, *own], AT) == expected
    assert current_state(TRACE, [*reversed(own), other], AT) == expected


def test_a_withdrawal_and_its_restoration_in_one_second_have_no_order() -> None:
    """Refuse both for one artefact, take one each for two and ignore what is still to come."""

    def at(target: str, kind: DispositionKind, second: str) -> AuthoredDisposition:
        return AuthoredDisposition(
            Disposition(target, kind, "reason", second, f"decision {kind}", None), ALPHA
        )

    both = [at(TRACE, "withdrawn", EARLY), at(TRACE, "restored", EARLY)]
    for listed in (both, both[::-1], [*both, at(TRACE, "superseded", LATE)]):
        with pytest.raises(RecordError) as refused:
            current_state(TRACE, listed, AT)
        assert str(refused.value) == (
            f"duplicate_occurrence: a withdrawal and a restoration of {TRACE} have one time"
        )
    assert current_state(TRACE, both, "2026-11-30T23:59:59Z") == "active"
    assert (
        current_state(
            TRACE, [at(TRACE, "withdrawn", EARLY), at(digest("x"), "restored", EARLY)], AT
        )
        == "withdrawn"
    )


@pytest.mark.parametrize("at", ["2026-12-27", "2026-02-30T00:00:00Z", "z"])
def test_a_state_needs_a_time_that_can_be_compared(at: str) -> None:
    """Refuse a time of another form, which would sort before or after every disposition."""
    with pytest.raises(RecordError, match="at_utc") as refused:
        current_state(TRACE, [], at)
    assert refused.value.code == "invalid_value"


BOTH = ["withdrawal.json", "restoration.json"]


def test_dispositions_come_from_records_and_count_at_their_time(tmp_path: Path) -> None:
    """Refuse the withdrawn trace, admit it before the withdrawal and after the restoration."""
    files = {
        "withdrawal__json": disposition(TRACE, "withdrawn", EARLY),
        "restoration__json": disposition(
            TRACE, "restored", LATE, authority_reference="approval record 13"
        ),
    }
    path = write(tmp_path, stated(dispositions=BOTH), **files)
    assert run(path, "2026-11-30T23:59:59Z")[0] == 0
    assert grounds(run(path, MIDDLE)[1]) == [("withdrawn_active", ["trace"])]
    assert run(path, LATE)[0] == 0
    withdrawal, restoration = (of_bytes(data) for data in files.values())
    in_effect = {withdrawal: True, restoration: False}
    assert run(path, MIDDLE)[1]["dispositions"] == [
        {"sha256": identity, "in_effect": in_effect[identity]} for identity in sorted(in_effect)
    ]
    at_the_second = run(path, LATE)[1]["dispositions"]
    assert at_the_second == [{"sha256": one, "in_effect": True} for one in sorted(in_effect)]


def test_a_report_lists_digests_in_ascending_order(tmp_path: Path) -> None:
    """Name everything so that the order of the names is the opposite of that of the digests."""
    traces = sorted((digest(name) for name in ("one", "two", "three")), reverse=True)
    grants = sorted((encode(grant(one)) for one in traces), key=of_bytes, reverse=True)
    withdrawals = [disposition(one, "withdrawn", EARLY) for one in traces]
    withdrawals.sort(key=of_bytes, reverse=True)
    approvals = sorted((b"one\n", b"two\n", b"three\n"), key=of_bytes, reverse=True)
    files = {f"grant-{at}__json": data for at, data in enumerate(grants)}
    files |= {f"withdrawal-{at}__json": data for at, data in enumerate(withdrawals)}
    listed = [name.replace("__", ".") for name in files]
    files |= {f"approval-{at}__txt": data for at, data in enumerate(approvals)}
    document = stated(
        artifacts=[
            *SOUND["artifacts"],
            *(
                {
                    **SOUND["artifacts"][1],
                    "name": f"trace-{at}",
                    "sha256": one,
                    "signed_statement": "unchecked",
                }
                for at, one in enumerate(traces)
            ),
            *(
                {
                    **SOUND["artifacts"][2],
                    "name": f"approval-{at}",
                    "sha256": of_bytes(one),
                    "file": f"approval-{at}.txt",
                }
                for at, one in enumerate(approvals)
            ),
        ],
        grants=[*SOUND["grants"], *listed[:3]],
        dispositions=listed[3:],
    )
    code, report = run(write(tmp_path, document, **files))
    attested = [one["sha256"] for one in report["attested"]]
    assert (code, attested) == (5, sorted([TRACE, SCORER, *traces]))
    approved = [of_bytes(one) for one in (APPROVAL, *approvals, ENVELOPE)]
    assert report["without_attempt_sha256s"] == sorted([*approved, SCORER])
    assert report["unchecked_statement_sha256s"] == sorted(traces)
    assert report["verified_sha256s"] == sorted([of_bytes(SCORES), of_bytes(COUNTS), *approved])
    usual = [FILES[name] for name in SOUND["grants"]]
    for member, records in (("grants", [*usual, *grants]), ("dispositions", withdrawals)):
        assert [one["sha256"] for one in report[member]] == sorted(map(of_bytes, records))


def test_the_order_of_a_list_changes_nothing(tmp_path: Path) -> None:
    """Give one report for every list turned round, except for the digest of the bytes."""
    lists: dict[str, list[Any]] = {
        "artifacts": SOUND["artifacts"],
        "grants": SOUND["grants"],
        "dispositions": BOTH,
    }
    files = {
        "withdrawal__json": disposition(TRACE, "withdrawn", EARLY),
        "restoration__json": disposition(TRACE, "restored", LATE),
    }
    _, first = run(write(tmp_path, stated(**lists), **files), LATE)
    for name, members in lists.items():
        path = write(tmp_path, stated(**{**lists, name: members[::-1]}))
        code, turned = run(path, LATE)
        assert (code, turned["full_byte_sha256"] == first["full_byte_sha256"]) == (0, False)
        assert {**turned, "full_byte_sha256": first["full_byte_sha256"]} == first


def test_only_the_role_that_withdrew_restores(tmp_path: Path) -> None:
    """Read the role from the records, so that the submission cannot say who restored."""
    path = write(
        tmp_path,
        stated(dispositions=BOTH),
        withdrawal__json=disposition(TRACE, "withdrawn", EARLY),
        restoration__json=disposition(TRACE, "restored", LATE, BETA),
    )
    code, report = run(path)
    assert (code, grounds(report)) == (5, [("withdrawn_active", ["trace"])])


def test_a_conflict_between_listed_records_is_a_fault_of_the_submission(tmp_path: Path) -> None:
    """Name the document and the artefact for two dispositions at once, and for a grant twice."""
    path = write(
        tmp_path,
        stated(dispositions=BOTH),
        withdrawal__json=disposition(TRACE, "withdrawn", EARLY),
        restoration__json=disposition(TRACE, "restored", EARLY),
    )
    refused = {"status": "refused", "code": "duplicate_occurrence", "file": "SUBMISSION"}
    detail = f"a withdrawal and a restoration of {TRACE} have one time"
    assert run(path) == (2, {**refused, "detail": detail})
    path = write(
        tmp_path,
        stated(grants=[*SOUND["grants"], "again.json"]),
        again__json=FILES["grant-trace.json"],
    )
    assert run(path) == (2, {**refused, "detail": "submission.grants names one thing twice"})
    withdrawal = disposition(TRACE, "withdrawn", EARLY)
    path = write(
        tmp_path,
        stated(dispositions=["one.json", "two.json"]),
        one__json=withdrawal,
        two__json=withdrawal,
    )
    detail = "submission.dispositions names one thing twice"
    assert run(path) == (2, {**refused, "detail": detail})


def test_a_grant_can_be_withdrawn_by_itself(tmp_path: Path) -> None:
    """Ignore a grant whose own record is withdrawn, and count it again after its restoration."""
    of_grant = sha256(grant(TRACE))
    for kind in ("superseded", "withdrawn"):
        path = write(
            tmp_path,
            stated(dispositions=BOTH[:1]),
            withdrawal__json=disposition(of_grant, kind, EARLY),
        )
        _, report = run(path)
        assert grounds(report) == [("use_not_covered_by_rights", ["trace"])]
        in_effect = {one["sha256"]: one["in_effect"] for one in report["grants"]}
        assert in_effect == {of_grant: False, sha256(grant(of_bytes(SCORES))): True}
    path = write(
        tmp_path,
        stated(dispositions=BOTH),
        restoration__json=disposition(of_grant, "restored", LATE),
    )
    assert run(path)[0] == 0


def test_the_judged_record_can_be_withdrawn_by_itself(tmp_path: Path) -> None:
    """Refuse for the record of the attempt what is refused for an artefact, and name the record."""
    judged = of_bytes(FILES["judged.json"])
    affected = [{"name": None, "sha256": judged}]
    for kind, ground in (
        ("superseded", "attempt_identity_mismatch"),
        ("withdrawn", "withdrawn_active"),
    ):
        path = write(
            tmp_path,
            stated(dispositions=BOTH[:1]),
            withdrawal__json=disposition(judged, kind, EARLY),
        )
        assert run(path, "2026-11-30T23:59:59Z")[0] == 0
        code, report = run(path)
        assert (code, report["subject_sha256"]) == (5, judged)
        assert report["refusals"] == [{"ground": ground, "affected": affected}]
    restoration = disposition(judged, "restored", LATE)
    path = write(tmp_path, stated(dispositions=BOTH), restoration__json=restoration)
    assert run(path)[0] == 0


def test_a_disposition_of_something_else_is_refused(tmp_path: Path) -> None:
    """Refuse one whose target is not listed, because its digest may be a mistake."""
    path = write(
        tmp_path,
        stated(dispositions=BOTH[:1]),
        withdrawal__json=disposition(digest("elsewhere"), "withdrawn", EARLY),
    )
    assert run(path) == (
        2,
        {
            "status": "refused",
            "code": "field_state_mismatch",
            "detail": "the target is no artefact, grant or judged record listed here",
            "file": "withdrawal.json",
        },
    )


def refused_before(at: str = "2026-12-26T21:00:00Z") -> dict[str, bytes]:
    """Return the records of an earlier refusal: the receipt, the attempt and the edge."""
    refusal = node(
        "admission_receipt",
        decided_utc=at,
        admission_status="refused",
        pending_reason=None,
        ground="use_not_covered_by_rights",
        affected_sha256s=[TRACE],
        ceiling=None,
    )
    attempt = node("attempt_ref")
    return {
        "refusal__json": encode(refusal),
        "attempt__json": encode(attempt),
        "refuses__json": encode(edge("refuses", sha256(refusal), sha256(attempt))),
    }


def test_a_repair_names_the_refusal_it_answers(tmp_path: Path) -> None:
    """Report the refusal and what it refused, and decide on the repair by itself."""
    files = refused_before()
    expected = {
        "refusal_sha256": of_bytes(files["refusal__json"]),
        "refused_sha256": of_bytes(files["attempt__json"]),
    }
    code, report = run(write(tmp_path, stated(repairs=REPAIRS), **files))
    assert (code, report["repairs"]) == (0, expected)
    code, report = run(write(tmp_path, stated(repairs=REPAIRS, grants=[]), **files))
    assert (code, report["repairs"]) == (5, expected)


def test_a_repair_answers_no_refusal_that_came_later(tmp_path: Path) -> None:
    """Take a refusal of the same second, and call one of the next second a fault of its file."""
    assert run(write(tmp_path, stated(repairs=REPAIRS), **refused_before(AT)))[0] == 0
    later = refused_before("2026-12-27T09:00:01Z")
    path = write(tmp_path, stated(repairs=REPAIRS, grants=[]), **later)
    assert run(path) == (
        2,
        {
            "status": "refused",
            "code": "field_state_mismatch",
            "detail": "the refusal was decided after the time of this decision",
            "file": "refusal.json",
        },
    )
    assert run(path, "2026-12-27T09:00:01Z")[0] == 5


@pytest.mark.parametrize("name", REPAIRS.values())
def test_a_repair_needs_all_three_records(tmp_path: Path, name: str) -> None:
    """Name the one that is not there."""
    path = write(tmp_path, stated(repairs=REPAIRS), **refused_before())
    (tmp_path / name).unlink()
    assert run(path) == (3, {"status": "unavailable", "code": "file_unavailable", "file": name})


@pytest.mark.parametrize(
    ("change", "code", "file", "detail"),
    [
        (
            {"refusal": "attempt.json", "refused": "refusal.json"},
            "endpoint_kind_mismatch",
            "attempt.json",
            "the record is no admission_receipt",
        ),
        (
            {"refused": "grant-trace.json"},
            "endpoint_digest_mismatch",
            "refuses.json",
            "a node is not the one the edge names",
        ),
        (
            {"refused": "refuses.json"},
            "endpoint_kind_mismatch",
            "refuses.json",
            "the record is an edge and no node",
        ),
        (
            {"refuses": "attempt.json"},
            "endpoint_kind_mismatch",
            "attempt.json",
            "the record is no edge refuses",
        ),
    ],
    ids=["parent and refusal swapped", "another record", "an edge as what was refused", "no edge"],
)
def test_a_repair_with_the_wrong_records_is_refused(
    tmp_path: Path, change: dict[str, str], code: str, file: str, detail: str
) -> None:
    """Name the record that is wrong, before any gate looks at the submission."""
    document = stated(repairs={**REPAIRS, **change}, grants=["grant-scores.json"])
    path = write(tmp_path, document, **refused_before())
    assert run(path) == (2, {"status": "refused", "code": code, "file": file, "detail": detail})


def test_a_repair_needs_a_refusal_and_not_another_relation(tmp_path: Path) -> None:
    """Refuse a sound edge between the two records that says something else."""
    held = node(
        "admission_receipt",
        admission_status="pending",
        pending_reason="awaiting_review",
        ceiling=None,
    )
    attempt = node("attempt_ref")
    files = {
        "refusal__json": encode(held),
        "attempt__json": encode(attempt),
        "refuses__json": encode(edge("holds", sha256(held), sha256(attempt))),
    }
    code, report = run(write(tmp_path, stated(repairs=REPAIRS), **files))
    assert (code, report["code"], report["file"]) == (2, "endpoint_kind_mismatch", "refuses.json")
    assert report["detail"] == "the record is no edge refuses"


def without(name: str) -> dict[str, Any]:
    """Return the sound submission without one member."""
    return {key: value for key, value in SOUND.items() if key != name}


@pytest.mark.parametrize("name", sorted(SOUND))
def test_every_member_is_required(tmp_path: Path, name: str) -> None:
    """Refuse a submission that leaves one member out, and name it."""
    code, report = run(write(tmp_path, without(name)))
    assert (code, report["code"], report["file"]) == (2, "missing_field", "SUBMISSION")
    assert name in report["detail"]


@pytest.mark.parametrize(
    ("changes", "code", "place"), [row[1:] for row in BROKEN], ids=[row[0] for row in BROKEN]
)
def test_a_broken_document_is_refused_and_not_decided(
    tmp_path: Path, changes: dict[str, Any], code: str, place: str
) -> None:
    """Exit 2 with the code and the place; a report on a broken document states no ground."""
    exit_code, report = run(write(tmp_path, stated(**changes)))
    assert (exit_code, report["status"], report["code"]) == (2, "refused", code)
    assert (report["file"], place in report["detail"]) == ("SUBMISSION", True)
    assert set(report) == {"status", "code", "detail", "file"}


@pytest.mark.parametrize(
    ("changes", "detail"), [row[1:3] for row in UNLISTED], ids=[row[0] for row in UNLISTED]
)
def test_the_artefacts_are_exactly_what_the_submission_cites(
    tmp_path: Path, changes: dict[str, Any], detail: str
) -> None:
    """Exit 2 for a cited digest without its artefact, and for an artefact that nothing cites."""
    assert run(write(tmp_path, stated(**changes))) == (
        2,
        {
            "status": "refused",
            "code": "field_state_mismatch",
            "detail": f"submission.artifacts {detail}",
            "file": "SUBMISSION",
        },
    )


@pytest.mark.parametrize("name", BAD_NAMES.values(), ids=BAD_NAMES)
def test_a_file_is_named_and_never_reached_by_a_path(tmp_path: Path, name: str) -> None:
    """Refuse a name that leads elsewhere or means something else, at every place of a name."""
    for changes in at_every_place(name):
        code, report = run(write(tmp_path, stated(**changes)))
        assert (code, report["code"], report["file"]) == (2, "invalid_value", "SUBMISSION")


@pytest.mark.parametrize(
    "name", ["a" * 128, "Run_7.csv", "7", "SUBMISSION.json", "SCORES_7", "Scores", "sCORES"]
)
def test_a_plain_name_is_accepted(tmp_path: Path, name: str) -> None:
    """Accept the longest name, capitals, digits and what only begins like a word of a report."""
    path = write(tmp_path, stated(artifacts__0__file=name))
    (tmp_path / name).write_bytes(SCORES)
    assert run(path)[0] == 0


def _evaluation(result: str, scorer: str = SCORER) -> bytes:
    """Return the record of an evaluation whose result has some digest, made by some scorer."""
    return encode(node("evaluation_ref", result_sha256=result, scorer_sha256=scorer))


def test_an_evaluation_is_judged_like_an_attempt(tmp_path: Path) -> None:
    """Report the identity of the judged evaluation, whose result is listed evidence."""
    judged = _evaluation(of_bytes(SCORES))
    code, report = run(write(tmp_path, SOUND, judged__json=judged))
    assert (code, report["subject_sha256"]) == (0, of_bytes(judged))


@pytest.mark.parametrize(
    "judged",
    [_evaluation(of_bytes(SCORES)), encode(attempt("run-7", of_bytes(SCORES)))],
    ids=["an evaluation", "an attempt"],
)
def test_a_withdrawn_judged_record_is_refused(tmp_path: Path, judged: bytes) -> None:
    """Refuse the record that is judged from its own withdrawal on, and name its identity."""
    withdrawal = disposition(of_bytes(judged), "withdrawn", LATE)
    document = stated(dispositions=["withdrawal.json"])
    path = write(tmp_path, document, judged__json=judged, withdrawal__json=withdrawal)
    assert run(path, MIDDLE)[0] == 0
    code, report = run(path, LATE)
    affected = [{"name": None, "sha256": of_bytes(judged)}]
    assert code == 5
    assert report["refusals"] == [{"ground": "withdrawn_active", "affected": affected}]


@pytest.mark.parametrize(
    ("judged", "code", "detail"),
    [
        (encode(attempt("run-7", digest("elsewhere"))), "field_state_mismatch", "not listed here"),
        (_evaluation(digest("elsewhere")), "field_state_mismatch", "not listed here"),
        (_evaluation(of_bytes(APPROVAL)), "field_state_mismatch", "not listed here"),
        (encode(node("hypothesis")), "endpoint_kind_mismatch", "no evaluation_ref"),
        (encode(edge("frames", digest("a"), digest("b"))), "endpoint_kind_mismatch", "an edge"),
        (b"{}", "missing_field", "record"),
    ],
)
def test_only_listed_evidence_is_judged(
    tmp_path: Path, judged: bytes, code: str, detail: str
) -> None:
    """Refuse a judged record that is of another kind, or about something that is not listed."""
    exit_code, report = run(write(tmp_path, SOUND, judged__json=judged))
    assert (exit_code, report["code"], report["file"]) == (2, code, "judged.json")
    assert detail in report["detail"]


@pytest.mark.parametrize(
    ("stated_scorer", "recorded"),
    [("scorer", "another scorer"), ("another scorer", "scorer"), ("another scorer",) * 2],
    ids=["the record", "the document", "both"],
)
def test_a_changed_scorer_counts_whoever_names_it(
    tmp_path: Path, stated_scorer: str, recorded: str
) -> None:
    """Refuse an original and a replay by another scorer, and cap a reanalysis."""
    judged = _evaluation(of_bytes(SCORES), digest(recorded))
    changes: dict[str, Any] = {
        "scorer_sha256": digest(stated_scorer),
        "replay": REPLAYED["replay"],
        "artifacts": artefacts(("replay", "replay"), ("scorer", "another scorer")),
    }
    for form in ("original", "replay"):
        document = stated(submitted_as=form, **changes)
        code, report = run(write(tmp_path, document, judged__json=judged))
        affected = [{"name": "another scorer", "sha256": digest("another scorer")}]
        assert code == 5
        assert report["refusals"] == [{"ground": "replay_not_reproduced", "affected": affected}]
    document = stated(submitted_as="reanalysis", **changes)
    code, report = run(write(tmp_path, document, judged__json=judged))
    assert (code, report["eligibility"]["set_by"]) == (0, "mutated_scorer_reanalysis")
    assert report["eligibility"]["ceiling"]["strength"] == "internal_development"


def test_a_scorer_that_only_the_record_names_must_be_listed_for_a_reanalysis(
    tmp_path: Path,
) -> None:
    """Refuse an original at its gate, where a receipt can keep it, and a reanalysis as a fault."""
    judged = _evaluation(of_bytes(SCORES), digest("another scorer"))
    code, report = run(write(tmp_path, SOUND, judged__json=judged))
    affected = [{"name": None, "sha256": digest("another scorer")}]
    assert code == 5
    assert report["refusals"] == [{"ground": "replay_not_reproduced", "affected": affected}]
    code, report = run(write(tmp_path, stated(submitted_as="reanalysis"), judged__json=judged))
    assert (code, report["code"], report["file"]) == (2, "field_state_mismatch", "SUBMISSION")
    assert report["detail"] == f"submission.artifacts does not list scorer {affected[0]['sha256']}"


def test_a_judged_record_of_another_attempt_is_refused_at_its_gate(tmp_path: Path) -> None:
    """Name the record at the seventh gate, and let the gates before it decide as always."""
    judged = encode(attempt("run-6", TRACE))
    seventh = {
        "ground": "attempt_identity_mismatch",
        "affected": [{"name": None, "sha256": of_bytes(judged)}],
    }
    code, report = run(write(tmp_path, SOUND, judged__json=judged))
    assert (code, report["subject_sha256"]) == (5, of_bytes(judged))
    assert report["refusals"] == [seventh]
    document = stated(artifacts__1__carries_target_data=True)
    code, report = run(write(tmp_path, document, judged__json=judged))
    assert [one["ground"] for one in report["refusals"]] == [
        "target_data_present",
        "attempt_identity_mismatch",
    ]
    assert report["refusals"][1] == seventh


def test_a_missing_judged_record_is_no_decision(tmp_path: Path) -> None:
    """Exit 3 and name the file."""
    path = write(tmp_path, SOUND)
    (tmp_path / "judged.json").unlink()
    code, report = run(path)
    assert (code, report["status"], report["file"]) == (3, "unavailable", "judged.json")


def test_an_unsigned_attestation_counts_only_without_an_envelope(tmp_path: Path) -> None:
    """Report the missing signature, and lower the ceiling as for every study without a key."""
    unsigned = {**NO_ENVELOPE, "artifacts__1__attestation__signed": False}
    code, report = run(write(tmp_path, stated(**unsigned)))
    signed = {one["sha256"]: one["signed"] for one in report["attested"]}
    assert (code, signed) == (0, {TRACE: False, SCORER: True})
    assert report["eligibility"]["ceiling"]["strength"] == "development_comparison"


def test_a_link_is_no_artefact(tmp_path: Path) -> None:
    """Refuse a symbolic link and a file with a second name in place of the scores."""
    path = write(tmp_path, SOUND)
    (tmp_path / "scores.csv").rename(tmp_path / "elsewhere.csv")
    (tmp_path / "scores.csv").symlink_to(tmp_path / "elsewhere.csv")
    code, report = run(path)
    assert (code, report["code"], report["file"]) == (2, "not_regular_file", "scores.csv")
    (tmp_path / "scores.csv").unlink()
    os.link(tmp_path / "elsewhere.csv", tmp_path / "scores.csv")
    code, report = run(path)
    assert (code, report["code"], report["file"]) == (2, "not_single_link", "scores.csv")


def test_long_evidence_is_not_held_in_memory(tmp_path: Path) -> None:
    """Read a sparse file of 256 MiB with less than a tenth of that in memory."""
    length = 256 * 1024 * 1024
    zeros = hashlib.sha256()
    for _ in range(256):
        zeros.update(bytes(1024 * 1024))
    document = stated(
        artifacts__0__sha256=zeros.hexdigest(), grants=["grant-long.json", "grant-trace.json"]
    )
    long = {"grant-long__json": encode(grant(zeros.hexdigest()))}
    path = write(tmp_path, document, **long)
    os.truncate(tmp_path / "scores.csv", length)
    with (tmp_path / "scores.csv").open("r+b") as evidence:
        evidence.write(bytes(len(SCORES)))
    tracemalloc.start()
    try:
        code, _ = run(path)
        peak = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()
    assert code == 0
    assert peak < length // 10


def test_evidence_may_be_longer_than_a_record(tmp_path: Path) -> None:
    """Read evidence of 17 MiB, while a grant of that length is refused."""
    length = 17 * 1024 * 1024
    data = bytes(length)
    document = stated(
        artifacts__0__sha256=of_bytes(data), grants=["grant-long.json", "grant-trace.json"]
    )
    path = write(
        tmp_path, document, scores__csv=data, **{"grant-long__json": encode(grant(of_bytes(data)))}
    )
    assert run(path)[0] == 0
    (tmp_path / "grant-long.json").write_bytes(data)
    code, report = run(path)
    assert (code, report["code"], report["file"]) == (2, "document_too_large", "grant-long.json")


@pytest.mark.parametrize(
    ("listed", "detail"),
    [
        ({"grants": ["grant-trace.json", "one.json"]}, "rights_grant"),
        ({"dispositions": ["one.json"]}, "disposition"),
    ],
    ids=["a grant", "a disposition"],
)
def test_a_record_of_another_kind_is_refused(
    tmp_path: Path, listed: dict[str, Any], detail: str
) -> None:
    """Refuse a hypothesis and an edge where a grant or a disposition is needed."""
    joining = edge("frames", digest("one"), digest("two"))
    for other, found in (
        (node("hypothesis"), f"the record is no {detail}"),
        (joining, "the record is an edge and no node"),
    ):
        path = write(tmp_path, stated(**listed), one__json=encode(other))
        assert run(path) == (
            2,
            {
                "status": "refused",
                "code": "endpoint_kind_mismatch",
                "detail": found,
                "file": "one.json",
            },
        )


def test_the_document_is_strict_json_of_bounded_length(tmp_path: Path) -> None:
    """Refuse a repeated member, a float, a document that is no object and one that is too long."""
    path = write(tmp_path, SOUND)
    text = encode(SOUND)
    for data, code in (
        (b'{"attempt_id":"run-7",' + text[1:], "duplicate_key"),
        (text.replace(b'"paired":9', b'"paired":9.0'), "float_not_allowed"),
        (b"[]", "wrong_type"),
        (text + b" " * (16 * 1024 * 1024), "document_too_large"),
    ):
        path.write_bytes(data)
        exit_code, report = run(path)
        assert (exit_code, report["code"], report["file"]) == (2, code, "SUBMISSION")


def test_order_and_layout_change_the_bytes_and_not_the_identity(tmp_path: Path) -> None:
    """Give one identity to every order of the sets and of the members, and to any layout."""
    _, first = run(write(tmp_path, SOUND))
    turned = {name: SOUND[name] for name in reversed(SOUND)}
    turned["artifacts"] = SOUND["artifacts"][::-1]
    turned["grants"] = SOUND["grants"][::-1]
    path = write(tmp_path, SOUND)
    path.write_text(json.dumps(turned, indent=2), encoding="utf-8")
    code, second = run(path)
    assert code == 0
    assert first.pop("full_byte_sha256") != second.pop("full_byte_sha256")
    assert first == second


@pytest.mark.parametrize(
    "at", ["2026-12-27", "2026-12-27T09:00:00+00:00", "2026-02-30T09:00:00Z", "now", ""]
)
def test_the_time_is_a_second_of_utc(tmp_path: Path, at: str) -> None:
    """Call any other form an invalid invocation, and raise it for a caller of the loader."""
    path = write(tmp_path, SOUND)
    assert run(path, at) == (
        4,
        {"status": "invalid_invocation", "code": "invalid_arguments"},
    )
    with pytest.raises(RecordError, match="^invalid_value: at_utc"):
        load_submission(path, at)


def test_a_count_may_be_zero(tmp_path: Path) -> None:
    """Admit a study in which nothing is missing, nobody abstained and no score is zero."""
    counts = {
        "enrolled": 9,
        "observed": 9,
        "missing_acquisition": 0,
        "candidate_abstained": 0,
        "excluded_by_protocol": 0,
        "scored_zero": 0,
        "paired": 9,
        "without_reason": 0,
        "record_sha256": of_bytes(COUNTS),
    }
    assert run(write(tmp_path, stated(cohort=counts)))[0] == 0
    nobody = {**dict.fromkeys(counts, 0), "record_sha256": of_bytes(COUNTS)}
    code, report = run(write(tmp_path, stated(cohort=nobody)))
    assert (code, grounds(report)) == (5, [("cohort_accounting_mismatch", ["counts"])])


def test_every_count_is_read_under_its_own_name(tmp_path: Path) -> None:
    """Read eight different facts of the cohort, so that no two of them can change places."""
    counts: dict[str, Any] = {
        "enrolled": 29,
        "observed": 22,
        "missing_acquisition": 7,
        "candidate_abstained": 5,
        "excluded_by_protocol": 6,
        "scored_zero": 3,
        "paired": 11,
        "without_reason": 1,
        "record_sha256": of_bytes(COUNTS),
    }
    loaded = load_submission(write(tmp_path, stated(cohort=counts)), AT)
    assert {name: getattr(loaded.submission.cohort, name) for name in counts} == counts


def test_evaluator_and_custodian_are_not_confused(tmp_path: Path) -> None:
    """Give the lowest ceiling to an evaluator in the author's seat, and less to its custodian."""
    _, report = run(write(tmp_path, stated(procedure__evaluator="same_seat")))
    assert report["eligibility"]["ceiling"]["strength"] == "internal_development"
    _, report = run(write(tmp_path, stated(procedure__custodian="none_or_author")))
    assert report["eligibility"]["ceiling"]["strength"] == "development_comparison"


@pytest.mark.parametrize(
    ("place", "rule"),
    [
        (1, "author_only_attestation"),
        (3, "base"),
        (4, "author_only_attestation"),
        (5, "author_only_attestation"),
        (6, "author_only_attestation"),
    ],
    ids=["evidence", "the envelope", "the counts", "the scorer", "the replay"],
)
def test_what_scores_rest_on_needs_somebody_beside_the_author(
    tmp_path: Path, place: int, rule: str
) -> None:
    """Derive the lower ceiling from the artefacts, since the document cannot state it."""
    changes = {f"artifacts__{place}__file": None, f"artifacts__{place}__attestation": OF_THE_AUTHOR}
    document = stated(**REPLAYED, **changes)
    code, report = run(write(tmp_path, document))
    vouching = {one["sha256"]: one["attesting_role_id"] for one in report["attested"]}
    assert (code, vouching[document["artifacts"][place]["sha256"]]) == (0, "role-author")
    assert report["eligibility"]["set_by"] == rule
    strength = "prospective_confirmed" if rule == "base" else "internal_development"
    assert report["eligibility"]["ceiling"]["strength"] == strength


def test_a_signed_statement_that_nobody_checked_passes_and_is_named(tmp_path: Path) -> None:
    """Admit with the full ceiling and list the artefacts, also beside one that fails."""
    changes = {f"artifacts__{place}__signed_statement": "unchecked" for place in (0, 5)}
    code, report = run(write(tmp_path, stated(**changes)))
    assert (code, report["eligibility"]["set_by"]) == (0, "base")
    assert report["unchecked_statement_sha256s"] == sorted([of_bytes(SCORES), SCORER])
    failed = stated(**changes, artifacts__1__signed_statement="invalid")
    code, report = run(write(tmp_path, failed))
    assert (code, grounds(report)) == (5, [("custody_invalid", ["trace"])])
    assert report["unchecked_statement_sha256s"] == sorted([of_bytes(SCORES), SCORER])


def test_the_openings_are_counted_and_bounded(tmp_path: Path) -> None:
    """Lower the ceiling for one target opened early, and refuse more targets than a study has."""
    opened = {
        "sealed_until_after_registration": 8,
        "opened_before_registration": 1,
        "missing": 0,
    }
    _, report = run(write(tmp_path, stated(procedure__openings=opened)))
    assert report["eligibility"]["ceiling"]["strength"] == "development_comparison"
    many = {**opened, "missing": 1_000_000}
    code, report = run(write(tmp_path, stated(procedure__openings=many)))
    assert (code, report["code"]) == (2, "invalid_value")
    assert report["detail"] == "submission.procedure.openings counts more than 1000000 targets"


def test_a_reanalysis_with_another_scorer_is_capped(tmp_path: Path) -> None:
    """Derive the changed scorer from the two digests, for a reanalysis alone."""
    code, report = run(write(tmp_path, stated(submitted_as="reanalysis", **RESCORED)))
    assert (code, report["eligibility"]["ceiling"]["strength"]) == (0, "internal_development")
    _, report = run(write(tmp_path, stated(submitted_as="reanalysis")))
    assert report["eligibility"]["ceiling"]["strength"] == "prospective_confirmed"


def test_no_envelope_lowers_the_ceiling(tmp_path: Path) -> None:
    """Derive from the envelope that none was issued."""
    code, report = run(write(tmp_path, stated(**NO_ENVELOPE)))
    assert (code, report["eligibility"]["ceiling"]["strength"]) == (0, "development_comparison")


def test_the_loader_gives_the_submission_or_names_the_file(tmp_path: Path) -> None:
    """Return the typed submission; raise with the name of the file that stops it."""
    path = write(tmp_path, SOUND)
    loaded = load_submission(path, AT)
    assert loaded.names[TRACE] == "trace"
    assert loaded.submission.attempt_id == "run-7"
    assert {one.artifact_sha256 for one in loaded.submission.grants} == {of_bytes(SCORES), TRACE}
    (tmp_path / "grant-trace.json").write_bytes(b"{")
    with pytest.raises(RecordError, match=r"^not_json: grant-trace\.json: ") as refused:
        load_submission(path, AT)
    assert refused.value.code == "not_json"
    (tmp_path / "grant-trace.json").unlink()
    with pytest.raises(FileNotFoundError) as missing:
        load_submission(path, AT)
    assert missing.value.filename == str(tmp_path / "grant-trace.json")


USAGE = """usage: probantia-admission submission decide SUBMISSION AT [SET ...]
AT is the time of the decision, such as 2026-12-27T09:00:00Z. SET is the sealed set of a
planted challenge, whose files are no evidence.
Exit 0 admitted, 5 refused by a gate, 2 no valid submission, 3 unavailable file,
4 invalid invocation.
"""


def test_usage_and_invalid_invocations() -> None:
    """Print the usage for help alone or after the word, and refuse anything else with exit 4."""
    for arguments in (["--help"], ["-h"], ["decide", "--help"], ["decide", "-h"]):
        stream = io.StringIO()
        assert main(arguments, output=stream) == 0
        assert stream.getvalue() == USAGE
    for arguments in ([], ["decide"], ["decide", "one"], ["admit", "one", AT], ["decide", *"abc"]):
        stream = io.StringIO()
        assert main(arguments, output=stream) == 4
        assert json.loads(stream.getvalue()) == {
            "code": "invalid_arguments",
            "status": "invalid_invocation",
        }


def test_a_lost_report_never_looks_like_an_admission(tmp_path: Path) -> None:
    """Raise the codes below 3 to 3 when no report can be written, and keep the others."""
    closed = io.StringIO()
    closed.close()
    full = Path("/dev/full").open("w", encoding="utf-8")
    for output in (closed, full):
        for document, code in ((SOUND, 3), (stated(note="text"), 3), (stated(grants=[]), 5)):
            assert main(["decide", str(write(tmp_path, document)), AT], output=output) == code
    with pytest.raises(OSError, match="No space left"):
        full.close()


#: What the installed command does.
PROCESS = "import sys; from probantia_admission.command import run; sys.exit(run())"


def test_the_installed_command_decides(tmp_path: Path) -> None:
    """Admit and refuse in processes of their own through the project's command."""

    def decide(path: Path) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, "-c", PROCESS, "submission", "decide", str(path), AT],
            env={**os.environ, "PYTHONPATH": str(Path(submission.__file__).parents[1])},
            capture_output=True,
            text=True,
            timeout=300,
            check=False,
        )

    admitted = decide(write(tmp_path, SOUND))
    assert (admitted.returncode, admitted.stderr) == (0, "")
    assert json.loads(admitted.stdout)["admission_status"] == "admitted"
    refused = decide(write(tmp_path, stated(requested_use__audience="public")))
    assert (refused.returncode, refused.stderr) == (5, "")
    assert grounds(json.loads(refused.stdout)) == [
        ("use_not_covered_by_rights", ["scores", "trace"])
    ]


def test_the_main_function_takes_the_arguments_and_the_output_of_its_process() -> None:
    """Call it in a real process without an argument, as the entry point of a console script does."""
    called = subprocess.run(
        [
            sys.executable,
            "-c",
            "import probantia_admission.submission as m; raise SystemExit(m.main())",
            "-h",
        ],
        env={**os.environ, "PYTHONPATH": str(Path(probantia_admission.__file__).parents[1])},
        capture_output=True,
        text=True,
        check=False,
    )
    assert (called.returncode, called.stderr) == (0, "")
    assert called.stdout.startswith("usage: ")
