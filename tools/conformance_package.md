<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA-ADMISSION — conformance package claim-ceiling-procedure 0.3.0
-->

# Conformance package `claim-ceiling-procedure` 0.3.0

Synthetic, public fixtures for the admission gates and the claim ceiling of the evidence-admission contract v1.0, section 3.3. Each fixture states an input and the expected decision. `MANIFEST.json` lists every fixture with the digests of both; its `contract_sha256` names the contract.

## What is new since 0.2.0

Every fixture of 0.2.0 is here with the same identifier, input and expected result. These families are new:

- `gate-order`: two gates refuse the same submission, and the first one in the order of the contract gives the ground. The table holds every pair of grounds that can hold together. An input states the custody of the envelope alone, and an envelope has one state, so its three grounds never meet.
- `cap-combinations`: several caps apply to one study.
- `cohort-counts`: counts that do not add up, scores that are all zero, and studies that scored no target.
- `simulator-caps`: a study of a simulator that meets a cap or a gate.
- `superseded-evidence`: evidence that other evidence has replaced.

## Input profile `claim-ceiling-input.v1`

| Member | Values |
| --- | --- |
| `reference` | `simulator`, `physical` |
| `opening` | `opened_before_registration`, `sealed_until_after_registration`, `missing` |
| `anchor_tier` | `author_clock`, `same_host_hub_sequence`, `isolated_internal_anchor`, `external_independent` |
| `chronology_order` | `resolved`, `unresolved`; `resolved` when it is not stated |
| `evaluator` | `same_seat`, `distinct_seat_same_vendor`, `distinct_vendor` |
| `custodian` | `none_or_author`, `distinct_seat_same_vendor`, `distinct_vendor` |
| `layer1_custody` | `verified`, `invalid`, `stale`, `unavailable`, `no_envelope`; `verified` when it is not stated |
| `existence_anchor_before_key_expiry` | stated for a stale envelope: whether an independent anchor shows that the envelope is older than the end of its key |
| `disposition` | `active`, `withdrawn`, `restored`, `superseded`; `active` when it is not stated |
| `restore_with_current_rights` | whether the rights cover the requested use; `true` when it is not stated |
| `gate_conditions` | the grounds that hold beside what the other members say, in any order |
| `score_digest_attested_only_by_author` | `false` when it is not stated |
| `counts` | `enrolled`, `observed`, `missing_acquisition`, `candidate_abstained`, `scored_zero`, `paired`; without it every target was scored. No case has a target that the protocol excludes |
| `cohort_targets` | the opening of each target, instead of `opening` |
| `submitted_as` | `original`, `replay`, `reanalysis`; `original` when it is not stated |
| `scorer_pin_matches_frozen` | `true` when it is not stated |

Two members of 0.2.0 stand beside the profile and change nothing: `key_state` and `supersedes_record`.

## Output profile `claim-ceiling-output.v1`

- `admission_status` is `admitted` or `refused`.
- `ground` is the first gate that refuses, in the order of the contract, or null.
- `ceiling` has the `reference` of the study and the `strength`, which is `none` for a refusal.
- `physical_strength` is `none` whenever the reference is a simulator.
- `set_by` names what set the result: `gate:` with the ground, `base`, or `cap:` with the rule. For a simulator `+rule:simulator_reference` follows.
- `outward_verifiable` is true exactly when `anchor_tier` is `external_independent`.

## Interpretations

The contract does not spell out these points. They are stated here, so that another implementation can object:

1. A restored record without current rights is refused under `use_not_covered_by_rights`.
2. A replay under a scorer that differs from the frozen one is refused under `replay_not_reproduced`.
3. When several rules give the same strength, `set_by` names the first in this order: base, transitional pre-key cap, author-only attestation, partial cohort, mutated scorer.
4. When the author alone attests the scores and no envelope exists, nobody but the author vouches for them: refused under `custody_unavailable_at_admission`.
5. In a study that scored no target the opening counts for every enrolled target. The study is admitted like any other and keeps the verdict of its domain.
6. A cohort without any enrolled target is refused under `cohort_accounting_mismatch`.
7. Superseded evidence is refused under `attempt_identity_mismatch`, before the rights are looked at.

## How the expected results were produced

The program `tools/conformance_package.py` of the repository `probantia-admission` writes the package. The package `probantia_admission` decides each input, and the repository's tests hold every result against one that they state without asking it: for the fixtures of 0.2.0 the digests of that version, for the pairs of gates the order of the contract, and for every other case a result written by hand.

The digests in `MANIFEST.json` are over the canonical bytes of RFC 8785. The data holds no number with a fraction.

## Licence

AGPL-3.0-or-later. A commercial licence is available.
