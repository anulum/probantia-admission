<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA-ADMISSION — changelog entry
-->

`probantia-admission manifest read` reads an evidence manifest of the schema `evidence_manifest_toolkit.manifest.v1`,
computes the digests of the files that it refers to, and says of each claim whether it is evidence and whether it can be
about a simulator or about something physical. A file that no reference means is refused. Nothing is decided: a manifest is
no submission. The module `probantia_admission.manifest` offers the same to a program.
