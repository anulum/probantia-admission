# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-ADMISSION — the claim ceiling of a procedure
"""Compute the strongest claim that the procedure of a study can support.

The ceiling follows from how a study was run and never from what it found: when the labels were
opened, what proves that order, and how far the evaluator and the custodian of the labels stand
from the author. It is the smallest of several limits, and every limit that applies is returned
beside it. A study with no effect keeps its own verdict, whatever its ceiling is.

A *seat* is one acting party, a person or a program; a *vendor* is who provides it. Two seats of
one vendor are distinct seats, but they are not distinct vendors.

The ceiling bounds a claim and grants nothing. The admission gates, which refuse a submission
before any ceiling is computed, are not part of this module, and the facts of a procedure are taken
as stated.

Examples
--------
A forecast that was sealed until after its registration, with an anchor that the author cannot
write and with an evaluator and a custodian of other vendors:

>>> study = Procedure(
...     reference="physical",
...     openings=("sealed_until_after_registration",),
...     anchor_tier="isolated_internal_anchor",
...     chronology_order="resolved",
...     evaluator="distinct_vendor",
...     custodian="distinct_vendor",
...     envelope_issued=True,
...     scores_attested_by_author_only=False,
...     reanalysis_with_changed_scorer=False,
... )
>>> claim_ceiling(study).ceiling
Ceiling(reference='physical', strength='prospective_confirmed')

Without a signed envelope the same study supports a comparison, and the result says why:

>>> from dataclasses import replace
>>> eligibility = claim_ceiling(replace(study, envelope_issued=False))
>>> eligibility.ceiling.strength, eligibility.set_by
('development_comparison', 'transitional_pre_key')
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from probantia_admission.payload import (
    ANCHOR_TIERS,
    CLAIM_REFERENCES,
    STRENGTHS,
    AnchorTier,
    Ceiling,
    ClaimReference,
    RecordError,
    Strength,
)

__all__ = ["CeilingLimit", "Eligibility", "Procedure", "claim_ceiling"]

type Opening = Literal["missing", "opened_before_registration", "sealed_until_after_registration"]
type ChronologyOrder = Literal["unresolved", "resolved"]
type Evaluator = Literal["same_seat", "distinct_seat_same_vendor", "distinct_vendor"]
type Custodian = Literal["none_or_author", "distinct_seat_same_vendor", "distinct_vendor"]
type LimitRule = Literal[
    "base",
    "transitional_pre_key",
    "author_only_attestation",
    "partial_cohort_minimum",
    "mutated_scorer_reanalysis",
]

OPENINGS: tuple[Opening, ...] = (
    "missing",
    "opened_before_registration",
    "sealed_until_after_registration",
)
ORDERS: tuple[ChronologyOrder, ...] = ("unresolved", "resolved")
EVALUATORS: tuple[Evaluator, ...] = ("same_seat", "distinct_seat_same_vendor", "distinct_vendor")
CUSTODIANS: tuple[Custodian, ...] = (
    "none_or_author",
    "distinct_seat_same_vendor",
    "distinct_vendor",
)
_FLAGS = (False, True)


@dataclass(frozen=True, slots=True)
class Procedure:
    """How a study was run, as far as its ceiling depends on it; every field must be stated.

    Attributes
    ----------
    reference : ClaimReference
        ``physical`` for a claim about a measured system, ``simulator`` for one about a named
        simulator or reference function.
    openings : tuple[Opening, ...]
        For each scored target, whether its labels were ``sealed_until_after_registration`` of the
        forecast, ``opened_before_registration``, or whether no opening is recorded: ``missing``.
        A study that scored no target says it for each enrolled one.
        Two subsets that are reported separately are two procedures.
    anchor_tier : AnchorTier
        What proves the order of registration and opening, from the author's own clock to an
        anchor outside the organisation.
    chronology_order : ChronologyOrder
        ``unresolved`` when the clocks of registration and opening cannot be compared.
    evaluator : Evaluator
        How far the party that scored the study stands from its author.
    custodian : Custodian
        How far the party that kept the labels stands from the author; ``none_or_author`` when
        nobody else kept them.
    envelope_issued : bool
        Whether a signed custody envelope exists for the submission.
    scores_attested_by_author_only : bool
        Whether the author alone vouches for a digest that the scores or outcomes rest on.
    reanalysis_with_changed_scorer : bool
        Whether this is a later analysis with a scorer other than the frozen one.

    Raises
    ------
    RecordError
        ``empty_set`` when no opening is given and ``invalid_value`` for a word that a field does
        not know. An unknown word never counts as an independent one.

    Examples
    --------
    >>> Procedure(
    ...     reference="physical",
    ...     openings=(),
    ...     anchor_tier="author_clock",
    ...     chronology_order="resolved",
    ...     evaluator="same_seat",
    ...     custodian="none_or_author",
    ...     envelope_issued=True,
    ...     scores_attested_by_author_only=False,
    ...     reanalysis_with_changed_scorer=False,
    ... )
    Traceback (most recent call last):
    ...
    probantia_admission.payload.RecordError: empty_set: procedure.openings has no member
    """

    reference: ClaimReference
    openings: tuple[Opening, ...]
    anchor_tier: AnchorTier
    chronology_order: ChronologyOrder
    evaluator: Evaluator
    custodian: Custodian
    envelope_issued: bool
    scores_attested_by_author_only: bool
    reanalysis_with_changed_scorer: bool

    def __post_init__(self) -> None:
        """Refuse a procedure without an opening and one with a word that is not known."""
        if not self.openings:
            raise RecordError("empty_set", "procedure.openings has no member")
        known = {
            "reference": self.reference in CLAIM_REFERENCES,
            "openings": all(opening in OPENINGS for opening in self.openings),
            "anchor_tier": self.anchor_tier in ANCHOR_TIERS,
            "chronology_order": self.chronology_order in ORDERS,
            "evaluator": self.evaluator in EVALUATORS,
            "custodian": self.custodian in CUSTODIANS,
            "envelope_issued": self.envelope_issued in _FLAGS,
            "scores_attested_by_author_only": self.scores_attested_by_author_only in _FLAGS,
            "reanalysis_with_changed_scorer": self.reanalysis_with_changed_scorer in _FLAGS,
        }
        for name, found in known.items():
            if not found:
                raise RecordError("invalid_value", f"procedure.{name} has an unknown value")


@dataclass(frozen=True, slots=True)
class CeilingLimit:
    """One rule that applied to a procedure and the strongest claim that it leaves."""

    rule: LimitRule
    strength: Strength


@dataclass(frozen=True, slots=True)
class Eligibility:
    """What a procedure can support at most, and which rules say so.

    ``limits`` holds every rule that applied, ``base`` first. ``set_by`` is the first of them that
    leaves no more than the ceiling. ``outward_verifiable`` says whether a party outside the
    organisation can check the anchor; it is a property of the anchor and does not raise a ceiling.
    """

    ceiling: Ceiling
    set_by: LimitRule
    limits: tuple[CeilingLimit, ...]
    outward_verifiable: bool

    @property
    def physical_strength(self) -> Strength | None:
        """The strength as a claim about a measured system; ``None`` for a simulator's."""
        return self.ceiling.strength if self.ceiling.reference == "physical" else None


def _base(procedure: Procedure, opening: Opening, evaluator: Evaluator) -> Strength:
    """Return the strength that chronology, evaluator and custodian give to one target."""
    tier = procedure.anchor_tier
    if tier == "author_clock" and evaluator == "same_seat":
        return "feasibility"
    provable = tier not in ("author_clock", "same_host_hub_sequence")
    if not provable or procedure.chronology_order == "unresolved" or evaluator == "same_seat":
        return "internal_development"
    if opening != "sealed_until_after_registration" or procedure.custodian == "none_or_author":
        return "development_comparison"
    if evaluator == procedure.custodian == "distinct_vendor":
        return "prospective_confirmed"
    return "prospective_single_vendor"


def _limits(procedure: Procedure) -> tuple[CeilingLimit, ...]:
    """Return every limit that applies, in the order in which the rules are stated."""
    targets: list[Strength] = sorted(
        (_base(procedure, opening, procedure.evaluator) for opening in procedure.openings),
        key=STRENGTHS.index,
    )
    limits = [CeilingLimit("base", targets[-1])]
    if not procedure.envelope_issued:
        limits.append(CeilingLimit("transitional_pre_key", "development_comparison"))
    if procedure.scores_attested_by_author_only:
        as_author = _base(procedure, procedure.openings[0], "same_seat")
        limits.append(CeilingLimit("author_only_attestation", as_author))
    if len(set(procedure.openings)) > 1:
        limits.append(CeilingLimit("partial_cohort_minimum", targets[0]))
    if procedure.reanalysis_with_changed_scorer:
        limits.append(CeilingLimit("mutated_scorer_reanalysis", "internal_development"))
    return tuple(limits)


def claim_ceiling(procedure: Procedure) -> Eligibility:
    """Return the ceiling of a procedure with every limit that applied.

    The base strength is that of the best placed target. Each further rule states its own limit,
    and the ceiling is the smallest of them, so the order of the rules changes nothing.

    Parameters
    ----------
    procedure : Procedure
        How the study was run.

    Returns
    -------
    Eligibility
        The ceiling, the rule that set it, all limits and whether the anchor can be checked from
        outside. A refused submission has no ceiling, and this function refuses nothing.

    Examples
    --------
    One target of a cohort was opened too early, so the cohort as a whole is a comparison:

    >>> cohort = Procedure(
    ...     reference="simulator",
    ...     openings=("sealed_until_after_registration", "opened_before_registration"),
    ...     anchor_tier="external_independent",
    ...     chronology_order="resolved",
    ...     evaluator="distinct_seat_same_vendor",
    ...     custodian="distinct_vendor",
    ...     envelope_issued=True,
    ...     scores_attested_by_author_only=False,
    ...     reanalysis_with_changed_scorer=False,
    ... )
    >>> eligibility = claim_ceiling(cohort)
    >>> for limit in eligibility.limits:
    ...     print(limit.rule, limit.strength)
    base prospective_single_vendor
    partial_cohort_minimum development_comparison
    >>> eligibility.set_by, eligibility.outward_verifiable, eligibility.physical_strength
    ('partial_cohort_minimum', True, None)
    """
    limits = _limits(procedure)
    lowest = min(limits, key=lambda limit: STRENGTHS.index(limit.strength))
    return Eligibility(
        ceiling=Ceiling(procedure.reference, lowest.strength),
        set_by=lowest.rule,
        limits=limits,
        outward_verifiable=procedure.anchor_tier == "external_independent",
    )
