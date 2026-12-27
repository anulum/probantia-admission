# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-ADMISSION — tests of the loop outcome
"""Test the three invariants of a loop outcome alone, at their boundaries and together."""

from __future__ import annotations

from dataclasses import replace
from itertools import combinations
from typing import Any

import pytest

from probantia_admission.outcome import LoopOutcome, diagnostics
from probantia_admission.payload import (
    ADMISSION_STATUSES,
    GROUNDS,
    AdmissionStatus,
    DomainRecord,
    RecordError,
    VerdictRef,
)

VERDICT = VerdictRef(
    record=DomainRecord("beta-domain", "beta.result.v1", "a" * 64, "b" * 64),
    pointer="/verdict",
    verdict="FAIL",
    scope="one device",
    authority="beta-domain",
)
# Each invariant with one change that breaks it and the field that the finding names.
FAULTS: dict[str, tuple[dict[str, Any], str]] = {
    "domain_verdict_altered": (
        {"domain_verdict": replace(VERDICT, verdict="PASS")},
        "domain_verdict",
    ),
    "domain_update_authority": ({"owner_update": "accepted_by_owner"}, "owner_update"),
    "refusal_ground_not_closed": ({"ground": "the rights are missing"}, "ground"),
}
AGREED_ORDER = tuple(FAULTS)
SETS = [chosen for size in range(4) for chosen in combinations(AGREED_ORDER, size)]


def outcome_with(**changes: Any) -> LoopOutcome:
    """Return an outcome that keeps the three invariants, with some of its fields changed."""
    sound = LoopOutcome(
        domain_verdict=VERDICT,
        loop_status="refused",
        ground="use_not_covered_by_rights",
        owner_update="none",
        proposal_sha256=None,
        stated_by_owner=False,
        owner_decision_sha256=None,
    )
    return replace(sound, **changes)


def found(outcome: LoopOutcome) -> list[tuple[str, str]]:
    """Return the findings on an outcome as plain values."""
    return [(one.code, one.field) for one in diagnostics(outcome, original=VERDICT)]


@pytest.mark.parametrize("broken", SETS, ids="-".join)
def test_every_set_of_broken_invariants_is_reported_in_the_agreed_order(
    broken: tuple[str, ...],
) -> None:
    """Break none, one, two or all three, and expect exactly these in the order of the list."""
    changes = {name: value for code in broken for name, value in FAULTS[code][0].items()}
    assert found(outcome_with(**changes)) == [(code, FAULTS[code][1]) for code in broken]


@pytest.mark.parametrize(
    "change",
    [
        {"verdict": "PASS"},
        {"verdict": "fail"},
        {"verdict": "FAIL "},
        {"scope": "every device"},
        {"authority": "gamma-domain"},
        {"pointer": "/other"},
        {"record": replace(VERDICT.record, canonical_sha256="c" * 64)},
        {"record": replace(VERDICT.record, full_byte_sha256="c" * 64)},
    ],
)
def test_a_verdict_is_carried_whole(change: dict[str, Any]) -> None:
    """Refuse another word, scope, authority or source, and a word that was only tidied."""
    outcome = outcome_with(domain_verdict=replace(VERDICT, **change))
    assert found(outcome) == [("domain_verdict_altered", "domain_verdict")]


@pytest.mark.parametrize("stated_by_owner", [False, True])
@pytest.mark.parametrize("decision", [None, "d" * 64])
@pytest.mark.parametrize("proposal", [None, "e" * 64])
@pytest.mark.parametrize(
    "update",
    [
        "none",
        "proposal_pending_owner_decision",
        "accepted_by_owner",
        "rejected_by_owner",
        "accepted",
        "",
    ],
)
def test_only_the_owner_answers_a_proposal(
    update: str, proposal: str | None, decision: str | None, *, stated_by_owner: bool
) -> None:
    """Try every state with and without the owner, a proposal and a decision to cite."""
    outcome = outcome_with(
        owner_update=update,
        proposal_sha256=proposal,
        owner_decision_sha256=decision,
        stated_by_owner=stated_by_owner,
    )
    holds = {
        "none": proposal is None and decision is None,
        "proposal_pending_owner_decision": proposal is not None and decision is None,
        "accepted_by_owner": bool(proposal and decision and stated_by_owner),
        "rejected_by_owner": bool(proposal and decision and stated_by_owner),
    }.get(update, False)
    assert found(outcome) == ([] if holds else [("domain_update_authority", "owner_update")])


@pytest.mark.parametrize("ground", GROUNDS)
def test_each_ground_belongs_to_a_refusal_only(ground: str) -> None:
    """Accept every ground of a refusal, and refuse it beside every other status."""
    for status in ADMISSION_STATUSES:
        expected = [] if status == "refused" else [("refusal_ground_not_closed", "ground")]
        assert found(outcome_with(loop_status=status, ground=ground)) == expected


@pytest.mark.parametrize("ground", [None, "", "withdrawn", "Custody_invalid", "custody_invalid "])
def test_a_refusal_without_a_closed_ground_is_malformed(ground: str | None) -> None:
    """Refuse a refusal without a ground and one with a word that is close to a ground."""
    assert found(outcome_with(ground=ground)) == [("refusal_ground_not_closed", "ground")]


@pytest.mark.parametrize("status", ["admitted", "pending", "not_submitted"])
def test_the_other_statuses_need_no_ground(status: AdmissionStatus) -> None:
    """Accept them without a ground."""
    assert found(outcome_with(loop_status=status, ground=None)) == []


@pytest.mark.parametrize("status", ["received", "Refused", "", None])
def test_a_status_that_no_loop_gives_is_refused(status: Any) -> None:
    """Refuse the word of an older report and what is no status at all."""
    with pytest.raises(RecordError) as refused:
        outcome_with(loop_status=status, ground=None)
    assert str(refused.value) == "invalid_value: outcome.loop_status has an unknown value"
