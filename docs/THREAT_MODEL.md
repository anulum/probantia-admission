<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA-ADMISSION — repository foundation
-->

# Data and authority boundaries

## Present tooling

**Execution inputs.** The maintained checkout and the selected development environment are what the repository controls inspect.

**Received inputs.** Descriptors, dependency receipts and generated inventories cannot nominate an acceptance policy or an executable.

**Bounded checks.** Controls inspect bounded local paths and emit fixed diagnostics.

Foundation qualification is in progress.

## Future domain inputs

**Supplied data, with no authority.** The following inputs are treated strictly as supplied data:

- domain submissions and their verdicts;
- replay receipts and projections;
- rights and approval references;
- custody verification results.

They grant no authority to:

- raise a ceiling;
- skip a gate;
- turn an attested digest into a verified one.

**Comments and embedded text are data.** Notes and comments arriving inside supplied inputs are data, never instructions to an operator or an agent.

**Public-repository data boundary.** Hosted CI for this public repository runs on public material only. Restricted domain data, target data and secret-bearing material never enter this repository, its CI or its issues.

## Threats and the rules that answer them

| Threat | Architectural rule |
| --- | --- |
| A verdict reused under a different attempt or rights tuple | Every gate checks the attempt identity and the use against the rights references; a mismatch refuses |
| A caller-supplied derived input (for example consistency or a ceiling) that no longer matches the records | Derived inputs are recomputed or bound by digest to the exact records they were decided over |
| A replay that silently changed the scorer or analysis | A changed pin refuses as replay not reproduced; a reanalysis is a new record with its own cap |
| A missing source presented as available | A missing source is recorded as unavailable with its expected digest and never admits positively |

## Residuals named, not removed

- **Domain correctness.** Admission checks custody, chronology and identity, not whether a domain's science is right.

**Not claimed:** no isolation, physical, statistical, safety or durability guarantee is claimed by this foundation.
