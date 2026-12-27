# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-ADMISSION — the conformance fixtures of the claim ceiling
"""Reproduce the 236 conformance fixtures ``claim-ceiling-procedure`` 0.2.0, byte for byte.

The package of fixtures states an input and an expected document for each case, and the SHA-256 of
both in canonical form. The inputs are written here again; their digests show that they are the
same. Each input is turned into the facts of a submission, the package decides, and the digest of
the document that states the decision must be the expected one.
"""

from __future__ import annotations

import hashlib
import json
from itertools import product
from typing import Any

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
)
from probantia_admission.payload import RightsGrant

ARTEFACT, APPROVAL, ENVELOPE, COUNTS, JUDGED = (letter * 64 for letter in "abecd")
SCORER, REPLAY, OTHER = (letter * 64 for letter in "570")
USE = RequestedUse("none", "evaluation", "internal", "review")
GRANT = RightsGrant(ARTEFACT, "none", "evaluation", "internal", "review", APPROVAL)

# The input of every case below, unless the case says otherwise.
STUDY: dict[str, Any] = {
    "reference": "physical",
    "opening": "sealed_until_after_registration",
    "anchor_tier": "external_independent",
    "evaluator": "distinct_vendor",
    "custodian": "distinct_vendor",
}
# Name, what the input says beside or instead of the above, its digest and that of the expectation.
CASES: list[tuple[str, dict[str, Any], str, str]] = [
    (
        "signer-key-expiry.expired-with-existence-anchor",
        {"layer1_custody": "stale", "existence_anchor_before_key_expiry": True},
        "aafb1d575992cfa065038ec4774278610bda24a1f73f295d41428de01ddd5df9",
        "1694be54238326625b7ca618cd101c483b09da098ced17f1abf75538189d949e",
    ),
    (
        "signer-key-expiry.expired-without-existence-anchor",
        {"layer1_custody": "stale", "existence_anchor_before_key_expiry": False},
        "158fa078b69d1c9146388412f036294bdc1b31d176e4e2bc60c6c23eba1f5762",
        "c56822afee37cb429300ede5d2a815b32c4716a545d895b51b14305cf8e6ac9b",
    ),
    (
        "signer-key-expiry.revoked-without-existence-anchor",
        {
            "layer1_custody": "stale",
            "existence_anchor_before_key_expiry": False,
            "key_state": "revoked",
        },
        "226747ae45ff683262c0245233ff528b31cd6afc31baaea758b361d4f2ab2632",
        "c56822afee37cb429300ede5d2a815b32c4716a545d895b51b14305cf8e6ac9b",
    ),
    (
        "anchor-caps.no-envelope-transitional-cap",
        {"anchor_tier": "isolated_internal_anchor", "layer1_custody": "no_envelope"},
        "5a93e5c75374a4f8674b5139ddfde7ad76ae91540ae6b69bf9dfc25b26df4137",
        "27e546ae3d487c32f294d2aa20bdcd8b4f11b901559beeca019067082f3e290a",
    ),
    (
        "anchor-caps.hub-same-host-capped",
        {"anchor_tier": "same_host_hub_sequence"},
        "453c1644b40253551f0d1922a2efd3e6d076254a8be6a98f0ac7a2f1a97f76d4",
        "7f364dce21ea1e17e0694fcd6f20dcd0168fb58f1dc3321bff4246c2a935a31c",
    ),
    (
        "anchor-caps.author-clock-same-seat",
        {"anchor_tier": "author_clock", "evaluator": "same_seat", "custodian": "none_or_author"},
        "be9bd3e80c520cf459cdb992b579c0155d7f1971fd6ec6972a983baaa1b5415a",
        "310a786d5d13808b628c3e697fa2e2111636bc640e3a7b9d40fbc3b0a00aa609",
    ),
    (
        "anchor-caps.unresolved-chronology",
        {"chronology_order": "unresolved"},
        "fe68a96d6beb26630a2e38b093a96f994313386cc2eea70fd57724c3b4ce545a",
        "185281e1a0587092f38cd478cd220fc1702c365ae788ab96d10fc1954549a9d4",
    ),
    (
        "attestation-denominators.scores-attested-by-author-only",
        {"score_digest_attested_only_by_author": True},
        "8db388229ad8fc47335a45240c940639c1573cfa4e5ec183ba8e7a2b8cc90696",
        "0fda158eb4bd906f19f93088712919b102ad393734c28deba76760cabddceec3",
    ),
    (
        "attestation-denominators.missing-acquisition-and-abstention-distinct",
        {
            "counts": {
                "enrolled": 12,
                "observed": 11,
                "missing_acquisition": 1,
                "candidate_abstained": 1,
                "scored_zero": 0,
                "paired": 10,
            }
        },
        "495f738304062c0f03e3898a851f8fe50fd729e875be9de52170cddf0cc4a192",
        "1694be54238326625b7ca618cd101c483b09da098ced17f1abf75538189d949e",
    ),
    (
        "attestation-denominators.missing-acquisition-merged-into-abstention",
        {
            "counts": {
                "enrolled": 12,
                "observed": 11,
                "missing_acquisition": 0,
                "candidate_abstained": 2,
                "scored_zero": 0,
                "paired": 10,
            }
        },
        "36890d695f1a33effbd3862cf012b52e57e3a761feb323a755d54d7e3887295b",
        "4e8618b9715f84668b2f5fdef3acc34b915bca06dccd64d3b9e7815f6da0c559",
    ),
    (
        "partial-cohort.unsplit-per-target-minimum",
        {
            "anchor_tier": "isolated_internal_anchor",
            "cohort_targets": [
                {"target_id": "t1", "opening": "sealed_until_after_registration"},
                {"target_id": "t2", "opening": "sealed_until_after_registration"},
                {"target_id": "t3", "opening": "sealed_until_after_registration"},
                {"target_id": "t4", "opening": "opened_before_registration"},
            ],
        },
        "b402d3d3c60d2875d91eabf3e213ddd36461b6c6843644a2711baa34c2492d63",
        "f026c0297479eebe7c3b0b5917b086713c4533c60d1afecdaee4f3d924d3483c",
    ),
    (
        "partial-cohort.sealed-subset-reported-separately",
        {"anchor_tier": "isolated_internal_anchor"},
        "9dd37412ae4bd90c15e574251a643f46ca7b3580d908d6404e82de6a1aca8419",
        "062d534fa3df64fbf9f29c297ea0938a6201507e885287f0452bdb1b1bd9c047",
    ),
    (
        "mutated-scorer.submitted-as-replay",
        {"submitted_as": "replay", "scorer_pin_matches_frozen": False},
        "83ddc8741c9a7d0e5cb1b7acbec07b48ddd6cb2993b6a7d746bdef7abbe6fa8b",
        "c6aae68b278e657c3cdd274e1ca700f6f2e6e1434587fbded8b6c3bdbd1da313",
    ),
    (
        "mutated-scorer.submitted-as-reanalysis",
        {"submitted_as": "reanalysis", "scorer_pin_matches_frozen": False},
        "6a792394511503b3e73f8ed345ad04b53bfbcd1404b334b989a586233bedd199",
        "df2cbbf6c319877942cd478eec751ab60ed0deb6d860e5bb0e484f6d0d2adae1",
    ),
    (
        "simulator-and-repair.simulator-reference-prospective",
        {"reference": "simulator", "anchor_tier": "isolated_internal_anchor"},
        "4a0fc1ebfa2b909c852a1895561c6beb343988484bf56caf9ba11b40f660fcb6",
        "42b7041be07f766d12715163d21dc83097c190300191e140cc893d1319ae1346",
    ),
    (
        "simulator-and-repair.refused-digest-mismatch",
        {"gate_conditions": ["custody_digest_mismatch"]},
        "ee5383564060855735ae29966d676b3fbbcbb7d9e23d015542deff2178fa8ea1",
        "1c5b68bbf190424fceab9c3b65c24d51ebca3ccb48be10eb29ab9f4488c8d91d",
    ),
    (
        "simulator-and-repair.repair-supersedes-refused",
        {"supersedes_record": "refused original"},
        "eeacc852b2b1a88d4dee6d9755769481f4b5b0bf1e6f2e0819179fafd3c45cba",
        "1694be54238326625b7ca618cd101c483b09da098ced17f1abf75538189d949e",
    ),
    (
        "simulator-and-repair.withdrawal-active",
        {"disposition": "withdrawn"},
        "a2dbf76d2bb603504002db257769c772b6563669551456204c280f105573a33a",
        "0f91b2470355250feaa02f4645adee3c4ee55febcd2fbb8d99aa52f9fdef38db",
    ),
    (
        "simulator-and-repair.restored-without-current-rights",
        {"disposition": "restored", "restore_with_current_rights": False},
        "6300f049e203ea802b6f7ad1a8ea7acda4f7ae6b7dd14efce6e5a202b979c9ac",
        "b3dadc0d8307ed97ccf90c55dfc37b366beccc55b9ae949b7390f375904f52a2",
    ),
    (
        "simulator-and-repair.restored-with-current-rights",
        {"disposition": "restored", "restore_with_current_rights": True},
        "28324c1c58ad7d64a88ee53cd97083720d9c69079b81c8ab64bdd6ebe1f6cf48",
        "1694be54238326625b7ca618cd101c483b09da098ced17f1abf75538189d949e",
    ),
]
# The names that the fixtures give to the words of the table, in the order of its rows.
OPENINGS = {
    "opened": "opened_before_registration",
    "sealed": "sealed_until_after_registration",
    "no-opening": "missing",
}
TIERS = {
    "author-clock": "author_clock",
    "hub-same-host": "same_host_hub_sequence",
    "isolated": "isolated_internal_anchor",
    "external": "external_independent",
}
PARTIES = {"other-seat": "distinct_seat_same_vendor", "other-vendor": "distinct_vendor"}
EVALUATORS = {"same-seat": "same_seat", **PARTIES}
CUSTODIANS = {"none": "none_or_author", **PARTIES}
# The digest of 216 lines, each with the name of a row, the digest of its input and that of its
# expectation, computed from the manifest of the fixtures.
TABLE_SHA256 = "0953061e4e815e02dc82425bc097bbf32b02354744ba2742591d0673999c6c96"


def canonical_digest(value: object) -> str:
    """Return the SHA-256 of the canonical form; for ASCII text without floats this is RFC 8785."""
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def cohort(stated: dict[str, Any]) -> tuple[Cohort, tuple[Any, ...]]:
    """Return the counts and openings of a case; one that states no counts scored every target."""
    openings = tuple(
        target["opening"]
        for target in stated.get("cohort_targets", [{"opening": stated["opening"]}])
    )
    scored = len(openings)
    plain = {
        "enrolled": scored,
        "observed": scored,
        "missing_acquisition": 0,
        "candidate_abstained": 0,
        "scored_zero": 0,
        "paired": scored,
    }
    counts = stated.get("counts", plain)
    # The package has no word for an exclusion, so that no case can mean one.
    cohort = Cohort(COUNTS, **counts, excluded_by_protocol=0, without_reason=0)
    return cohort, openings * (counts["paired"] // scored)


def record(role: Any, sha256: str) -> CitedArtifact:
    """Return an artefact without fault, whose bytes were read."""
    return CitedArtifact(
        role=role,
        cited_sha256=sha256,
        computed_sha256=sha256,
        attested_by=None,
        attempt_id=None,
        disposition="active",
        carries_target_data=False,
        signed_statement="none",
    )


def submission(stated: dict[str, Any]) -> Submission:
    """Turn the input of a fixture into the facts that the gates look at."""
    counts, openings = cohort(stated)
    custody = stated.get("layer1_custody", "verified")
    issued = custody != "no_envelope"
    alone = stated.get("score_digest_attested_only_by_author", False)
    mismatch = stated.get("gate_conditions", []) == ["custody_digest_mismatch"]
    computed = OTHER if mismatch else ARTEFACT
    changed = not stated.get("scorer_pin_matches_frozen", True)
    submitted_as = stated.get("submitted_as", "original")
    replayed = submitted_as == "replay"
    return Submission(
        attempt_id="run-1",
        judged=JudgedRecord(JUDGED, "active", "run-1", None),
        artifacts=(
            record("approval", APPROVAL),
            record("counts", COUNTS),
            record("scorer", SCORER),
            *((record("envelope", ENVELOPE),) if issued else ()),
            *((record("scorer", OTHER),) if changed else ()),
            *((record("replay", REPLAY),) if replayed else ()),
            CitedArtifact(
                role="evidence",
                cited_sha256=ARTEFACT,
                computed_sha256=None if alone else computed,
                attested_by="author" if alone else None,
                attempt_id="run-1",
                disposition=stated.get("disposition", "active"),
                carries_target_data=False,
                signed_statement="none",
            ),
        ),
        envelope=Envelope(
            state=custody,
            sha256=ENVELOPE if issued else None,
            older_anchor=stated.get("existence_anchor_before_key_expiry"),
        ),
        requested_use=USE,
        grants=(GRANT,) if stated.get("restore_with_current_rights", True) else (),
        cohort=counts,
        submitted_as=submitted_as,
        scorer_sha256=OTHER if changed else SCORER,
        frozen_scorer_sha256=SCORER,
        replay=Replay(REPLAY, agreed=True) if replayed else None,
        procedure=Procedure(
            reference=stated["reference"],
            openings=openings,
            anchor_tier=stated["anchor_tier"],
            chronology_order=stated.get("chronology_order", "resolved"),
            evaluator=stated["evaluator"],
            custodian=stated["custodian"],
            envelope_issued=issued,
            scores_attested_by_author_only=alone,
            reanalysis_with_changed_scorer=changed and submitted_as == "reanalysis",
        ),
    )


def document(judged: Submission) -> dict[str, Any]:
    """State a decision in the words of the fixtures, which give a refusal the strength none."""
    decision = decide(judged)
    procedure = claim_ceiling(judged.procedure)
    reference = judged.procedure.reference
    if isinstance(decision, Refusal):
        status, ground, strength, physical = "refused", decision.ground, "none", "none"
        set_by = f"gate:{ground}"
    else:
        status, ground, strength = "admitted", None, decision.ceiling.strength
        physical = decision.physical_strength or "none"
        set_by = "base" if decision.set_by == "base" else f"cap:{decision.set_by}"
        if reference == "simulator":
            set_by += "+rule:simulator_reference"
    return {
        "kind": "json-document",
        "document": {
            "admission_status": status,
            "ground": ground,
            "ceiling": {"reference": reference, "strength": strength},
            "physical_strength": physical,
            "set_by": set_by,
            "outward_verifiable": procedure.outward_verifiable,
        },
    }


@pytest.mark.parametrize(
    ("stated", "input_sha256", "expected_sha256"),
    [case[1:] for case in CASES],
    ids=[case[0] for case in CASES],
)
def test_each_written_case_gets_the_expected_document(
    stated: dict[str, Any], input_sha256: str, expected_sha256: str
) -> None:
    """Expect the input to be that of the fixture, and the decision to be the expected bytes."""
    whole = {**STUDY, **stated}
    assert canonical_digest(whole) == input_sha256
    assert canonical_digest(document(submission(whole))) == expected_sha256


def test_every_row_of_the_base_table_gets_the_expected_document() -> None:
    """Build all 216 rows and compare names, inputs and decisions in one digest."""
    lines = []
    for reference, opening, tier, evaluator, custodian in product(
        ("simulator", "physical"), OPENINGS, TIERS, EVALUATORS, CUSTODIANS
    ):
        name = f"{reference}-{opening}-{tier}-ev-{evaluator}-cu-{custodian}"
        stated = {
            "reference": reference,
            "opening": OPENINGS[opening],
            "anchor_tier": TIERS[tier],
            "chronology_order": "resolved",
            "evaluator": EVALUATORS[evaluator],
            "custodian": CUSTODIANS[custodian],
            "layer1_custody": "verified",
            "disposition": "active",
        }
        decided = canonical_digest(document(submission(stated)))
        lines.append(f"claim-ceiling-procedure.base.{name} {canonical_digest(stated)} {decided}")
    assert len(lines) == 216
    assert len(CASES) == 20
    assert hashlib.sha256("\n".join(lines).encode()).hexdigest() == TABLE_SHA256


def test_the_two_undeclared_fields_change_nothing() -> None:
    """Expect the same facts with and without what two of the inputs say beside their profile."""
    beside = [stated for _, stated, _, _ in CASES if {"key_state", "supersedes_record"} & {*stated}]
    assert len(beside) == 2
    for stated in beside:
        declared = {
            name: value
            for name, value in stated.items()
            if name not in ("key_state", "supersedes_record")
        }
        assert submission({**STUDY, **stated}) == submission({**STUDY, **declared})
