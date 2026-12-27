# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-ADMISSION — tests of the ten gates
"""Test each gate alone, at its boundary and beside every other gate."""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from dataclasses import replace
from functools import cache
from itertools import combinations, product
from typing import Any, get_args

import pytest

from probantia_admission.ceiling import Procedure, claim_ceiling
from probantia_admission.gates import (
    CitedArtifact,
    Cohort,
    Envelope,
    JudgedRecord,
    Refusal,
    Replay,
    RequestedUse,
    Submission,
    decide,
    refusals,
)
from probantia_admission.payload import Ground, RecordError, RightsGrant


def digest(name: str) -> str:
    """Return a digest that a reader can find by its name."""
    return hashlib.sha256(name.encode()).hexdigest()


def artefact(name: str, attempt: str | None = "run-7", role: Any = "evidence") -> CitedArtifact:
    """Return an artefact without fault, whose bytes were read."""
    return CitedArtifact(
        role=role,
        cited_sha256=digest(name),
        computed_sha256=digest(name),
        attested_by=None,
        attempt_id=attempt,
        disposition="active",
        carries_target_data=False,
        signed_statement="none",
    )


@cache
def artefacts() -> tuple[CitedArtifact, ...]:
    """Return five pieces of evidence without fault, the approval and every cited record."""
    return (
        artefact("forecast"),
        artefact("outcome"),
        artefact("scores"),
        artefact("protocol", attempt=None),
        artefact("frame"),
        artefact("approval", attempt=None, role="approval"),
        artefact("envelope", attempt=None, role="envelope"),
        artefact("counts", role="counts"),
        artefact("scorer", attempt=None, role="scorer"),
        artefact("replay", role="replay"),
    )


def without(*names: str) -> tuple[CitedArtifact, ...]:
    """Return the artefacts except for the named ones."""
    left_out = {digest(name) for name in names}
    return tuple(one for one in artefacts() if one.cited_sha256 not in left_out)


@cache
def evidence() -> tuple[CitedArtifact, ...]:
    """Return the pieces of evidence alone."""
    return artefacts()[:5]


@cache
def use() -> RequestedUse:
    """Return the use that the grants cover."""
    return RequestedUse(
        derivative_scope="summary",
        permitted_use="evaluation",
        audience="internal",
        purpose="forecast review",
    )


@cache
def rights() -> tuple[RightsGrant, ...]:
    """Return one grant for each piece of evidence."""
    return tuple(
        RightsGrant(
            one.cited_sha256,
            "summary",
            "evaluation",
            "internal",
            "forecast review",
            digest("approval"),
        )
        for one in evidence()
    )


@cache
def full_procedure() -> Procedure:
    """Return the procedure with the highest ceiling."""
    return Procedure(
        reference="physical",
        openings=("sealed_until_after_registration",) * 10,
        anchor_tier="external_independent",
        chronology_order="resolved",
        evaluator="distinct_vendor",
        custodian="distinct_vendor",
        envelope_issued=True,
        scores_attested_by_author_only=False,
        reanalysis_with_changed_scorer=False,
    )


@cache
def full_cohort() -> Cohort:
    """Return a cohort in which every target is accounted for."""
    return Cohort(
        record_sha256=digest("counts"),
        enrolled=12,
        observed=11,
        missing_acquisition=1,
        candidate_abstained=1,
        excluded_by_protocol=0,
        scored_zero=0,
        paired=10,
        without_reason=0,
    )


@cache
def sound() -> Submission:
    """Return a submission without fault."""
    return Submission(
        attempt_id="run-7",
        judged=JudgedRecord(
            sha256=digest("judged"), disposition="active", attempt_id="run-7", scorer_sha256=None
        ),
        artifacts=artefacts(),
        envelope=Envelope(state="verified", sha256=digest("envelope"), older_anchor=None),
        requested_use=use(),
        grants=rights(),
        cohort=full_cohort(),
        submitted_as="original",
        scorer_sha256=digest("scorer"),
        frozen_scorer_sha256=digest("scorer"),
        replay=Replay(record_sha256=digest("replay"), agreed=True),
        procedure=full_procedure(),
    )


def with_artefact(name: str, submission: Submission | None = None, **changes: Any) -> Submission:
    """Return a submission in which one artefact differs."""
    before = sound() if submission is None else submission
    return replace(
        before,
        artifacts=tuple(
            replace(one, **changes) if one.cited_sha256 == digest(name) else one
            for one in before.artifacts
        ),
    )


def with_envelope(
    submission: Submission, state: Any, older_anchor: bool | None = None
) -> Submission:
    """Return a submission whose envelope is in another state."""
    return replace(submission, envelope=Envelope(state, digest("envelope"), older_anchor))


# The gates in the order of the contract, each with one fault and the artefact it is about.
FAULTS: dict[str, tuple[Callable[[Submission], Submission], str]] = {
    "target_data_present": (
        lambda sub: with_artefact("outcome", sub, carries_target_data=True),
        "outcome",
    ),
    "custody_invalid": (
        lambda sub: with_artefact("outcome", sub, signed_statement="invalid"),
        "outcome",
    ),
    "custody_stale_without_existence_anchor": (
        lambda sub: with_envelope(sub, "stale", older_anchor=False),
        "envelope",
    ),
    "custody_unavailable_at_admission": (
        lambda sub: with_envelope(sub, "unavailable"),
        "envelope",
    ),
    "withdrawn_active": (
        lambda sub: with_artefact("scores", sub, disposition="withdrawn"),
        "scores",
    ),
    "custody_digest_mismatch": (
        lambda sub: with_artefact("forecast", sub, computed_sha256=digest("other bytes")),
        "forecast",
    ),
    "attempt_identity_mismatch": (
        lambda sub: with_artefact("frame", sub, attempt_id="run-8"),
        "frame",
    ),
    "use_not_covered_by_rights": (
        lambda sub: replace(
            sub,
            grants=tuple(one for one in sub.grants if one.artifact_sha256 != digest("protocol")),
        ),
        "protocol",
    ),
    "cohort_accounting_mismatch": (
        lambda sub: replace(sub, cohort=replace(sub.cohort, without_reason=1)),
        "counts",
    ),
    "replay_not_reproduced": (
        lambda sub: replace(sub, replay=Replay(digest("replay"), agreed=False)),
        "replay",
    ),
}
ORDER = tuple(FAULTS)
# An envelope has one state, so these two faults never meet in one submission.
OF_THE_ENVELOPE = ORDER[2:4]


def faulty(grounds: tuple[str, ...], submission: Submission | None = None) -> Submission:
    """Return a submission with the fault of each ground."""
    changed = sound() if submission is None else submission
    for ground in grounds:
        changed = FAULTS[ground][0](changed)
    return changed


def expected(ground: str) -> tuple[str, tuple[str, ...]]:
    """Return a ground with the one digest that its fault above is about."""
    return ground, (digest(FAULTS[ground][1]),)


def found(submission: Submission) -> list[tuple[str, tuple[str, ...]]]:
    """Return the refusals of a submission as plain values."""
    return [(one.ground, one.affected_sha256s) for one in refusals(submission)]


def ceiling_of(submission: Submission) -> tuple[str, str]:
    """Return strength and deciding rule of an admission; a refusal fails the test."""
    decision = decide(submission)
    assert not isinstance(decision, Refusal), decision.ground
    return decision.ceiling.strength, decision.set_by


def test_a_sound_submission_gets_the_ceiling_of_its_procedure() -> None:
    """Expect no refusal, the highest ceiling and exactly what the calculus says."""
    assert refusals(sound()) == ()
    assert ceiling_of(sound()) == ("prospective_confirmed", "base")
    assert decide(sound()) == claim_ceiling(full_procedure())


def test_the_gates_have_the_grounds_of_the_record_form() -> None:
    """Expect one gate for each ground that a receipt can state, in the same order."""
    assert get_args(Ground.__value__) == ORDER
    assert len(ORDER) == 10


@pytest.mark.parametrize("ground", ORDER)
def test_each_gate_refuses_its_own_fault(ground: str) -> None:
    """Expect the ground and the one artefact of a single fault."""
    assert found(faulty((ground,))) == [expected(ground)]


PAIRS = [pair for pair in combinations(ORDER, 2) if pair != OF_THE_ENVELOPE]


@pytest.mark.parametrize(("first", "second"), PAIRS)
def test_the_earlier_of_two_gates_decides(first: str, second: str) -> None:
    """Expect the ground of the earlier gate, whichever fault came into the submission first."""
    for grounds in ((first, second), (second, first)):
        submission = faulty(grounds)
        assert found(submission) == [expected(first), expected(second)]
        assert decide(submission) == refusals(submission)[0]


def test_every_set_of_faults_is_reported_in_order() -> None:
    """Try all sets of faults, and expect that one more never moves the decision to a later gate."""
    others = [ground for ground in ORDER if ground not in OF_THE_ENVELOPE]
    count = 0
    for envelope, chosen in product((None, *OF_THE_ENVELOPE), product((False, True), repeat=8)):
        grounds = {one for one, taken in zip(others, chosen, strict=True) if taken} | {envelope}
        in_order = tuple(ground for ground in ORDER if ground in grounds)
        submission = faulty(in_order)
        assert found(submission) == [expected(ground) for ground in in_order]
        turned = replace(
            submission, artifacts=submission.artifacts[::-1], grants=submission.grants[::-1]
        )
        assert refusals(turned) == refusals(submission)
        decision = decide(submission)
        if in_order:
            assert isinstance(decision, Refusal)
            assert decision.ground == in_order[0]
        else:
            assert decision == claim_ceiling(full_procedure())
        count += 1
    assert count == 3 * 2**8


def test_a_ground_names_every_artefact_that_it_is_about() -> None:
    """Expect all affected digests in ascending order and none of the others."""
    submission = sound()
    for name in ("forecast", "scores", "protocol"):
        submission = with_artefact(name, submission, disposition="withdrawn")
    names = sorted(digest(name) for name in ("forecast", "scores", "protocol"))
    assert found(submission) == [("withdrawn_active", tuple(names))]


def test_an_envelope_that_does_not_verify_is_refused() -> None:
    """Name the envelope, and nothing else when every statement in the artefacts holds."""
    refused = [("custody_invalid", (digest("envelope"),))]
    assert found(with_envelope(sound(), "invalid")) == refused


def test_a_stale_envelope_passes_when_something_else_shows_its_age() -> None:
    """Expect the full ceiling with an older anchor."""
    older = with_envelope(sound(), "stale", older_anchor=True)
    assert ceiling_of(older) == ("prospective_confirmed", "base")


def without_envelope(submission: Submission) -> Submission:
    """Return a submission from the time before any envelope was issued."""
    return replace(
        submission,
        artifacts=tuple(one for one in submission.artifacts if one.role != "envelope"),
        envelope=Envelope(state="no_envelope", sha256=None, older_anchor=None),
        procedure=replace(submission.procedure, envelope_issued=False),
    )


def test_without_an_envelope_somebody_beside_the_author_must_vouch() -> None:
    """Admit with the transitional cap, and refuse what only the author attests."""
    other = with_artefact("outcome", computed_sha256=None, attested_by="other_person")
    for submission in (sound(), other):
        assert ceiling_of(without_envelope(submission)) == (
            "development_comparison",
            "transitional_pre_key",
        )
    for name in ("outcome", "counts", "scorer", "replay"):
        assert found(without_envelope(attested_by_author(name))) == [
            ("custody_unavailable_at_admission", (digest(name),))
        ]


def attested_by_author(name: str, capped: bool = True) -> Submission:
    """Return a submission with one artefact that only the author attests, and the cap for it."""
    procedure = replace(full_procedure(), scores_attested_by_author_only=capped)
    artifacts = tuple(
        replace(one, computed_sha256=None, attested_by="author")
        if one.cited_sha256 == digest(name)
        else one
        for one in artefacts()
    )
    return replace(sound(), artifacts=artifacts, procedure=procedure)


@pytest.mark.parametrize("name", ["outcome", "counts", "scorer", "replay"])
def test_what_scores_rest_on_needs_somebody_beside_the_author(name: str) -> None:
    """Admit it beneath an envelope with the lowest ceiling, and refuse a procedure without it."""
    assert ceiling_of(attested_by_author(name)) == (
        "internal_development",
        "author_only_attestation",
    )
    with pytest.raises(RecordError) as refused:
        attested_by_author(name, capped=False)
    assert str(refused.value) == (
        "field_state_mismatch: procedure.scores_attested_by_author_only contradicts another fact"
    )


def test_no_score_rests_on_an_approval_or_an_envelope() -> None:
    """Leave the ceiling where it is, and refuse a procedure that states the cap for them."""
    envelope = attested_by_author("envelope", capped=False)
    assert ceiling_of(envelope) == ("prospective_confirmed", "base")
    everything = tuple(sorted(one.cited_sha256 for one in evidence()))
    approval = attested_by_author("approval", capped=False)
    assert found(approval) == [("use_not_covered_by_rights", everything)]
    for name in ("envelope", "approval"):
        with pytest.raises(RecordError, match="scores_attested_by_author_only"):
            attested_by_author(name)


@pytest.mark.parametrize("disposition", ["active", "restored"])
def test_a_restored_artefact_is_judged_afresh(disposition: Any) -> None:
    """Expect of a restored artefact what an active one gets, with a grant and without one."""
    with_grant = with_artefact("scores", disposition=disposition)
    assert found(with_grant) == []
    grants = tuple(one for one in rights() if one.artifact_sha256 != digest("scores"))
    assert found(replace(with_grant, grants=grants)) == [
        ("use_not_covered_by_rights", (digest("scores"),))
    ]


@pytest.mark.parametrize(
    ("disposition", "ground"),
    [("withdrawn", "withdrawn_active"), ("superseded", "attempt_identity_mismatch")],
)
def test_the_judged_record_is_held_to_its_owner(disposition: Any, ground: str) -> None:
    """Name the record beside a withdrawn or replaced artefact, and pass a restored one."""
    judged = replace(sound().judged, disposition=disposition)
    alone = replace(sound(), judged=judged)
    assert found(alone) == [(ground, (digest("judged"),))]
    names = tuple(sorted((digest("judged"), digest("scores"))))
    assert found(with_artefact("scores", alone, disposition=disposition)) == [(ground, names)]
    assert found(replace(sound(), judged=replace(judged, disposition="restored"))) == []


def test_a_judged_record_of_another_attempt_is_refused() -> None:
    """Name the record once, beside an artefact of another attempt, and pass an evaluation."""
    ground = "attempt_identity_mismatch"
    judged = replace(sound().judged, attempt_id="run-8")
    other = replace(sound(), judged=judged)
    assert found(other) == [(ground, (digest("judged"),))]
    replaced = replace(other, judged=replace(judged, disposition="superseded"))
    assert found(replaced) == [(ground, (digest("judged"),))]
    names = tuple(sorted((digest("judged"), digest("frame"))))
    assert found(with_artefact("frame", other, attempt_id="run-9")) == [(ground, names)]
    assert found(replace(sound(), judged=evaluated("scorer"))) == []


@pytest.mark.parametrize("name", ["outcome", "approval", "envelope", "counts", "scorer", "replay"])
def test_a_signed_statement_that_fails_is_never_hidden(name: str) -> None:
    """Name the artefact whatever the envelope says, and pass every other result of the check."""
    failed = with_artefact(name, signed_statement="invalid")
    ground = "custody_invalid"
    assert found(failed) == [(ground, (digest(name),))]
    both = tuple(sorted({digest(name), digest("envelope")}))
    assert found(with_envelope(failed, "invalid")) == [(ground, both)]
    assert found(with_envelope(failed, "unavailable")) == [
        (ground, (digest(name),)),
        ("custody_unavailable_at_admission", (digest("envelope"),)),
    ]
    for word in ("verified", "unchecked"):
        assert found(with_artefact(name, signed_statement=word)) == []


def test_a_signed_statement_may_fail_without_an_envelope() -> None:
    """Refuse it before anybody asks who vouches for the bytes."""
    failed = without_envelope(with_artefact("scores", signed_statement="invalid"))
    assert found(failed) == [("custody_invalid", (digest("scores"),))]


def test_bytes_that_stay_with_their_owner_are_no_mismatch() -> None:
    """Pass a digest that another person attests, because there are no bytes to compare."""
    submission = with_artefact("outcome", computed_sha256=None, attested_by="other_person")
    assert found(submission) == []


def test_an_artefact_belongs_to_the_attempt_or_to_none() -> None:
    """Refuse a replaced artefact and one of another attempt; a protocol belongs to no attempt."""
    assert found(with_artefact("protocol", attempt_id="run-7")) == []
    assert found(with_artefact("protocol", attempt_id="run-70")) == [
        ("attempt_identity_mismatch", (digest("protocol"),))
    ]
    assert found(with_artefact("forecast", disposition="superseded")) == [
        ("attempt_identity_mismatch", (digest("forecast"),))
    ]


@pytest.mark.parametrize("field", ["derivative_scope", "permitted_use", "audience", "purpose"])
def test_a_grant_covers_exactly_the_use_it_names(field: str) -> None:
    """Refuse every artefact when the request differs in one field, and one when its grant does."""
    changed: dict[str, Any] = {field: "public"}
    everything = tuple(sorted(one.cited_sha256 for one in evidence()))
    asked = replace(sound(), requested_use=replace(use(), **changed))
    assert found(asked) == [("use_not_covered_by_rights", everything)]
    narrowed = (replace(rights()[0], **changed), *rights()[1:])
    assert found(replace(sound(), grants=narrowed)) == [
        ("use_not_covered_by_rights", (digest("forecast"),))
    ]
    assert found(replace(sound(), grants=(*narrowed, rights()[0]))) == []


def test_the_rights_of_earlier_bytes_do_not_cover_revised_ones() -> None:
    """Refuse a repaired forecast that comes with the grant of the forecast before it."""
    revised = replace(sound(), artifacts=(artefact("revised forecast"), *without("forecast")))
    assert found(revised) == [("use_not_covered_by_rights", (digest("revised forecast"),))]


def test_a_grant_counts_only_with_its_approval() -> None:
    """Refuse all evidence without the approval, and with one whose bytes nobody here has read."""
    refused = [("use_not_covered_by_rights", tuple(sorted(one.cited_sha256 for one in evidence())))]
    assert found(replace(sound(), artifacts=without("approval"))) == refused
    unread = with_artefact("approval", computed_sha256=None, attested_by="other_person")
    assert found(unread) == refused


def test_an_approval_that_no_grant_refers_to_is_an_artefact_without_rights() -> None:
    """Name it, because a piece of evidence could otherwise be listed as one."""
    other = artefact("another approval", attempt=None, role="approval")
    assert found(replace(sound(), artifacts=(*artefacts(), other))) == [
        ("use_not_covered_by_rights", (digest("another approval"),))
    ]


def test_evidence_does_not_approve_itself() -> None:
    """Refuse grants that refer to a piece of evidence as their approval."""
    grants = tuple(replace(one, approving_reference=digest("scores")) for one in rights())
    everything = tuple(sorted(one.cited_sha256 for one in evidence()))
    without_approval = replace(sound(), artifacts=without("approval"), grants=grants)
    assert found(without_approval) == [("use_not_covered_by_rights", everything)]


@pytest.mark.parametrize("name", ["counts", "scorer"])
def test_only_evidence_needs_a_grant(name: str) -> None:
    """Pass a cited record that no grant names, and no grant that refers to it as an approval."""
    grants = tuple(replace(one, approving_reference=digest(name)) for one in rights())
    everything = (*(one.cited_sha256 for one in evidence()), digest("approval"))
    assert found(replace(sound(), grants=grants)) == [
        ("use_not_covered_by_rights", tuple(sorted(everything)))
    ]


@pytest.mark.parametrize("name", ["approval", "envelope", "counts", "scorer", "replay"])
def test_every_record_is_held_to_its_bytes_its_owner_and_its_attempt(name: str) -> None:
    """Refuse one with other bytes, a withdrawn one and one of another attempt, like evidence."""
    for changes, ground in (
        ({"carries_target_data": True}, "target_data_present"),
        ({"disposition": "withdrawn"}, "withdrawn_active"),
        ({"computed_sha256": digest("other bytes")}, "custody_digest_mismatch"),
        ({"attempt_id": "run-8"}, "attempt_identity_mismatch"),
        ({"disposition": "superseded"}, "attempt_identity_mismatch"),
    ):
        assert found(with_artefact(name, **changes)) == [(ground, (digest(name),))]


@pytest.mark.parametrize(
    "counts",
    [
        {"enrolled": 13},
        {"enrolled": 11},
        {"observed": 12, "missing_acquisition": 0},
        {"missing_acquisition": 0, "candidate_abstained": 2},
        {"missing_acquisition": 0, "enrolled": 11, "candidate_abstained": 2},
        {"candidate_abstained": 0},
        {"candidate_abstained": 2, "paired": 9},
        {"candidate_abstained": 0, "paired": 11},
        {"excluded_by_protocol": 1},
        {"excluded_by_protocol": 2, "candidate_abstained": 0},
        {"excluded_by_protocol": 1, "paired": 9},
        {"scored_zero": 11},
        {"without_reason": 1},
    ],
)
def test_counts_that_do_not_add_up_are_refused(counts: dict[str, Any]) -> None:
    """Refuse one target too many or too few in every sum, and a target without a reason."""
    submission = replace(sound(), cohort=replace(full_cohort(), **counts))
    assert found(submission) == [("cohort_accounting_mismatch", (digest("counts"),))]


@pytest.mark.parametrize(
    "counts",
    [
        {"scored_zero": 10},
        {"enrolled": 11, "missing_acquisition": 0},
        {"enrolled": 11, "observed": 10, "candidate_abstained": 0},
        {"enrolled": 19, "missing_acquisition": 8},
        {"candidate_abstained": 0, "excluded_by_protocol": 1},
        {"enrolled": 21, "observed": 20, "excluded_by_protocol": 9},
    ],
)
def test_counts_that_add_up_pass(counts: dict[str, Any]) -> None:
    """Pass a cohort in which every score is zero, none is missing, or some are excluded."""
    assert found(replace(sound(), cohort=replace(full_cohort(), **counts))) == []


@pytest.mark.parametrize("openings", [9, 11])
def test_every_scored_target_has_an_opening(openings: int) -> None:
    """Refuse a procedure that says nothing of a scored target, or speaks of one too many."""
    procedure = replace(full_procedure(), openings=full_procedure().openings[:1] * openings)
    assert found(replace(sound(), procedure=procedure)) == [
        ("cohort_accounting_mismatch", (digest("counts"),))
    ]


@pytest.mark.parametrize(
    "counts",
    [
        {"candidate_abstained": 11, "paired": 0},
        {"candidate_abstained": 0, "excluded_by_protocol": 11, "paired": 0},
        {"observed": 0, "missing_acquisition": 12, "candidate_abstained": 0, "paired": 0},
    ],
    ids=["every forecast withheld", "every target excluded", "no outcome acquired"],
)
def test_a_study_that_scored_no_target_is_judged_by_the_enrolled_ones(
    counts: dict[str, Any],
) -> None:
    """Admit it with the opening of every enrolled target, and refuse any other number of them."""
    cohort = replace(full_cohort(), **counts)
    refused = [("cohort_accounting_mismatch", (digest("counts"),))]
    for openings in range(1, 14):
        procedure = replace(full_procedure(), openings=full_procedure().openings[:1] * openings)
        submission = replace(sound(), cohort=cohort, procedure=procedure)
        assert found(submission) == ([] if openings == cohort.enrolled else refused)
        assert found(replace(submission, cohort=replace(cohort, scored_zero=1))) == refused


def test_a_study_without_any_target_is_refused() -> None:
    """Refuse counts that are all zero, although they add up."""
    nobody = Cohort(digest("counts"), 0, 0, 0, 0, 0, 0, 0, 0)
    procedure = replace(full_procedure(), openings=full_procedure().openings[:1])
    assert found(replace(sound(), cohort=nobody, procedure=procedure)) == [
        ("cohort_accounting_mismatch", (digest("counts"),))
    ]


def evaluated(scorer: str) -> JudgedRecord:
    """Return the record of an evaluation by some scorer."""
    return JudgedRecord(digest("judged"), "active", None, digest(scorer))


def rescored(name: str) -> Submission:
    """Return a submission that was scored by another scorer than the frozen one."""
    listed = (*artefacts(), artefact(name, attempt=None, role="scorer"))
    return replace(sound(), scorer_sha256=digest(name), artifacts=listed)


def test_only_a_reanalysis_may_change_the_scorer() -> None:
    """Refuse an original and a replay with another scorer, and cap a reanalysis."""
    changed = rescored("other scorer")
    refused = [("replay_not_reproduced", (digest("other scorer"),))]
    assert found(changed) == refused
    assert found(replace(changed, submitted_as="replay")) == refused
    reanalysis = replace(
        changed,
        submitted_as="reanalysis",
        procedure=replace(full_procedure(), reanalysis_with_changed_scorer=True),
    )
    assert ceiling_of(reanalysis) == ("internal_development", "mutated_scorer_reanalysis")


def test_the_scorer_that_a_judged_evaluation_names_counts_too() -> None:
    """Refuse it beside the stated one, listed or not, and cap a reanalysis that lists it."""
    ground = "replay_not_reproduced"
    judged = evaluated("other scorer")
    recorded = replace(sound(), judged=judged)
    for form in ("original", "replay"):
        assert found(replace(recorded, submitted_as=form)) == [(ground, (digest("other scorer"),))]
    both = replace(rescored("third scorer"), judged=judged)
    names = tuple(sorted((digest("other scorer"), digest("third scorer"))))
    assert found(both) == [(ground, names)]
    procedure = replace(full_procedure(), reanalysis_with_changed_scorer=True)
    listed = (*artefacts(), artefact("other scorer", attempt=None, role="scorer"))
    assert found(replace(recorded, artifacts=listed)) == [(ground, (digest("other scorer"),))]
    reanalysis = replace(recorded, submitted_as="reanalysis", procedure=procedure, artifacts=listed)
    assert ceiling_of(reanalysis) == ("internal_development", "mutated_scorer_reanalysis")
    with pytest.raises(RecordError, match="does not list scorer"):
        replace(reanalysis, artifacts=artefacts())


def test_a_replay_that_disagrees_is_refused_in_every_form() -> None:
    """Name the replay beside a changed scorer, and refuse a reanalysis that does not repeat."""
    disagreeing = replace(sound(), replay=Replay(digest("replay"), agreed=False))
    both = replace(rescored("other scorer"), replay=disagreeing.replay)
    names = tuple(sorted((digest("replay"), digest("other scorer"))))
    assert found(both) == [("replay_not_reproduced", names)]
    assert found(replace(disagreeing, submitted_as="reanalysis")) == [
        ("replay_not_reproduced", (digest("replay"),))
    ]
    assert found(replace(sound(), replay=None, artifacts=without("replay"))) == []


def listing(*others: CitedArtifact, left_out: str = "") -> Submission:
    """Return a submission that lists further artefacts or one less."""
    return replace(sound(), artifacts=(*without(left_out), *others))


UNLISTED: list[tuple[Callable[[], object], str]] = [
    *(
        (lambda name=name: listing(left_out=name), f"does not list {name} {digest(name)}")
        for name in ("envelope", "counts", "scorer", "replay")
    ),
    (
        lambda: replace(sound(), frozen_scorer_sha256=digest("frozen scorer")),
        f"does not list scorer {digest('frozen scorer')}",
    ),
    (
        lambda: with_artefact("counts", role="evidence"),
        f"does not list counts {digest('counts')}",
    ),
    *(
        (
            lambda role=role: listing(artefact("another", role=role)),
            f"lists {role} {digest('another')}, which nothing cites",
        )
        for role in ("envelope", "counts", "scorer", "replay")
    ),
    (
        lambda: replace(sound(), replay=None),
        f"lists replay {digest('replay')}, which nothing cites",
    ),
    (
        lambda: with_artefact("scores", role="scorer"),
        f"lists scorer {digest('scores')}, which nothing cites",
    ),
]


@pytest.mark.parametrize(("change", "message"), UNLISTED)
def test_the_artefacts_are_exactly_what_the_submission_cites(
    change: Callable[[], object], message: str
) -> None:
    """Refuse a cited record without its artefact and an artefact that nothing cites."""
    with pytest.raises(RecordError) as refused:
        change()
    assert str(refused.value) == f"field_state_mismatch: submission.artifacts {message}"


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (lambda: replace(sound(), artifacts=()), "empty_set: submission.artifacts has no evidence"),
        (
            lambda: replace(sound(), artifacts=artefacts()[5:]),
            "empty_set: submission.artifacts has no evidence",
        ),
        (
            lambda: replace(sound(), artifacts=(*artefacts(), artefacts()[0])),
            "duplicate_occurrence: submission.artifacts names one twice",
        ),
        (
            lambda: replace(sound(), submitted_as="replay", replay=None),
            "field_state_mismatch: submission.replay contradicts another fact",
        ),
        (
            lambda: replace(sound(), procedure=replace(full_procedure(), envelope_issued=False)),
            "field_state_mismatch: procedure.envelope_issued contradicts another fact",
        ),
        (
            lambda: replace(sound(), envelope=Envelope("no_envelope", None, None)),
            "field_state_mismatch: procedure.envelope_issued contradicts another fact",
        ),
        (
            lambda: replace(
                sound(), procedure=replace(full_procedure(), reanalysis_with_changed_scorer=True)
            ),
            "field_state_mismatch: procedure.reanalysis_with_changed_scorer contradicts "
            "another fact",
        ),
        (
            lambda: replace(
                sound(), submitted_as="reanalysis", scorer_sha256=digest("other scorer")
            ),
            "field_state_mismatch: procedure.reanalysis_with_changed_scorer contradicts "
            "another fact",
        ),
        (
            lambda: replace(
                sound(), procedure=replace(full_procedure(), scores_attested_by_author_only=True)
            ),
            "field_state_mismatch: procedure.scores_attested_by_author_only contradicts "
            "another fact",
        ),
        (
            lambda: with_artefact("scores", computed_sha256=None),
            "field_state_mismatch: artifact.attested_by contradicts another fact",
        ),
        (
            lambda: with_artefact("scores", attested_by="author"),
            "field_state_mismatch: artifact.attested_by contradicts another fact",
        ),
        (
            lambda: replace(sound().judged, scorer_sha256=digest("scorer")),
            "field_state_mismatch: judged.scorer_sha256 contradicts another fact",
        ),
        (
            lambda: replace(sound().judged, attempt_id=None),
            "field_state_mismatch: judged.scorer_sha256 contradicts another fact",
        ),
        (
            lambda: Envelope("verified", None, None),
            "field_state_mismatch: envelope.sha256 contradicts another fact",
        ),
        (
            lambda: Envelope("no_envelope", digest("envelope"), None),
            "field_state_mismatch: envelope.sha256 contradicts another fact",
        ),
        (
            lambda: Envelope("stale", digest("envelope"), None),
            "field_state_mismatch: envelope.older_anchor contradicts another fact",
        ),
        (
            lambda: Envelope("invalid", digest("envelope"), True),
            "field_state_mismatch: envelope.older_anchor contradicts another fact",
        ),
    ],
)
def test_a_submission_does_not_contradict_itself(
    change: Callable[[], object], message: str
) -> None:
    """Refuse facts that cannot hold together before any gate looks at them."""
    with pytest.raises(RecordError) as refused:
        change()
    assert str(refused.value) == message


UNKNOWN: list[tuple[Callable[[], object], str, object]] = [
    (lambda: artefacts()[0], "role", "scores"),
    (lambda: artefacts()[0], "attested_by", "nobody"),
    (lambda: artefacts()[0], "disposition", "Withdrawn"),
    (lambda: artefacts()[0], "disposition", None),
    (lambda: sound().judged, "disposition", "Withdrawn"),
    (lambda: artefacts()[0], "carries_target_data", None),
    (lambda: artefacts()[0], "carries_target_data", 0),
    (lambda: artefacts()[0], "signed_statement", "valid"),
    (lambda: artefacts()[0], "signed_statement", None),
    (lambda: sound().envelope, "state", "valid"),
    (lambda: sound().envelope, "older_anchor", 1),
    (lambda: sound().replay, "agreed", 1),
    (lambda: sound(), "submitted_as", "copy"),
]


@pytest.mark.parametrize(("facts", "field", "value"), UNKNOWN)
def test_an_unknown_word_never_passes_for_a_harmless_one(
    facts: Callable[[], Any], field: str, value: object
) -> None:
    """Refuse a value that a caller without a type checker could pass, and name its field."""
    changes: dict[str, Any] = {field: value}
    sound_facts = facts()
    with pytest.raises(RecordError) as refused:
        replace(sound_facts, **changes)
    assert refused.value.code == "invalid_value"
    assert refused.value.detail.endswith(f".{field} has an unknown value")


@pytest.mark.parametrize(
    ("facts", "field"),
    [
        (lambda: artefacts()[0], "cited_sha256"),
        (lambda: artefacts()[0], "computed_sha256"),
        (lambda: sound().judged, "sha256"),
        (lambda: evaluated("scorer"), "scorer_sha256"),
        (lambda: sound().envelope, "sha256"),
        (lambda: full_cohort(), "record_sha256"),
        (lambda: sound().replay, "record_sha256"),
        (lambda: sound(), "scorer_sha256"),
        (lambda: sound(), "frozen_scorer_sha256"),
    ],
)
def test_a_digest_has_one_form(facts: Callable[[], Any], field: str) -> None:
    """Refuse a digest that is too short, too long, in capitals, with a line feed or no text."""
    good = digest("forecast")
    for value in (good[:-1], good + "0", good.upper(), good + "\n", good.encode()):
        changes: dict[str, Any] = {field: value}
        with pytest.raises(RecordError, match=rf"^invalid_value: \w+\.{field} is no SHA-256"):
            replace(facts(), **changes)


@pytest.mark.parametrize(
    ("facts", "field"),
    [
        (lambda: use(), "derivative_scope"),
        (lambda: use(), "permitted_use"),
        (lambda: use(), "audience"),
        (lambda: use(), "purpose"),
        (lambda: sound(), "attempt_id"),
        (lambda: artefacts()[0], "attempt_id"),
        (lambda: sound().judged, "attempt_id"),
    ],
)
def test_a_use_and_an_attempt_have_a_name(facts: Callable[[], Any], field: str) -> None:
    """Refuse a blank text and a value that is no text, which an equally blank grant would match."""
    for value in ("", " \t", "\ufeff", 7, b"run-7"):
        changes: dict[str, Any] = {field: value}
        with pytest.raises(RecordError, match=rf"^invalid_value: \w+\.{field} is no text$"):
            replace(facts(), **changes)


@pytest.mark.parametrize(
    ("facts", "field"), [(lambda: use(), "purpose"), (lambda: sound(), "attempt_id")]
)
def test_only_an_artefact_may_state_no_attempt(facts: Callable[[], Any], field: str) -> None:
    """Refuse a use without a purpose and a submission without an attempt."""
    changes: dict[str, Any] = {field: None}
    with pytest.raises(RecordError, match=r"^invalid_value: \w+\.\w+ is no text$"):
        replace(facts(), **changes)


@pytest.mark.parametrize(
    "field",
    [
        "enrolled",
        "observed",
        "missing_acquisition",
        "candidate_abstained",
        "excluded_by_protocol",
        "scored_zero",
        "paired",
        "without_reason",
    ],
)
def test_a_count_is_a_whole_number_from_zero(field: str) -> None:
    """Accept zero as a count, and refuse a negative number, a truth value, a fraction and text."""
    zero: dict[str, Any] = {field: 0}
    assert getattr(replace(full_cohort(), **zero), field) == 0
    for value in (-1, True, 1.0, "1", None):
        changes: dict[str, Any] = {field: value}
        with pytest.raises(RecordError, match=rf"^invalid_value: cohort\.{field} is no count$"):
            replace(full_cohort(), **changes)
