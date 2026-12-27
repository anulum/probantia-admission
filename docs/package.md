<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA-ADMISSION — package description
-->

# Probantia Admission

Probantia Admission is the repository of a part of the Probantia evidence programme. This package holds its first two capabilities: the record model, with canonical records, their identity and the edges between them, and the claim ceiling, the strongest claim that the procedure of a study can support. It is a prototype, and it admits nothing.

- The command `probantia-admission record` verifies a stored record, checks an edge against the two nodes it joins, and stores a document in any JSON layout as the record's one form. The module `probantia_admission.record` offers the same to a program.
- The module `probantia_admission.ceiling` computes a ceiling from a stated procedure and returns every limit that applied. It has no command.
- The command `probantia-admission describe` prints the declared state as one JSON report: the repository, the lifecycle, the prototype maturity, the implemented capabilities, no claim, the qualified and the planned record schemas, the public remote and the concept DOI.
- Each command prints one JSON report and exits 0 when done, 2 when refused, 3 when a file is unavailable or the report cannot be written and 4 for an invalid invocation.
- The package ships the JSON Schema `probantia_admission.record_identity.v1`. The other five planned record schemas are declarations, not registered or qualified formats.

The package makes no claim about any result of the planned capabilities. Source, documentation, the validation gates and the archived releases are in the repository at <https://github.com/anulum/probantia-admission>. The licence is AGPL-3.0-or-later; a commercial licence is available.
