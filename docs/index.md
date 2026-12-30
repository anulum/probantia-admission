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

Probantia Admission is being built to decide, deterministically, whether submitted scientific evidence may enter the record and how strong a claim it can carry: record identity, ordered gates, computed claim ceilings, receipts and golden vectors. Its current executable surface is the package `probantia-admission`, which holds the record model, the ten admission gates, the claim-ceiling calculus, the writer of receipts and the interface to an experiment, and repository validation tooling. It does not replay anything and checks no signature, and it takes the state of custody, the replay and the independence of people as a submission states them.

A ceiling is computed, never asserted. [`submission decide`](api/gates.md) computes it for a submission that passes all [gates](api/gates.md#the-gates-in-their-order), and [`receipt write`](api/receipts.md) keeps the decision. A refusal is a first-class record and stays when its repair is admitted.

An experiment answers through an [adapter](api/adapter.md), which the package checks by running it.

Evidence that a domain sealed with a manifest is read with [`manifest read`](api/manifest.md), which computes the digests of the files and says what each claim can be about.

Probantia Admission is part of the **Scientific Discovery and Experimentation** group (SCIENTIFIC-DISCOVERY-AND-EXPERIMENTATION). The [group and project map](https://github.com/anulum/probantia/blob/main/docs/ecosystem.md) shows the group's seven repositories, their dependencies and where this repository sits.

Read the [tutorial](tutorials/first-report.md), the [record tutorial](tutorials/store-a-record.md), the [submission tutorial](tutorials/decide-on-a-submission.md), the [manifest tutorial](tutorials/read-a-manifest.md), the [adapter tutorial](tutorials/connect-an-experiment.md), [Architecture](ARCHITECTURE.md), [validation tooling](validation-tooling.md), [data boundaries](THREAT_MODEL.md) and the [repository boundary decision](adr/0001-repository-boundary.md).
