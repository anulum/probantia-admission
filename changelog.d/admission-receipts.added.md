<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA-ADMISSION — changelog entry
-->

`probantia-admission receipt write` decides on a submission and keeps the decision as a receipt in a folder, under the
digest of everything on which the decision rests. Delivered again, or by several programs at once, the same submission
in the same circumstances finds that receipt, and nothing is ever replaced. The receipt lists each cited digest as
computed here or as attested by somebody. Beside the receipt stand its digest for `sha256sum`, the edge to what was
judged, for a repair the edge to the earlier refusal, and a page for people.
`probantia-admission receipt verify` decides again from the files and compares all of them. The module
`probantia_admission.receipts` offers both to a program, and the package ships the schema
`probantia_admission.admission_receipt.v1`. A record is now written into a file without a name and gets its name in one
step, so that an interrupted write leaves nothing behind.
