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

- any schema of a submission, receipt, ceiling, adapter or golden-vector package;
- any gate or receipt, or the ceiling of an actual study;
- any admitted record.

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

**Limits.** The facts of a procedure are taken as stated: who evaluated, who kept the labels and what an anchor proves is not checked. The gates that refuse a submission before a ceiling is computed are not implemented. A ceiling says what a procedure can support, not what a study found.

## Local and CI entry points

- **Environment:** the selected interpreter and hash-locked dependencies in [Contributing](CONTRIBUTING.md).
- **Named make targets:** inspect their declared local scopes only.
- **Full runs:** full `make ci` and `make preflight` belong in CI or in an admitted pre-push environment.
- **Partial preflight:** records omitted checks as not run and never clears whole-repository acceptance.
- **Public CI:** runs on public material only.

## Evidence limits

- **Ceilings.** A computed ceiling is evidence of procedural strength only, never of scientific truth.
- **Workflows.** A static workflow policy check is not hosted execution.

**The maintained repository controls do not establish:**

- domain correctness;
- a package release;
- hosted acceptance.
