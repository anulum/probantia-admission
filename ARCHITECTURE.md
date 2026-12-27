<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA-ADMISSION — repository foundation
-->

# Architecture

## Current executable surface

The checkout contains:

- the package `probantia-admission` with the record model, its command and the claim-ceiling calculus;
- repository validation tooling;
- dedicated tests;
- workflow definitions;
- native documentation.

Two domain components are implemented, the record model and the claim-ceiling calculus. The metadata records both capabilities and the schema of the first, and no claim. Submissions, gates, receipts, adapters and golden vectors are planned.

## Intended data flow

1. **Submission.** A domain project submits its verdict, projection, replay receipt and rights references as one immutable submission.
2. **Gates.** The ordered gates run; the first failure refuses with its ground, and later gates are not consulted.
3. **Ceiling.** For an admitted submission, the calculus computes the base strength from chronology, evaluator and custodian independence, then applies every cap. This step is implemented; it takes the facts as stated, because the gates before it are not.
4. **Receipt.** The receipt separates verified from attested digests and records the ceiling and the policy it was computed under.

## Ownership

**This project owns** the Probantia Admission records, implemented and planned, and their boundary rules.

**Owned elsewhere:**

| Responsibility | Owner |
|---|---|
| domain models, simulators, oracles and verdicts | the domain projects |
| benchmark case and report formats | Congruentia Benchmark |
| the cycle state machine | Probantia |
| storing records and their public projection | Probantia Registry |
| the custody envelope and its verifier | the custody owner, outside this group |

## Interpretation

- **A ceiling bounds a claim; it does not make one.** An admitted record with a low ceiling is evidence of that strength only.
- **Attested is not verified.** Only a digest the verifier recomputed byte for byte counts as verified.

Read [the documentation architecture](docs/ARCHITECTURE.md) for the planned records, domain rules and schema identifiers.
