<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA-ADMISSION — changelog entry
-->

`probantia_admission.adapter` states what a loop asks of an experiment, so that neither imports the other. An adapter
declares its frozen protocol, its planned units and its words. Asked about a bundle of files, it says whether the bundle
is accepted and what became of every planned unit, which declared word is the outcome, and whether two bundles agree.
`check_adapter` runs an adapter twice over copies of bundles, the second time in the opposite order, and returns its
faults as data. `examine_adapter` does the same and returns the answers, with the digest of every file that they are
about, when no fault shows. `cohort` counts the units of an inspection for a submission. The declaration and each answer
have a JSON document, and the package ships the schema `probantia_admission.adapter_protocol.v1`. The interface is a
prototype with one edition; a later one will let an experiment name its planted challenges.
