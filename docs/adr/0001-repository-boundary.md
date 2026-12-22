<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA-ADMISSION — repository foundation
-->

# Decision: admit evidence and compute claim ceilings in one deterministic, domain-free repository

## Context

Evidence from several domain projects must be judged by one rule. If each domain judged its own evidence, or if the judging code imported domain models, the same claim could be admitted under different rules, and an error in a domain model could raise the strength of its own evidence.

## Decision

**What Probantia Admission owns:**

- record identity;
- submission;
- admission receipt;
- claim ceiling;
- adapter protocol;
- golden vector package.

**What it imports:** none of the group's repositories; this is the lowest layer.

**Owned elsewhere:**

| Responsibility | Owner |
|---|---|
| domain models, simulators, oracles and verdicts | the domain projects |
| benchmark case and report formats | Congruentia Benchmark |
| the cycle state machine | Probantia |
| storing records and their public projection | Probantia Registry |
| the custody envelope and its verifier | the custody owner, outside this group |

## Consequences

**What can be qualified now:** repository governance and validation tooling, before domain code exists.

**What it cannot qualify:** unimplemented schemas, checks or records.

**Architectural consequences:**

- Every other repository of the group depends on this one, and it depends on none of them.
- A change to a gate or a cap is a new version of the contract it implements, never a silent edit.
- A dependency between the group's repositories is a pinned local release (a wheel and its digest), never a sibling path or an editable install, and it points one way only.
