# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-ADMISSION — tests of the claim ceiling
"""Test the ceiling against the ratified table and against every procedure there is."""

from __future__ import annotations

import hashlib
import re
from collections.abc import Iterator
from dataclasses import replace
from functools import cache
from itertools import permutations, product
from typing import Any

import pytest

from probantia_admission.ceiling import (
    CeilingLimit,
    Custodian,
    Eligibility,
    Evaluator,
    Opening,
    Procedure,
    claim_ceiling,
)
from probantia_admission.payload import (
    ANCHOR_TIERS,
    STRENGTHS,
    AnchorTier,
    Ceiling,
    ClaimReference,
    RecordError,
    Strength,
)

# Each list goes from the least to the most independent; a test below depends on the order.
REFERENCES: tuple[ClaimReference, ...] = ("simulator", "physical")
OPENINGS: tuple[Opening, ...] = (
    "missing",
    "opened_before_registration",
    "sealed_until_after_registration",
)
TIERS: tuple[AnchorTier, ...] = (
    "author_clock",
    "same_host_hub_sequence",
    "isolated_internal_anchor",
    "external_independent",
)
EVALUATORS: tuple[Evaluator, ...] = ("same_seat", "distinct_seat_same_vendor", "distinct_vendor")
CUSTODIANS: tuple[Custodian, ...] = (
    "none_or_author",
    "distinct_seat_same_vendor",
    "distinct_vendor",
)
ORDER: tuple[Strength, ...] = (
    "feasibility",
    "internal_development",
    "development_comparison",
    "prospective_single_vendor",
    "prospective_confirmed",
)
LETTERS: dict[str, Strength] = dict(zip("FIDSC", ORDER, strict=True))

# The ratified table, read from the document and written by hand: one block for each opening and
# anchor, a group of letters for each evaluator and a letter for each custodian, in the orders above.
SEALED = {
    "author_clock": "FFF III III",
    "same_host_hub_sequence": "III III III",
    "isolated_internal_anchor": "III DSS DSC",
    "external_independent": "III DSS DSC",
}
OPEN = {
    "author_clock": "FFF III III",
    "same_host_hub_sequence": "III III III",
    "isolated_internal_anchor": "III DDD DDD",
    "external_independent": "III DDD DDD",
}
TABLE_OPENINGS: tuple[tuple[Opening, dict[str, str]], ...] = (
    ("opened_before_registration", OPEN),
    ("sealed_until_after_registration", SEALED),
    ("missing", OPEN),
)
# The digest of the table's 216 lines in the calculus that the evidence-admission contract names.
TABLE_SHA256 = "532593c4803f8d1130f429197b2d84275fbd098a3ef972129afc302058aeda3f"


@cache
def sound_study() -> Procedure:
    """Return the procedure with the highest ceiling."""
    return Procedure(
        reference="physical",
        openings=("sealed_until_after_registration",),
        anchor_tier="external_independent",
        chronology_order="resolved",
        evaluator="distinct_vendor",
        custodian="distinct_vendor",
        envelope_issued=True,
        scores_attested_by_author_only=False,
        reanalysis_with_changed_scorer=False,
    )


def table_rows() -> Iterator[tuple[Procedure, Strength]]:
    """Give the 216 rows in the order of the ratified table."""
    for reference, (opening, blocks), tier in product(REFERENCES, TABLE_OPENINGS, TIERS):
        for evaluator, group in zip(EVALUATORS, blocks[tier].split(), strict=True):
            for custodian, letter in zip(CUSTODIANS, group, strict=True):
                row = replace(
                    sound_study(),
                    reference=reference,
                    openings=(opening,),
                    anchor_tier=tier,
                    evaluator=evaluator,
                    custodian=custodian,
                )
                yield row, LETTERS[letter]


def procedures() -> Iterator[Procedure]:
    """Give every procedure about a measured system with one target or a mixed pair of targets."""
    cohorts: list[tuple[Opening, ...]] = [(opening,) for opening in OPENINGS]
    cohorts.extend(permutations(OPENINGS, 2))
    flags = (False, True)
    for cohort, tier, evaluator, custodian, issued, alone, changed in product(
        cohorts, TIERS, EVALUATORS, CUSTODIANS, flags, flags, flags
    ):
        for order in ("unresolved", "resolved"):
            yield Procedure(
                reference="physical",
                openings=cohort,
                anchor_tier=tier,
                chronology_order=order,
                evaluator=evaluator,
                custodian=custodian,
                envelope_issued=issued,
                scores_attested_by_author_only=alone,
                reanalysis_with_changed_scorer=changed,
            )


def rank(procedure: Procedure) -> int:
    """Return the place of a procedure's ceiling among the strengths."""
    return ORDER.index(claim_ceiling(procedure).ceiling.strength)


def test_the_table_above_is_the_ratified_one() -> None:
    """Build the lines of the document from the letters and compare their digest."""
    lines = [
        f"| {number} | {row.reference} | {row.openings[0]} | {row.anchor_tier} | {row.evaluator} "
        f"| {row.custodian} | {strength} "
        f"| {'yes' if row.anchor_tier == 'external_independent' else 'no'} |"
        for number, (row, strength) in enumerate(table_rows(), start=1)
    ]
    assert len(lines) == 216
    assert hashlib.sha256("\n".join(lines).encode()).hexdigest() == TABLE_SHA256


def test_every_row_of_the_ratified_table_is_reproduced() -> None:
    """Expect each row's strength, its reference, the base rule alone and what outsiders can check."""
    for row, strength in table_rows():
        assert claim_ceiling(row) == Eligibility(
            ceiling=Ceiling(row.reference, strength),
            set_by="base",
            limits=(CeilingLimit("base", strength),),
            outward_verifiable=row.anchor_tier == "external_independent",
        )


@pytest.mark.parametrize("tier", TIERS)
def test_clocks_that_cannot_be_compared_prove_no_order(tier: AnchorTier) -> None:
    """Expect every anchor to fall to the tier of a shared host, and the author's clock no lower."""
    for evaluator, custodian in product(EVALUATORS, CUSTODIANS):
        study = replace(sound_study(), anchor_tier=tier, evaluator=evaluator, custodian=custodian)
        shared = (
            study
            if tier == "author_clock"
            else replace(study, anchor_tier="same_host_hub_sequence")
        )
        unresolved = claim_ceiling(replace(study, chronology_order="unresolved"))
        assert unresolved.ceiling == claim_ceiling(shared).ceiling
        assert unresolved.outward_verifiable is (tier == "external_independent")


@pytest.mark.parametrize(
    ("changes", "limits", "set_by"),
    [
        (
            dict(envelope_issued=False),
            [("base", "prospective_confirmed"), ("transitional_pre_key", "development_comparison")],
            "transitional_pre_key",
        ),
        (
            dict(scores_attested_by_author_only=True),
            [
                ("base", "prospective_confirmed"),
                ("author_only_attestation", "internal_development"),
            ],
            "author_only_attestation",
        ),
        (
            dict(anchor_tier="author_clock", scores_attested_by_author_only=True),
            [("base", "internal_development"), ("author_only_attestation", "feasibility")],
            "author_only_attestation",
        ),
        (
            dict(
                openings=(
                    "sealed_until_after_registration",
                    "opened_before_registration",
                    "sealed_until_after_registration",
                ),
            ),
            [
                ("base", "prospective_confirmed"),
                ("partial_cohort_minimum", "development_comparison"),
            ],
            "partial_cohort_minimum",
        ),
        (
            dict(openings=("missing", "sealed_until_after_registration")),
            [
                ("base", "prospective_confirmed"),
                ("partial_cohort_minimum", "development_comparison"),
            ],
            "partial_cohort_minimum",
        ),
        (
            dict(reanalysis_with_changed_scorer=True),
            [
                ("base", "prospective_confirmed"),
                ("mutated_scorer_reanalysis", "internal_development"),
            ],
            "mutated_scorer_reanalysis",
        ),
        (
            dict(
                openings=("opened_before_registration", "missing"),
                envelope_issued=False,
                scores_attested_by_author_only=True,
                reanalysis_with_changed_scorer=True,
            ),
            [
                ("base", "development_comparison"),
                ("transitional_pre_key", "development_comparison"),
                ("author_only_attestation", "internal_development"),
                ("partial_cohort_minimum", "development_comparison"),
                ("mutated_scorer_reanalysis", "internal_development"),
            ],
            "author_only_attestation",
        ),
    ],
)
def test_each_rule_states_its_own_limit(
    changes: dict[str, Any], limits: list[tuple[str, Strength]], set_by: str
) -> None:
    """Expect every rule that applied, in its order, and the first that reaches the ceiling."""
    found = claim_ceiling(replace(sound_study(), **changes))
    assert [(limit.rule, limit.strength) for limit in found.limits] == limits
    assert found.set_by == set_by
    assert found.ceiling == Ceiling("physical", dict(limits)[set_by])


@pytest.mark.parametrize("opening", OPENINGS)
def test_a_cohort_opened_alike_is_no_partial_cohort(opening: Opening) -> None:
    """Expect of three targets with one opening what one target gives, and no further rule."""
    cohort = replace(sound_study(), openings=(opening,) * 3)
    assert claim_ceiling(cohort) == claim_ceiling(replace(sound_study(), openings=(opening,)))
    assert [limit.rule for limit in claim_ceiling(cohort).limits] == ["base"]


def test_the_published_orders_are_the_ones_the_rules_use() -> None:
    """Expect the strengths and the anchors from the weakest to the strongest."""
    assert STRENGTHS == ORDER
    assert ANCHOR_TIERS == TIERS


def test_several_rules_leave_the_smallest_of_their_limits() -> None:
    """Expect of rules together what the strictest of them leaves alone, for every procedure."""
    count = 0
    for study in procedures():
        plain = replace(
            study,
            envelope_issued=True,
            scores_attested_by_author_only=False,
            reanalysis_with_changed_scorer=False,
        )
        alone = [replace(plain, openings=(opening,)) for opening in study.openings]
        alone.append(replace(plain, envelope_issued=study.envelope_issued))
        alone.append(
            replace(plain, scores_attested_by_author_only=study.scores_attested_by_author_only)
        )
        alone.append(
            replace(plain, reanalysis_with_changed_scorer=study.reanalysis_with_changed_scorer)
        )
        assert rank(study) == min(rank(one) for one in alone)
        count += 1
    assert count == 9 * 4 * 3 * 3 * 8 * 2


def test_more_independence_never_lowers_a_ceiling() -> None:
    """Raise each fact of every procedure by one step and compare the two ceilings."""
    for study in procedures():
        raised = [replace(study, chronology_order="resolved"), replace(study, envelope_issued=True)]
        raised.append(replace(study, scores_attested_by_author_only=False))
        raised.append(replace(study, reanalysis_with_changed_scorer=False))
        for tier in TIERS[TIERS.index(study.anchor_tier) + 1 :][:1]:
            raised.append(replace(study, anchor_tier=tier))
        for evaluator in EVALUATORS[EVALUATORS.index(study.evaluator) + 1 :][:1]:
            raised.append(replace(study, evaluator=evaluator))
        for custodian in CUSTODIANS[CUSTODIANS.index(study.custodian) + 1 :][:1]:
            raised.append(replace(study, custodian=custodian))
        for at, opening in enumerate(study.openings):
            for later in OPENINGS[OPENINGS.index(opening) + 1 :][:1]:
                openings = (*study.openings[:at], later, *study.openings[at + 1 :])
                raised.append(replace(study, openings=openings))
        for better in raised:
            assert rank(study) <= rank(better), (study, better)


def test_the_order_of_the_targets_changes_nothing() -> None:
    """Expect one result for a cohort and for the same cohort listed backwards."""
    for study in procedures():
        assert claim_ceiling(study) == claim_ceiling(replace(study, openings=study.openings[::-1]))


def test_a_simulator_study_says_nothing_about_a_measured_system() -> None:
    """Expect the same strength for both references, and none of it physical for a simulator."""
    for study in procedures():
        measured = claim_ceiling(study)
        simulated = claim_ceiling(replace(study, reference="simulator"))
        assert simulated.limits == measured.limits
        assert simulated.ceiling == Ceiling("simulator", measured.ceiling.strength)
        assert measured.physical_strength == measured.ceiling.strength
        assert simulated.physical_strength is None


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("reference", "measured"),
        ("openings", ("sealed_until_after_registration", "sealed")),
        ("openings", "missing"),
        ("anchor_tier", "public_log"),
        ("chronology_order", "Resolved"),
        ("evaluator", "other_vendor"),
        ("custodian", "same_seat"),
        ("custodian", None),
        ("envelope_issued", "false"),
        ("scores_attested_by_author_only", None),
        ("reanalysis_with_changed_scorer", 2),
    ],
)
def test_an_unknown_word_never_counts_as_independent(field: str, value: object) -> None:
    """Refuse a value that a caller without a type checker could pass, and name its field."""
    values: dict[str, Any] = {field: value}
    with pytest.raises(
        RecordError, match=rf"^invalid_value: procedure\.{re.escape(field)} has an unknown value$"
    ):
        replace(sound_study(), **values)


def test_a_procedure_names_at_least_one_target() -> None:
    """Refuse a procedure that states no opening."""
    with pytest.raises(RecordError, match=r"^empty_set: procedure\.openings has no member$"):
        replace(sound_study(), openings=())
