<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA-ADMISSION — changelog entry
-->

The package holds its first capability, the record model. `probantia_admission.record` and the command group `record`
read, identify and store the nodes and edges of the record graph: 21 node kinds, 25 edge kinds and one canonical form,
whose digest is the identity of a record. Each statement about an outcome names what it rests on, and an edge refuses a
derived statement that is stronger than one it cites. A receipt names the submission and the time of the decision, and a
refused one its ground and the artefacts it is about.
The JSON Schema `probantia_admission.record_identity.v1` is hosted in the repository and shipped in the package.
`describe` now reports this capability, its schema and the prototype maturity. The timing report times the identity of a
record beside the standard library's digest of the same document.
