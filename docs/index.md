<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA-ADMISSION — repository foundation
-->

# Probantia Admission

Probantia Admission is being built to decide, deterministically, whether submitted scientific evidence may enter the record and how strong a claim it can carry: record identity, ordered gates, computed claim ceilings, receipts and golden vectors. Its current executable surface is the package `probantia-admission`, which holds the record model and the claim-ceiling calculus, and repository validation tooling. It has no admit or replay command and no gate that writes an admission receipt, and nothing in it checks the facts that a ceiling is computed from.

A ceiling is computed, never asserted. [`claim_ceiling`](api/ceiling.md) computes it from a stated procedure; until the gates and the receipt writer exist, a receipt record still carries the ceiling that its author wrote. A refusal is a first-class record.

Probantia Admission is part of the **Scientific Discovery and Experimentation** group (SCIENTIFIC-DISCOVERY-AND-EXPERIMENTATION). The [group and project map](https://github.com/anulum/probantia/blob/main/docs/ecosystem.md) shows the group's seven repositories, their dependencies and where this repository sits.

Read the [tutorial](tutorials/first-report.md), the [record tutorial](tutorials/store-a-record.md), [Architecture](ARCHITECTURE.md), [validation tooling](validation-tooling.md), [data boundaries](THREAT_MODEL.md) and the [repository boundary decision](adr/0001-repository-boundary.md).
