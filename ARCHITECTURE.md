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

- the package `probantia-admission`, whose command prints the declared design;
- repository validation tooling;
- dedicated tests;
- workflow definitions;
- native documentation.

No domain component of Probantia Admission is implemented yet. The metadata keeps domain capabilities, claims and qualified record formats empty.

## Intended data flow

1. **Submission.** A domain project submits its verdict, projection, replay receipt and rights references as one immutable submission.
2. **Gates.** The ordered gates run; the first failure refuses with its ground, and later gates are not consulted.
3. **Ceiling.** For an admitted submission, the calculus computes the base strength from chronology, evaluator and custodian independence, then applies every cap.
4. **Receipt.** The receipt separates verified from attested digests and records the ceiling and the policy it was computed under.

## Ownership

**This project owns** the planned Probantia Admission records and their boundary rules.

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
