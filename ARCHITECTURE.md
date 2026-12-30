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

- the package `probantia-admission` with the record model, the submission, the admission gates, the claim-ceiling calculus, the receipts, the loop outcome and their command, and the adapter protocol;
- repository validation tooling;
- dedicated tests;
- workflow definitions;
- native documentation.

Eight domain components are implemented: the record model, the submission, the admission gates, the claim-ceiling calculus, the receipts, the loop outcome, the adapter protocol and the reader of evidence manifests. The metadata records these capabilities and the schemas of the record, the submission, the receipt, the loop outcome and the adapter protocol, and no claim. Golden vectors are planned, and the adapter of an actual experiment will live with that experiment.

## Intended data flow

1. **Submission.** A domain project submits its evidence with the approvals, grants and dispositions, and the facts on custody, counts and replay, as one document. A verdict or a projection is a piece of evidence like any other: its bytes are cited by their digest and never read.
2. **Gates.** The ordered gates run; the first failure refuses with its ground. The report also lists what later gates would refuse, so that everything can be repaired at once.
3. **Ceiling.** For an admitted submission, the calculus computes the base strength from chronology, evaluator and custodian independence, then applies every cap. It takes the independence of people and the tier of an anchor as stated.
4. **Receipt.** The receipt separates verified from attested digests and records the ceiling and the policy it was computed under. All four steps are implemented.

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
