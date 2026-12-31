<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA-ADMISSION — repository foundation
-->

# Validation

This checkout's repository foundation is under qualification. Another repository's tests or coverage do not qualify it.

**Not qualified here:**

- any schema of a ceiling or golden-vector package;
- the decision on an actual study.

## Maintained scope

The Python repository controls and their dedicated tests are enrolled in:

- Ruff linting and formatting;
- strict mypy;
- native NumPy-style documentation;
- statement and branch coverage.

**Coverage target:** full meaningful coverage of every maintained source file.

**Test surface:** each repository control exposes a public entry point tested on both success and refusal paths.

## Record identity

The first implemented capability is the record model, `probantia_admission.record`, run as `probantia-admission record verify|verify-edge|project` through the command module `probantia_admission.command`.

**What its tests establish** (`tests/test_record.py`, `tests/test_record_edges.py`, `tests/test_record_files.py`, `tests/test_record_properties.py`, `tests/test_record_schema.py`, `tests/test_canonical_vectors.py`):

- each of the 21 node kinds, stated by hand in every shape it has, keeps its bytes, and its identity is the digest that the standard library computes from the same document;
- every field is required, no other field is taken, and each listed breach of a rule is refused for its own reason;
- at every place of every shape, the reader and the hosted JSON Schema give one answer to a value of each form and to every word of a closed list, except for the rules that the schema's description leaves to the reader;
- every layout of a document, with its members and sets in any order, gives one identity, and only the one form is accepted as the record;
- the edge table equals an independent statement of it for all pairs of node kinds under each of the 25 edge kinds;
- no derived statement passes that is stronger than one it cites, for every pair of bases;
- a record file appears whole or not at all, never replaces a file, and is read only as a regular file with one name;
- each number sample of RFC 8785 is given back as the RFC writes it or refused by name.

**Limits.** That file and folder are synchronised with the disk is not shown by a test, because only a crash of the system would show it. The records of the tests are invented. A verified record is well formed and has the identity it is cited by; nothing here checks what it says, follows a history of records or decides an admission.

## Claim ceiling

The second implemented capability is the claim-ceiling calculus, the function `probantia_admission.ceiling.claim_ceiling`.

**What its tests establish** (`tests/test_ceiling.py`):

- each of the 216 rows of the base table in the evidence-admission contract's calculus is reproduced; the table is written by hand in the tests, and the digest of its lines is that of the document;
- clocks that cannot be compared give no more than an anchor on a shared host;
- each further rule states its own limit, and for every procedure with one or two different openings the ceiling is the smallest of the limits that the rules leave alone;
- for the same procedures, one step more independence in any fact never lowers the ceiling;
- a study of a simulator has no strength as a claim about a measured system;
- a word that a field does not know is refused and never counts as independent.

**Limits.** The facts of a procedure are taken as stated: who evaluated, who kept the labels and what an anchor proves is not checked. A ceiling says what a procedure can support, not what a study found.

## Admission gates

The third implemented capability is the decision of the ten gates, `probantia_admission.gates.decide` and `probantia_admission.gates.refusals`.

**What its tests establish** (`tests/test_gates.py`, `tests/test_conformance_cases.py`):

- each gate refuses for its own ground and names the artefacts it is about, and a sound submission passes all ten;
- for each pair of gates that can refuse one submission together, the earlier one decides, whatever the order of the facts. One pair cannot occur, because an envelope has one state;
- each of the 300 cases of the conformance package for the contract's claim ceiling gets the decision that the tests state: by the digests of version 0.2.0 for its 236 cases, and for the 64 later ones by results that the tests state without asking the package;
- every digest that a submission cites is listed in its role, a listed record that nothing cites is refused, and each role is held to its bytes, its owner and its attempt;
- a submission that contradicts itself is refused before any gate looks at it.

`tests/test_planted_set.py` holds submissions against the sealed sets of planted challenges:

- an artefact that is a file of a sealed challenge is refused in each role, by the cited digest and by the bytes that were read, and the report names it and every set;
- a set that names no files, or that is given twice, ends the command with nothing decided;
- a decision without a set keeps the receipt that it had before there were sets, and a receipt that rests on sets is verified only with the same ones;
- a set that Probantia Experiments sealed is read with the digest that it printed.

**Limits.** The facts of a submission are taken as stated where nothing here can check them; the page of the gates in the documentation lists them. The contract names no ground for a superseded artefact; the seventh is our reading, and the package states it as one.

## Submission

The fourth implemented capability reads a submission from files, `probantia-admission submission decide`.

**What its tests establish** (`tests/test_submission.py`, `tests/test_document_schemas.py`):

- the digests, grants, dispositions and repairs are those of real files in a folder, and bytes that changed are noticed;
- a disposition counts from its second on, only the role that withdrew restores, and a withdrawal and a restoration in one second are refused when the state depends on their order;
- each member is required, no other is taken, and a file is reached by its name only;
- a signed statement that does not hold refuses whatever the envelope says, and one that nobody checked is named in the report;
- one role is never the author for one artefact and another person for a second, and a repair names no refusal of a later time;
- the shipped JSON Schemas and the readers accept and refuse the same documents, except for the rules that a schema's description leaves to the reader;
- evidence of any length is read piece by piece, and a report that cannot be written never looks like an admission.

**Limits.** A withdrawal that a submission does not list is not seen. The records of the tests are invented.

## Admission receipt

The sixth implemented capability keeps a decision, `probantia-admission receipt write` and `probantia-admission receipt verify`.

**What its tests establish** (`tests/test_receipts.py`, `tests/test_receipt_schema.py`):

- the same submission in the same circumstances finds the first receipt, for another role, another commit and a later time; a withdrawal in effect, another policy, a grant less and other bytes of any file each give a receipt of their own;
- every digest that a sound submission cites, in any role, stands in the receipt as computed here or as attested;
- a judged record of another attempt and a signed statement that does not hold are refused with a receipt;
- eight programs that deliver at the same moment share one receipt;
- a program that is killed, at thirty moments, leaves only whole files, and the next delivery ends with all four;
- a receipt or companion that was altered is reported, by a second delivery and by `receipt verify`, and nothing in the store changes;
- a refusal stays when its repair is admitted, and the edge between them holds;
- a stored receipt fits the shipped JSON Schema, whose receipt part is that of the record schema.

**Limits.** That a file survives a crash of the system is not shown by a test. The role, the commit and what an attestation says are taken as stated, and no signature is checked.

## Loop outcome

The fifth implemented capability checks what a loop reports to a domain, `probantia-admission outcome check`.

**What its tests establish** (`tests/test_outcome.py`, `tests/test_outcome_command.py`, `tests/test_document_schemas.py`):

- a changed verdict, an update that its owner did not decide and a ground in free text are each found, in one agreed order;
- an answer counts only when it is written in the owner's role, is about this proposal and says what the outcome reports.

**Limits.** Whether the role that a decision names as owner owns the model is not known here.

## Adapter protocol

The seventh implemented capability asks an experiment and checks how it answers, `probantia_admission.adapter`.

**What its tests establish** (`tests/test_adapter.py`, `tests/test_adapter_schema.py`):

- a small experiment that counts the lines of real files has no fault, in the process of the check and in processes of its own;
- each of its variants with one fault is found with that fault and no other: an answer that names its folder, depends on the order of the questions or changes; a file, a folder or a byte that is written into a bundle; a unit that is left out, repeated or out of order; an undeclared word; an outcome for a refused bundle and none for an accepted one; an exception and an end of the program;
- an examination holds the same answers as the adapter gives for each bundle and each pair, in their places, with the digest of every file, and holds nothing when a fault shows;
- the counts of twelve planned units, a warm-up, eight excluded and three scored, pass the ninth gate, and the same units with an excluded one called scored do not;
- a document is refused at its place for each rule that it breaks, also beyond 16 MiB, and an instance made by a program is held to the same rules when it is written;
- the shipped JSON Schema and the reader give one answer at every member, except for the rules that the schema's description leaves to the reader.

**Limits.** The experiment of the tests is invented, and no actual study has been connected. The check sees only what its bundles show, runs the adapter with its own rights, and does not stop one that never returns.

## Evidence manifest

The eighth implemented capability reads an evidence manifest, `probantia-admission manifest read`.

**What its tests establish** (`tests/test_manifest.py`, `tests/test_manifest_form.py`, `tests/test_canonical_form.py`):

- at every member of a manifest, taken away, added, emptied or given another type, the reader and the JSON Schema of the manifest, a copy with a fixed digest, give one answer;
- two rules that no schema can state are held: one identifier belongs to one claim, and nobody reproduces their own claim independently;
- a file is found by its digest, its length and its basis in any order, and a file that was altered by one byte or belongs to no reference is refused;
- the canonical form of a JSON document with fractions is that of RFC 8785, and a document with a number that binary64 would change has none;
- the origin alone says what a claim supports, whatever its maturity, its verdict and its validation say.

**Limits.** The manifests of the tests are invented. No signature is looked at, and the bytes that nobody handed over are not known to exist.

## Local and CI entry points

- **Environment:** the selected interpreter and hash-locked dependencies in [Contributing](CONTRIBUTING.md).
- **Named make targets:** inspect their declared local scopes only.
- **Full runs:** full `make ci` and `make preflight` belong in CI or in an admitted pre-push environment.
- **Partial preflight:** records omitted checks as not run and never clears whole-repository acceptance.
- **Public CI:** runs on public material only.

## Release

The package is published on PyPI. Each release's build job requires two byte-identical builds of the wheel and the source archive before it writes the manifest, a second job builds the tag again on another machine, and each published file carries a PEP 740 attestation from this repository's publication workflow. The release steps are in the repository's RELEASING.md.

## Evidence limits

- **Ceilings.** A computed ceiling is evidence of procedural strength only, never of scientific truth.
- **Workflows.** A static workflow policy check is not hosted execution.

**Proved statements.** Nine statements about the canonical form, integers, exit codes and the packaged descriptor are proved with Lean, and the tests compare the package with the proved functions on 274 cases. The page `docs/proofs.md` names each statement and what stays outside.

**The maintained repository controls do not establish:**

- domain correctness;
- hosted acceptance.
