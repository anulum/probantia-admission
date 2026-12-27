# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-ADMISSION — the cases of the conformance package of the claim ceiling
"""State the cases of the conformance package ``claim-ceiling-procedure`` and decide each of them.

A case is an input in the profile ``claim-ceiling-input.v1``. :func:`expected` turns it into the facts of a submission,
lets the package decide and states the decision in the profile ``claim-ceiling-output.v1``. The written cases lie in
``conformance_cases.json``; the rows of the base table and the pairs of gates are built here.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from itertools import combinations, product

from probantia_admission._record_form import Members
from probantia_admission._strict_json import JsonValue, parse_strict
from probantia_admission.ceiling import (
    CUSTODIANS,
    EVALUATORS,
    OPENINGS,
    ORDERS,
    Custodian,
    Evaluator,
    Opening,
    Procedure,
    claim_ceiling,
)
from probantia_admission.gates import (
    ARTIFACT_STATES,
    ENVELOPE_STATES,
    SUBMISSION_FORMS,
    ArtifactRole,
    CitedArtifact,
    Cohort,
    Envelope,
    EnvelopeState,
    JudgedRecord,
    Refusal,
    Replay,
    RequestedUse,
    Submission,
    decide,
)
from probantia_admission.payload import (
    ANCHOR_TIERS,
    CLAIM_REFERENCES,
    GROUNDS,
    AnchorTier,
    Ground,
    RecordError,
    RightsGrant,
)

type Input = dict[str, JsonValue]

CASES = "conformance_cases.json"
MAX_CASES_BYTES = 1_048_576
_ARTEFACT, _APPROVAL, _ENVELOPE, _COUNTS, _JUDGED = (letter * 64 for letter in "abecd")
_SCORER, _REPLAY, _OTHER = (letter * 64 for letter in "570")
_USE = RequestedUse("none", "evaluation", "internal", "review")
_GRANT = RightsGrant(_ARTEFACT, "none", "evaluation", "internal", "review", _APPROVAL)

# What an input means that does not state a member. The last two members change nothing.
_NOT_STATED: Input = {
    "chronology_order": "resolved",
    "layer1_custody": "verified",
    "existence_anchor_before_key_expiry": None,
    "disposition": "active",
    "restore_with_current_rights": True,
    "gate_conditions": [],
    "score_digest_attested_only_by_author": False,
    "counts": None,
    "cohort_targets": None,
    "submitted_as": "original",
    "scorer_pin_matches_frozen": True,
    "key_state": None,
    "supersedes_record": None,
}
_ENVELOPE_CONDITIONS: dict[Ground, EnvelopeState] = {
    "custody_invalid": "invalid",
    "custody_stale_without_existence_anchor": "stale",
    "custody_unavailable_at_admission": "unavailable",
}
# The words that name a value or a gate inside the name of a case.
_OPENING_WORDS: dict[str, Opening] = {
    "opened": "opened_before_registration",
    "sealed": "sealed_until_after_registration",
    "no-opening": "missing",
}
_TIER_WORDS: dict[str, AnchorTier] = {
    "author-clock": "author_clock",
    "hub-same-host": "same_host_hub_sequence",
    "isolated": "isolated_internal_anchor",
    "external": "external_independent",
}
_EVALUATOR_WORDS: dict[str, Evaluator] = {
    "same-seat": "same_seat",
    "other-seat": "distinct_seat_same_vendor",
    "other-vendor": "distinct_vendor",
}
_CUSTODIAN_WORDS: dict[str, Custodian] = {
    "none": "none_or_author",
    "other-seat": "distinct_seat_same_vendor",
    "other-vendor": "distinct_vendor",
}
_GATE_WORDS: dict[Ground, str] = {
    "target_data_present": "target-data",
    "custody_invalid": "invalid-envelope",
    "custody_stale_without_existence_anchor": "stale-envelope",
    "custody_unavailable_at_admission": "unavailable-envelope",
    "withdrawn_active": "withdrawal",
    "custody_digest_mismatch": "other-bytes",
    "attempt_identity_mismatch": "other-attempt",
    "use_not_covered_by_rights": "uncovered-use",
    "cohort_accounting_mismatch": "miscounted-cohort",
    "replay_not_reproduced": "failed-replay",
}


@dataclass(frozen=True, slots=True)
class Case:
    """One case of the package.

    Attributes
    ----------
    name : str
        The last part of the fixture's identifier.
    stated : dict
        The input in the profile ``claim-ceiling-input.v1``.
    description : str or None
        What the case shows; a row of a table has none.
    """

    name: str
    stated: Input
    description: str | None = None


@dataclass(frozen=True, slots=True)
class Family:
    """The cases that show one rule.

    Attributes
    ----------
    name : str
        The middle part of the fixtures' identifiers.
    title : str
        What the family is about.
    cases : tuple of Case
        The cases, in the order of the package.
    table : str or None
        The name of the table that holds the cases; a family without one has a file for each case.
    """

    name: str
    title: str
    cases: tuple[Case, ...]
    table: str | None = None


def _condition(value: JsonValue, where: str) -> Ground:
    return Members({where: value}, "input").choice(where, GROUNDS)


def _target(value: JsonValue, where: str) -> Opening:
    entry = Members(value, where)
    entry.text("target_id")
    opening = entry.choice("opening", OPENINGS)
    entry.close()
    return opening


def _counts(value: JsonValue, where: str) -> Cohort:
    entry = Members(value, where)
    cohort = Cohort(
        record_sha256=_COUNTS,
        enrolled=entry.count("enrolled", 0),
        observed=entry.count("observed", 0),
        missing_acquisition=entry.count("missing_acquisition", 0),
        candidate_abstained=entry.count("candidate_abstained", 0),
        excluded_by_protocol=0,
        scored_zero=entry.count("scored_zero", 0),
        paired=entry.count("paired", 0),
        without_reason=0,
    )
    entry.close()
    return cohort


def _cohort(entry: Members, miscounted: bool) -> tuple[Cohort, tuple[Opening, ...]]:
    """Return the counts and the openings; an input without counts scored every target."""
    opening = entry.choice("opening", OPENINGS)
    counts = entry.maybe("counts", lambda name: entry.part(name, _counts))
    targets = entry.maybe("cohort_targets", lambda name: entry.members(name, _target, minimum=1))
    if counts is not None:
        return counts, (opening,) * max(1, counts.paired or counts.enrolled)
    openings = targets or (opening,)
    scored = len(openings)
    enrolled = scored + 1 if miscounted else scored
    return Cohort(_COUNTS, enrolled, scored, 0, 0, 0, 0, scored, 0), openings


def _envelope(entry: Members, conditions: frozenset[Ground]) -> Envelope:
    state = entry.choice("layer1_custody", ENVELOPE_STATES)
    older = entry.maybe("existence_anchor_before_key_expiry", entry.flag)
    for ground, stated in _ENVELOPE_CONDITIONS.items():
        if ground in conditions:
            state, older = stated, False if stated == "stale" else None
    return Envelope(state, None if state == "no_envelope" else _ENVELOPE, older)


def _record(role: ArtifactRole, sha256: str) -> CitedArtifact:
    """Return an artefact without fault, whose bytes are here."""
    return CitedArtifact(role, sha256, sha256, None, None, "active", False, "none")


def _records(
    envelope: Envelope, scorers: tuple[str, ...], replay: Replay | None
) -> Iterator[CitedArtifact]:
    """Give the approval and every record that the submission cites in another member."""
    yield _record("approval", _APPROVAL)
    yield _record("counts", _COUNTS)
    if envelope.sha256 is not None:
        yield _record("envelope", envelope.sha256)
    for sha256 in scorers:
        yield _record("scorer", sha256)
    if replay is not None:
        yield _record("replay", replay.record_sha256)


def submission(stated: Input) -> Submission:
    """Turn an input of the profile into the facts that the gates look at.

    Parameters
    ----------
    stated : dict
        The input; a member that is not stated has the value that the profile gives it.

    Returns
    -------
    Submission
        The facts. A member that the profile does not know, or a value of another form, raises
        ``RecordError``, so that a misspelt case never passes for another one.
    """
    entry = Members({**_NOT_STATED, **stated}, "input")
    entry.take("key_state")
    entry.take("supersedes_record")
    conditions = frozenset(entry.members("gate_conditions", _condition))
    cohort, openings = _cohort(entry, "cohort_accounting_mismatch" in conditions)
    envelope = _envelope(entry, conditions)
    alone = entry.flag("score_digest_attested_only_by_author")
    computed = _OTHER if "custody_digest_mismatch" in conditions else _ARTEFACT
    disposition = entry.choice("disposition", ARTIFACT_STATES)
    rights = entry.flag("restore_with_current_rights")
    form = entry.choice("submitted_as", SUBMISSION_FORMS)
    failed = "replay_not_reproduced" in conditions
    changed = not entry.flag("scorer_pin_matches_frozen")
    evidence = CitedArtifact(
        role="evidence",
        cited_sha256=_ARTEFACT,
        computed_sha256=None if alone else computed,
        attested_by="author" if alone else None,
        attempt_id="run-2" if "attempt_identity_mismatch" in conditions else "run-1",
        disposition="withdrawn" if "withdrawn_active" in conditions else disposition,
        carries_target_data="target_data_present" in conditions,
        signed_statement="none",
    )
    scorer = _OTHER if changed else _SCORER
    replay = Replay(_REPLAY, agreed=not failed) if failed or form == "replay" else None
    records = _records(envelope, (scorer, _SCORER) if changed else (_SCORER,), replay)
    judged = Submission(
        attempt_id="run-1",
        judged=JudgedRecord(_JUDGED, "active", "run-1", None),
        artifacts=(evidence, *records),
        envelope=envelope,
        requested_use=_USE,
        grants=(_GRANT,) if rights and "use_not_covered_by_rights" not in conditions else (),
        cohort=cohort,
        submitted_as=form,
        scorer_sha256=scorer,
        frozen_scorer_sha256=_SCORER,
        replay=replay,
        procedure=Procedure(
            reference=entry.choice("reference", CLAIM_REFERENCES),
            openings=openings,
            anchor_tier=entry.choice("anchor_tier", ANCHOR_TIERS),
            chronology_order=entry.choice("chronology_order", ORDERS),
            evaluator=entry.choice("evaluator", EVALUATORS),
            custodian=entry.choice("custodian", CUSTODIANS),
            envelope_issued=envelope.sha256 is not None,
            scores_attested_by_author_only=alone,
            reanalysis_with_changed_scorer=changed and form == "reanalysis",
        ),
    )
    entry.close()
    return judged


def expected(stated: Input) -> Input:
    """Decide a case and state the decision as the package of fixtures does.

    Parameters
    ----------
    stated : dict
        The input in the profile ``claim-ceiling-input.v1``.

    Returns
    -------
    dict
        The expected result: a JSON document in the profile ``claim-ceiling-output.v1``. A refusal
        has the strength ``none``, and a claim about a simulator the physical strength ``none``.
    """
    judged = submission(stated)
    decision = decide(judged)
    reference = judged.procedure.reference
    ground: Ground | None = None
    strength = physical = "none"
    if isinstance(decision, Refusal):
        ground, set_by = decision.ground, f"gate:{decision.ground}"
    else:
        strength, physical = decision.ceiling.strength, decision.physical_strength or "none"
        set_by = "base" if decision.set_by == "base" else f"cap:{decision.set_by}"
        if reference == "simulator":
            set_by += "+rule:simulator_reference"
    document: Input = {
        "admission_status": "admitted" if ground is None else "refused",
        "ground": ground,
        "ceiling": {"reference": reference, "strength": strength},
        "physical_strength": physical,
        "set_by": set_by,
        "outward_verifiable": claim_ceiling(judged.procedure).outward_verifiable,
    }
    return {"kind": "json-document", "document": document}


def _base_table() -> Family:
    cases = tuple(
        Case(
            f"{reference}-{opening}-{tier}-ev-{evaluator}-cu-{custodian}",
            {
                "reference": reference,
                "opening": _OPENING_WORDS[opening],
                "anchor_tier": _TIER_WORDS[tier],
                "chronology_order": "resolved",
                "evaluator": _EVALUATOR_WORDS[evaluator],
                "custodian": _CUSTODIAN_WORDS[custodian],
                "layer1_custody": "verified",
                "disposition": "active",
            },
        )
        for reference, opening, tier, evaluator, custodian in product(
            CLAIM_REFERENCES, _OPENING_WORDS, _TIER_WORDS, _EVALUATOR_WORDS, _CUSTODIAN_WORDS
        )
    )
    title = "Base table: 2 references x 3 openings x 4 anchor tiers x 3 evaluator x 3 custodian"
    return Family("base", title, cases, "base_table")


def _gate_order(study: Input) -> Family:
    """Return every two grounds that can hold together, the later one named first."""
    cases = tuple(
        Case(
            f"{_GATE_WORDS[first]}-before-{_GATE_WORDS[later]}",
            {**study, "gate_conditions": [later, first]},
        )
        for first, later in combinations(GROUNDS, 2)
        if not (first in _ENVELOPE_CONDITIONS and later in _ENVELOPE_CONDITIONS)
    )
    return Family(
        "gate-order", "Two gates refuse: the first one gives the ground", cases, "gate_order"
    )


def _input(value: JsonValue, where: str) -> Input:
    if not isinstance(value, dict):
        raise RecordError("wrong_type", f"{where} must be an object")
    return value


def _written(study: Input, value: JsonValue, where: str) -> Family:
    def case(item: JsonValue, place: str) -> Case:
        entry = Members(item, place)
        found = Case(
            name=entry.text("case"),
            stated={**study, **entry.part("input", _input)},
            description=entry.text("description"),
        )
        entry.close()
        return found

    entry = Members(value, where)
    family = Family(entry.text("family"), entry.text("title"), entry.members("cases", case))
    entry.close()
    return family


def families(data: bytes) -> tuple[Family, ...]:
    """Return every family of the package with its cases.

    Parameters
    ----------
    data : bytes
        The content of ``conformance_cases.json``: the study that every written case starts from,
        and the written families, whose cases state only what differs from it.

    Returns
    -------
    tuple of Family
        The base table, the written families and the table of the gates in pairs.
    """
    entry = Members(parse_strict(data, max_bytes=MAX_CASES_BYTES), CASES)
    study = entry.part("study", _input)
    written = entry.members("families", lambda value, where: _written(study, value, where))
    entry.close()
    named = sorted(written, key=lambda family: family.name)
    return (_base_table(), *named, _gate_order(study))
