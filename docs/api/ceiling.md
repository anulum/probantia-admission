<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA-ADMISSION — ceiling reference
-->

# Claim ceilings

A claim ceiling is the strongest claim that the procedure of a study can support. It is computed from how the study was run and says nothing about what it found: a study with no effect, or with too few cases, keeps its own verdict, whatever its ceiling is.

A ceiling has two parts. The *reference* says what a claim may be about: a measured system (`physical`) or a named simulator or reference function (`simulator`). A strong claim about a simulator is still no claim about a measured system, so `physical_strength` is `None` for it. The *strength* is one of five, here from the weakest to the strongest:

| Strength | What it allows |
| --- | --- |
| `feasibility` | The work ran from end to end. Nothing is compared. |
| `internal_development` | A comparison for internal decisions only. |
| `development_comparison` | A comparison on data whose labels were open or in the author's hands, under a protocol that was frozen before the evaluation. |
| `prospective_single_vendor` | A forecast that was sealed before the labels were opened, with an order that the author cannot rewrite. |
| `prospective_confirmed` | The same, with an evaluator and a custodian who are both of other vendors than the author. |

## The base strength

The first line that fits gives the base strength of a target:

| When | Base strength |
| --- | --- |
| The author's own clock is the only anchor, and the author's seat evaluated. | `feasibility` |
| The anchor is the author's clock or a sequence on a host that the author can write to, or the clocks cannot be compared, or the author's seat evaluated. | `internal_development` |
| The labels were opened before the registration, or no opening is recorded, or nobody but the author kept them. | `development_comparison` |
| Evaluator and custodian are both of other vendors. | `prospective_confirmed` |
| Otherwise. | `prospective_single_vendor` |

## The further limits

Each rule states a limit of its own. The ceiling is the smallest, and `set_by` names the first rule that leaves no more than that.

| Rule | Applies when | Limit |
| --- | --- | --- |
| `base` | Always. | The base strength of the best placed target. |
| `transitional_pre_key` | No signed custody envelope exists for the submission. | `development_comparison` |
| `author_only_attestation` | The author alone vouches for a digest that the scores or outcomes rest on. | The base strength with the author's seat as evaluator. |
| `partial_cohort_minimum` | The targets of the cohort were not all opened in the same way. | The base strength of the worst placed target. Subsets that are reported separately have a ceiling each. |
| `mutated_scorer_reanalysis` | The study was analysed again with a scorer other than the frozen one. | `internal_development` |

`outward_verifiable` is true for an anchor of the tier `external_independent` only. A prospective claim that is made outside the organisation needs such an anchor. The value describes the anchor: it stays true when the ceiling is low for another reason.

## What is not decided here

The function takes the facts of a procedure as stated. Whether an evaluator is of another vendor, or an anchor proves what its tier says, must be checked where the records are. The gates that refuse a submission, for example one with a digest that does not match or one that was withdrawn, come before any ceiling and are not implemented. Restoring a withdrawn submission gives no ceiling back: it is computed again.

::: probantia_admission.ceiling
