# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-ADMISSION — the cases of the conformance package of the claim ceiling
"""Hold every case of the conformance package against a result that this module states itself.

The 236 cases of version 0.2.0 must keep the digests that its manifest states for input and result. The result of
every later case is written here by hand from the evidence-admission contract, section 3.3.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from conformance_cases import CASES, Family, expected, families, submission
from probantia_admission.payload import RecordError

DATA = (Path(__file__).resolve().parents[1] / "tools" / CASES).read_bytes()
FAMILIES: dict[str, Family] = {family.name: family for family in families(DATA)}
STATED: dict[str, dict[str, Any]] = {
    f"{family.name}.{case.name}": case.stated
    for family in FAMILIES.values()
    for case in family.cases
}
# The input of every written case, unless the case says otherwise.
STUDY: dict[str, Any] = {
    "reference": "physical",
    "opening": "sealed_until_after_registration",
    "anchor_tier": "external_independent",
    "evaluator": "distinct_vendor",
    "custodian": "distinct_vendor",
}
# Name, digest of the input and digest of the result, from the manifest of version 0.2.0.
EARLIER: list[tuple[str, str, str]] = [
    (
        "signer-key-expiry.expired-with-existence-anchor",
        "aafb1d575992cfa065038ec4774278610bda24a1f73f295d41428de01ddd5df9",
        "1694be54238326625b7ca618cd101c483b09da098ced17f1abf75538189d949e",
    ),
    (
        "signer-key-expiry.expired-without-existence-anchor",
        "158fa078b69d1c9146388412f036294bdc1b31d176e4e2bc60c6c23eba1f5762",
        "c56822afee37cb429300ede5d2a815b32c4716a545d895b51b14305cf8e6ac9b",
    ),
    (
        "signer-key-expiry.revoked-without-existence-anchor",
        "226747ae45ff683262c0245233ff528b31cd6afc31baaea758b361d4f2ab2632",
        "c56822afee37cb429300ede5d2a815b32c4716a545d895b51b14305cf8e6ac9b",
    ),
    (
        "anchor-caps.no-envelope-transitional-cap",
        "5a93e5c75374a4f8674b5139ddfde7ad76ae91540ae6b69bf9dfc25b26df4137",
        "27e546ae3d487c32f294d2aa20bdcd8b4f11b901559beeca019067082f3e290a",
    ),
    (
        "anchor-caps.hub-same-host-capped",
        "453c1644b40253551f0d1922a2efd3e6d076254a8be6a98f0ac7a2f1a97f76d4",
        "7f364dce21ea1e17e0694fcd6f20dcd0168fb58f1dc3321bff4246c2a935a31c",
    ),
    (
        "anchor-caps.author-clock-same-seat",
        "be9bd3e80c520cf459cdb992b579c0155d7f1971fd6ec6972a983baaa1b5415a",
        "310a786d5d13808b628c3e697fa2e2111636bc640e3a7b9d40fbc3b0a00aa609",
    ),
    (
        "anchor-caps.unresolved-chronology",
        "fe68a96d6beb26630a2e38b093a96f994313386cc2eea70fd57724c3b4ce545a",
        "185281e1a0587092f38cd478cd220fc1702c365ae788ab96d10fc1954549a9d4",
    ),
    (
        "attestation-denominators.scores-attested-by-author-only",
        "8db388229ad8fc47335a45240c940639c1573cfa4e5ec183ba8e7a2b8cc90696",
        "0fda158eb4bd906f19f93088712919b102ad393734c28deba76760cabddceec3",
    ),
    (
        "attestation-denominators.missing-acquisition-and-abstention-distinct",
        "495f738304062c0f03e3898a851f8fe50fd729e875be9de52170cddf0cc4a192",
        "1694be54238326625b7ca618cd101c483b09da098ced17f1abf75538189d949e",
    ),
    (
        "attestation-denominators.missing-acquisition-merged-into-abstention",
        "36890d695f1a33effbd3862cf012b52e57e3a761feb323a755d54d7e3887295b",
        "4e8618b9715f84668b2f5fdef3acc34b915bca06dccd64d3b9e7815f6da0c559",
    ),
    (
        "partial-cohort.unsplit-per-target-minimum",
        "b402d3d3c60d2875d91eabf3e213ddd36461b6c6843644a2711baa34c2492d63",
        "f026c0297479eebe7c3b0b5917b086713c4533c60d1afecdaee4f3d924d3483c",
    ),
    (
        "partial-cohort.sealed-subset-reported-separately",
        "9dd37412ae4bd90c15e574251a643f46ca7b3580d908d6404e82de6a1aca8419",
        "062d534fa3df64fbf9f29c297ea0938a6201507e885287f0452bdb1b1bd9c047",
    ),
    (
        "mutated-scorer.submitted-as-replay",
        "83ddc8741c9a7d0e5cb1b7acbec07b48ddd6cb2993b6a7d746bdef7abbe6fa8b",
        "c6aae68b278e657c3cdd274e1ca700f6f2e6e1434587fbded8b6c3bdbd1da313",
    ),
    (
        "mutated-scorer.submitted-as-reanalysis",
        "6a792394511503b3e73f8ed345ad04b53bfbcd1404b334b989a586233bedd199",
        "df2cbbf6c319877942cd478eec751ab60ed0deb6d860e5bb0e484f6d0d2adae1",
    ),
    (
        "simulator-and-repair.simulator-reference-prospective",
        "4a0fc1ebfa2b909c852a1895561c6beb343988484bf56caf9ba11b40f660fcb6",
        "42b7041be07f766d12715163d21dc83097c190300191e140cc893d1319ae1346",
    ),
    (
        "simulator-and-repair.refused-digest-mismatch",
        "ee5383564060855735ae29966d676b3fbbcbb7d9e23d015542deff2178fa8ea1",
        "1c5b68bbf190424fceab9c3b65c24d51ebca3ccb48be10eb29ab9f4488c8d91d",
    ),
    (
        "simulator-and-repair.repair-supersedes-refused",
        "eeacc852b2b1a88d4dee6d9755769481f4b5b0bf1e6f2e0819179fafd3c45cba",
        "1694be54238326625b7ca618cd101c483b09da098ced17f1abf75538189d949e",
    ),
    (
        "simulator-and-repair.withdrawal-active",
        "a2dbf76d2bb603504002db257769c772b6563669551456204c280f105573a33a",
        "0f91b2470355250feaa02f4645adee3c4ee55febcd2fbb8d99aa52f9fdef38db",
    ),
    (
        "simulator-and-repair.restored-without-current-rights",
        "6300f049e203ea802b6f7ad1a8ea7acda4f7ae6b7dd14efce6e5a202b979c9ac",
        "b3dadc0d8307ed97ccf90c55dfc37b366beccc55b9ae949b7390f375904f52a2",
    ),
    (
        "simulator-and-repair.restored-with-current-rights",
        "28324c1c58ad7d64a88ee53cd97083720d9c69079b81c8ab64bdd6ebe1f6cf48",
        "1694be54238326625b7ca618cd101c483b09da098ced17f1abf75538189d949e",
    ),
]
# The digest of 216 lines, each with the name of a row, the digest of its input and that of its
# result, computed from the manifest of version 0.2.0.
TABLE_SHA256 = "0953061e4e815e02dc82425bc097bbf32b02354744ba2742591d0673999c6c96"
# The grounds in the order of the contract, with the words that name them in a case.
GATES = [
    ("target_data_present", "target-data"),
    ("custody_invalid", "invalid-envelope"),
    ("custody_stale_without_existence_anchor", "stale-envelope"),
    ("custody_unavailable_at_admission", "unavailable-envelope"),
    ("withdrawn_active", "withdrawal"),
    ("custody_digest_mismatch", "other-bytes"),
    ("attempt_identity_mismatch", "other-attempt"),
    ("use_not_covered_by_rights", "uncovered-use"),
    ("cohort_accounting_mismatch", "miscounted-cohort"),
    ("replay_not_reproduced", "failed-replay"),
]
# Name, ground or strength, and what set the result.
LATER: dict[str, tuple[str, str]] = {
    "cap-combinations.no-envelope-and-partial-cohort": (
        "development_comparison",
        "cap:transitional_pre_key",
    ),
    "cap-combinations.no-envelope-and-changed-scorer": (
        "internal_development",
        "cap:mutated_scorer_reanalysis",
    ),
    "cap-combinations.author-attested-and-partial-cohort": (
        "internal_development",
        "cap:author_only_attestation",
    ),
    "cap-combinations.author-attested-and-changed-scorer": (
        "internal_development",
        "cap:author_only_attestation",
    ),
    "cap-combinations.partial-cohort-and-changed-scorer": (
        "internal_development",
        "cap:mutated_scorer_reanalysis",
    ),
    "cap-combinations.no-envelope-partial-cohort-and-changed-scorer": (
        "internal_development",
        "cap:mutated_scorer_reanalysis",
    ),
    "cap-combinations.author-clock-and-no-envelope": ("feasibility", "base"),
    "cap-combinations.author-attested-without-envelope": (
        "custody_unavailable_at_admission",
        "gate",
    ),
    "cohort-counts.enrolled-one-too-many": ("cohort_accounting_mismatch", "gate"),
    "cohort-counts.enrolled-one-too-few": ("cohort_accounting_mismatch", "gate"),
    "cohort-counts.scored-one-too-many": ("cohort_accounting_mismatch", "gate"),
    "cohort-counts.scored-one-too-few": ("cohort_accounting_mismatch", "gate"),
    "cohort-counts.more-zeros-than-scores": ("cohort_accounting_mismatch", "gate"),
    "cohort-counts.nobody-enrolled": ("cohort_accounting_mismatch", "gate"),
    "cohort-counts.every-score-zero": ("prospective_confirmed", "base"),
    "cohort-counts.every-forecast-withheld": ("prospective_confirmed", "base"),
    "cohort-counts.no-outcome-acquired": ("development_comparison", "base"),
    "simulator-caps.no-envelope": ("development_comparison", "cap:transitional_pre_key"),
    "simulator-caps.changed-scorer": ("internal_development", "cap:mutated_scorer_reanalysis"),
    "simulator-caps.withdrawal-active": ("withdrawn_active", "gate"),
    "superseded-evidence.replaced": ("attempt_identity_mismatch", "gate"),
    "superseded-evidence.replaced-without-rights": ("attempt_identity_mismatch", "gate"),
}


def canonical_digest(value: object) -> str:
    """Return the SHA-256 of the canonical form; for ASCII text without floats this is RFC 8785."""
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def result(outcome: str, set_by: str, reference: str = "physical") -> dict[str, Any]:
    """Return the expected result of a case from its two words; only the author's clock lies inside."""
    refused = set_by == "gate"
    strength = "none" if refused else outcome
    rule = "+rule:simulator_reference" if reference == "simulator" and not refused else ""
    return {
        "kind": "json-document",
        "document": {
            "admission_status": "refused" if refused else "admitted",
            "ground": outcome if refused else None,
            "ceiling": {"reference": reference, "strength": strength},
            "physical_strength": "none" if reference == "simulator" else strength,
            "set_by": f"gate:{outcome}" if refused else f"{set_by}{rule}",
            "outward_verifiable": outcome != "feasibility",
        },
    }


@pytest.mark.parametrize(
    ("name", "input_sha256", "expected_sha256"), EARLIER, ids=[case[0] for case in EARLIER]
)
def test_each_written_case_of_the_earlier_version_is_unchanged(
    name: str, input_sha256: str, expected_sha256: str
) -> None:
    """Expect the input and the result to have the digests of version 0.2.0."""
    assert canonical_digest(STATED[name]) == input_sha256
    assert canonical_digest(expected(STATED[name])) == expected_sha256


def test_every_row_of_the_base_table_is_unchanged() -> None:
    """Compare names, inputs and results of all 216 rows in one digest."""
    rows = [
        f"claim-ceiling-procedure.base.{case.name} {canonical_digest(case.stated)}"
        f" {canonical_digest(expected(case.stated))}"
        for case in FAMILIES["base"].cases
    ]
    assert len(rows) == 216
    assert hashlib.sha256("\n".join(rows).encode()).hexdigest() == TABLE_SHA256


@pytest.mark.parametrize("name", LATER)
def test_each_later_case_has_the_result_that_the_contract_gives(name: str) -> None:
    """Compare a decision with the ground, or the strength and the rule, written by hand."""
    reference = "simulator" if name.startswith("simulator-") else "physical"
    assert expected(STATED[name]) == result(*LATER[name], reference)


def test_the_first_of_two_gates_gives_the_ground() -> None:
    """Expect every pair of grounds that can hold together, and the earlier one as the ground."""
    envelope = {"custody_invalid", GATES[2][0], GATES[3][0]}
    pairs = {
        f"gate-order.{words}-before-{later_words}": ([later, ground], result(ground, "gate"))
        for at, (ground, words) in enumerate(GATES)
        for later, later_words in GATES[at + 1 :]
        if not {ground, later} <= envelope
    }
    assert len(pairs) == 42
    found = {
        name: (stated["gate_conditions"], expected(stated))
        for name, stated in STATED.items()
        if name.startswith("gate-order.")
    }
    assert found == pairs


def test_every_case_is_named_once_and_stated_here() -> None:
    """Expect no two cases of one name, and no written case without a result in this module."""
    names = [f"{family.name}.{case.name}" for family in FAMILIES.values() for case in family.cases]
    assert len(set(names)) == len(names)
    written = {
        f"{family.name}.{case.name}"
        for family in FAMILIES.values()
        if family.table is None
        for case in family.cases
    }
    assert written == {*LATER, *(name for name, _, _ in EARLIER)}
    assert {family.name for family in FAMILIES.values() if family.table} == {"base", "gate-order"}


def test_a_ground_can_be_stated_by_the_condition_or_by_the_facts() -> None:
    """Give one decision to a condition and to the members that describe the same facts."""
    counts = {**STATED["cohort-counts.enrolled-one-too-many"]["counts"]}
    facts: dict[str, dict[str, Any]] = {
        "custody_invalid": {"layer1_custody": "invalid"},
        "custody_stale_without_existence_anchor": {
            "layer1_custody": "stale",
            "existence_anchor_before_key_expiry": False,
        },
        "custody_unavailable_at_admission": {"layer1_custody": "unavailable"},
        "withdrawn_active": {"disposition": "withdrawn"},
        "attempt_identity_mismatch": {"disposition": "superseded"},
        "use_not_covered_by_rights": {"restore_with_current_rights": False},
        "cohort_accounting_mismatch": {"counts": counts},
        "replay_not_reproduced": {"submitted_as": "replay", "scorer_pin_matches_frozen": False},
    }
    for ground, stated in facts.items():
        by_condition = expected({**STUDY, "gate_conditions": [ground]})
        assert by_condition == expected({**STUDY, **stated}) == result(ground, "gate")


def test_the_two_members_beside_the_profile_change_nothing() -> None:
    """Expect the same facts with and without what two of the inputs say beside their profile."""
    beside = [
        stated for stated in STATED.values() if {"key_state", "supersedes_record"} & {*stated}
    ]
    assert len(beside) == 2
    for stated in beside:
        declared = {
            name: value
            for name, value in stated.items()
            if name not in ("key_state", "supersedes_record")
        }
        assert submission(stated) == submission(declared)


@pytest.mark.parametrize(
    ("stated", "code"),
    [
        ({"layer_1_custody": "invalid"}, "unexpected_field"),
        ({"disposition": "gone"}, "invalid_value"),
        ({"gate_conditions": ["no such ground"]}, "invalid_value"),
        ({"cohort_targets": []}, "empty_set"),
        (
            {"cohort_targets": [{"target_id": "t1", "opening": "missing", "more": 1}]},
            "unexpected_field",
        ),
        ({"counts": {**STUDY}}, "missing_field"),
        (
            {
                "counts": {
                    "enrolled": 1,
                    "observed": 1,
                    "missing_acquisition": 0,
                    "candidate_abstained": 0,
                    "scored_zero": 0,
                    "paired": 1,
                    "lost": 0,
                }
            },
            "unexpected_field",
        ),
        ({"counts": 12}, "wrong_type"),
    ],
)
def test_a_misspelt_input_is_refused(stated: dict[str, Any], code: str) -> None:
    """Refuse a member or a word that the profile does not know, instead of leaving it out."""
    with pytest.raises(RecordError) as caught:
        submission({**STUDY, **stated})
    assert caught.value.code == code


def altered(change: Callable[[dict[str, Any]], object]) -> bytes:
    """Return the written cases after one change."""
    document = json.loads(DATA)
    change(document)
    return json.dumps(document).encode()


@pytest.mark.parametrize(
    ("change", "code"),
    [
        (lambda data: data.update(more=1), "unexpected_field"),
        (lambda data: data.update(study=[]), "wrong_type"),
        (lambda data: data["families"][0].update(more=1), "unexpected_field"),
        (lambda data: data["families"][0]["cases"][0].update(more=1), "unexpected_field"),
        (lambda data: data["families"][0]["cases"][0].pop("description"), "missing_field"),
    ],
)
def test_a_list_of_cases_of_another_form_is_refused(
    change: Callable[[dict[str, Any]], object], code: str
) -> None:
    """Refuse a member too many or too few at every level of the list."""
    with pytest.raises(RecordError) as caught:
        families(altered(change))
    assert caught.value.code == code
