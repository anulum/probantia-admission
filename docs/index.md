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

Probantia Admission is being built to decide, deterministically, whether submitted scientific evidence may enter the record and how strong a claim it can carry: record identity, ordered gates, computed claim ceilings, receipts and golden vectors. Its current executable surface is the package `probantia-admission`, whose command prints the declared design, and repository validation tooling. It has no admit, verify or replay command, no registered record format and no admission receipt.

A ceiling is computed, never asserted, and a refusal is a first-class record.

Probantia Admission is part of the **Scientific Discovery and Experimentation** group (SCIENTIFIC-DISCOVERY-AND-EXPERIMENTATION). The [group and project map](https://github.com/anulum/probantia/blob/main/docs/ecosystem.md) shows the group's seven repositories, their dependencies and where this repository sits.

Read the [tutorial](tutorials/first-report.md), [Architecture](ARCHITECTURE.md), [validation tooling](validation-tooling.md), [data boundaries](THREAT_MODEL.md) and the [repository boundary decision](adr/0001-repository-boundary.md).
