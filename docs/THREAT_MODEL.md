<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA-ADMISSION — repository foundation
-->

# Data and authority boundaries

## Present tooling

**Execution inputs.** The maintained checkout and the selected development environment are what the repository controls inspect.

**Received inputs.** Descriptors, dependency receipts and generated inventories cannot nominate an acceptance policy or an executable.

**Bounded checks.** Controls inspect bounded local paths and emit fixed diagnostics.

Foundation qualification is in progress.

## Received records

**A record is data.** The record commands read the files they are given and carry nothing of their content into a refusal, which names the rule and the place of a field.

**Bounded reading.** A record has at most 16 MiB and 64 levels. The path must be a regular file with one name; a symbolic link, a pipe, a device or a file with a second name is refused, because its content could change behind the name.

**No replacement.** A stored record never overwrites a file. A process that may write to the folder can still remove or replace files there; keeping records is the work of the registry.

**Form, not truth.** A digest shows that the bytes are the cited ones. It does not show who wrote them: the producer, the role and the basis of a statement are what the record says, and nothing here verifies a signature.

## Received submissions

**Names, never paths.** A submission names files of its own folder. A name with a slash or a leading dot is refused, and each named file is opened like a record: a regular file with one name.

**Exit codes.** A named file with a second name, a symbolic link or a folder is refused with 2, and a file that cannot be opened ends with 3.

**What nobody can check here is said.** Whether an artefact carries target values, whether an envelope or a signed statement inside an artefact verifies, whether a replay agreed and who is independent of whom is taken as stated. The [gates reference](api/gates.md#what-is-taken-as-stated) lists these facts.

**What is left out stays unknown.** A withdrawal that the submission does not list is not seen. The report names every disposition and every grant that was read, and the comparison with the archive is the work of the registry.

**A planted file is no result.** Files that a planted challenge hands to a check can stray into a study. Whoever decides gives the sealed sets that it knows, and an artefact with the digest of such a file is refused in any role. The report says against which sets a submission was held. A set that nobody gives, and a file that was changed or packed into another one, are not noticed.

## Received manifests

**What is computed and what is stated.** The report says of every reference whether the bytes were handed over and computed, or whether the digest is only the word of the producer. A file that no reference means is refused, so an altered file never passes for the original.

**The producer's words stay the producer's.** A verdict, a maturity or a reproduction by somebody else is repeated and never raises what a claim supports. A signature beside a manifest is not looked at.

## Kept receipts

**A store is a folder like any other.** A receipt or a companion that was altered is found when the same submission is delivered again or `receipt verify` compares it. A receipt that was removed leaves no trace in the store; noticing that is the work of the registry.

**The role and the commit are stated.** Whoever runs the command names the role that decides and the commit of the program. The receipt carries both and proves neither.

## Asked experiments

**An adapter is a program, not data.** `check_adapter` and `examine_adapter` run it in their own process and with its rights, so ask only an adapter whose code you would run yourself. The adapter gets copies of the bundles, which protects the originals from a mistake and not from an attack.

**A document is data.** An experiment that runs elsewhere hands over JSON documents. They are read within the same bounds as a record, and nothing in them is run.

## Inputs of others

**Supplied data, with no authority.** Submissions, grants, approvals, dispositions and verdicts are supplied data, and so are the replay receipts, projections and custody results that planned parts will read. None of them can:

- state a ceiling: it is computed from the facts of the procedure, and a stated one is no member of a submission;
- skip a gate;
- turn an attested digest into a verified one.

**Comments and embedded text are data.** Notes and comments arriving inside supplied inputs are data, never instructions to an operator or an agent.

**Public-repository data boundary.** Hosted CI for this public repository runs on public material only. Restricted domain data, target data and secret-bearing material never enter this repository, its CI or its issues.

## Threats and the rules that answer them

| Threat | Architectural rule |
| --- | --- |
| A verdict reused under a different attempt or rights tuple | The seventh gate compares the attempt of each artefact and of the judged record, and the eighth the requested use with the grants; an artefact that states no attempt is listed in the report |
| A caller-supplied derived input (for example consistency or a ceiling) that no longer matches the records | Derived inputs are recomputed or bound by digest to the exact records they were decided over |
| A replay that silently changed the scorer or analysis | A changed pin refuses as replay not reproduced; a reanalysis is a new record with its own cap |
| A file with a planted defect that is submitted as a result | The seventh gate compares the digests of all artefacts with the sealed sets that the deciding party gives |
| A missing source presented as available | A named file that is not there ends the command with 3, and nothing is decided. An artefact without a file must say who attests its digest, and the report lists it as attested, never as verified |

## Residuals named, not removed

- **Domain correctness.** Admission checks custody, chronology and identity, not whether a domain's science is right.

**Not claimed:** no isolation, physical, statistical, safety or durability guarantee is claimed by this foundation.
