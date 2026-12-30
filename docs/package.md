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

Probantia Admission is the repository of a part of the Probantia evidence programme. This package holds its first capabilities: the record model, with canonical records, their identity and the edges between them; the submission and the ten gates that decide on it; the claim ceiling, the strongest claim that the procedure of a study can support; the receipt that keeps a decision; the check of what a loop reports to a domain; and the interface through which a loop asks an experiment. It is a prototype, and it checks no signature.

- The command `probantia-admission record` verifies a stored record, checks an edge against the two nodes it joins, and stores a document in any JSON layout as the record's one form. The module `probantia_admission.record` offers the same to a program.
- The command `probantia-admission submission decide` reads a submission with the files that it names, computes their digests and prints every gate that refuses or the ceiling. The modules `probantia_admission.gates` and `probantia_admission.ceiling` decide on a submission that a program states.
- The command `probantia-admission receipt write` keeps the decision on a submission as a receipt in a folder, once for each submission and its circumstances, and `probantia-admission receipt verify` decides again and compares. It needs Linux and a file system that can hold a file without a name. The module `probantia_admission.receipts` offers the same to a program.
- The command `probantia-admission manifest read` reads an evidence manifest of the schema `evidence_manifest_toolkit.manifest.v1`, computes the digests of the files that it refers to and says whether each claim can be about a simulator or about something physical. The module `probantia_admission.manifest` offers the same to a program. It decides nothing.
- The command `probantia-admission outcome check` compares what a loop reports to a domain with the domain's own verdict and the owner's decision.
- The module `probantia_admission.adapter` states what a loop asks of an experiment, reads and writes the answers as JSON documents, checks an adapter by running it twice over copies of bundles, and counts the units of an inspection for a submission. It has no command.
- The command `probantia-admission describe` prints the declared state as one JSON report: the repository, the lifecycle, the prototype maturity, the implemented capabilities, no claim, the qualified and the planned record schemas, the public remote and the concept DOI.
- Each command prints one JSON report and exits 0 when done, 2 when a document does not have its form, 3 when a file is unavailable or the report cannot be written, 4 for an invalid invocation and 5 when a gate refuses or an outcome breaks a rule. The codes 4 and 5 stay when the report cannot be written.
- The package ships the JSON Schemas `probantia_admission.record_identity.v1`, `probantia_admission.submission.v1`, `probantia_admission.loop_outcome.v1`, `probantia_admission.admission_receipt.v1` and `probantia_admission.adapter_protocol.v1`. The other two planned record schemas are declarations, not registered or qualified formats.

The package makes no claim about any result of the planned capabilities. Source, documentation, the validation gates and the archived releases are in the repository at <https://github.com/anulum/probantia-admission>. The licence is AGPL-3.0-or-later; a commercial licence is available.
