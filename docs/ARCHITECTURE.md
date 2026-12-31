<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA-ADMISSION — repository foundation
-->

# Repository architecture

## Current executable tooling

**What it contains:** the repository's metadata, source-provenance, workflow, dependency-alignment, documentation, inventory and preflight controls.

**What each control does:** it inspects its fixed, declared local scope.

**What received metadata cannot do:** select another acceptance policy or grant domain authority.

Foundation qualification is in progress.

## Record model

**One form.** A record is one JSON object in its RFC 8785 serialisation. The SHA-256 of these bytes is its identity, and no identifier stands inside the bytes. A set stands in the ascending order of its members' canonical bytes, so one set has one form.

**Two shapes.** A node says one of 21 kinds of thing. An edge joins two nodes by their digests, under one of 25 kinds; the closed edge table names the node kinds it may join and what the two nodes must say.

**Producer.** Each record names its schema, the distribution, version and source commit that wrote it, and an opaque role. It has no field for a person; whether a role or a text betrays one is not checked.

**No binary fraction.** An amount is a decimal text with one spelling, and every other number is an integer within ±9007199254740991. Programs that agree on the values therefore write the same bytes. Text is not normalised.

**What a statement rests on.** Each statement about an outcome names its basis and the statements it is derived from. The edge `derives` refuses a derived statement that is stronger than one it cites, and an unavailable outcome supports no value.

**Files.** A record is written into a file without a name, synchronised and then given its name, which fails when the name exists. It is read only from a regular file that has one name.

**Layers.** The command stands above the groups `describe`, `manifest`, `outcome` and `receipt`. Below them lies `submission`, then the reader of a submission document and `adapter`, then the gates, the reader of named files and the one of the adapter's documents, then `record`, the ceiling and the reader of a manifest, then the reader of the form, the canonical form of any JSON document, the edge table, the file access and the reports, then the payload types, then the strict JSON reader. The import check of the repository holds this order.

## Submission and gates

**Facts are read where they can be.** The document names files, and the program computes their digests and reads grants and dispositions from records. A digest is cited and computed again. Every cited digest is that of a listed artefact, also for the envelope, the counts, the scorers and a replay, so nothing is cited that has neither a file nor somebody who vouches for it. Whether an envelope was issued, whether only the author vouches for what scores rest on and whether a reanalysis changed the scorer follow from other members, so the document has no member for them.

**What a check was tested with is no evidence.** The program that decides can be given the sealed sets of planted challenges. It reads the digests of their files and nothing else of them, needs no package that makes such challenges, and refuses every artefact that is one of the files.

**The order is fixed.** Each of the ten gates looks at one kind of fault. The first one that refuses gives the ground of the decision.

**The same files give the same report.** The time of the decision is an argument. The report names every grant and disposition that was read, so that a reader who knows the archive finds what was left out.

**A domain keeps its verdict.** The gates never read it. The check of a loop outcome compares the carried verdict with the record of the domain's verdict that the caller names.

## Manifests

**A manifest is evidence and no submission.** The reader takes over what the domain's own tool stated, computes the digests of the files that are handed over, and refuses a file that no reference means. It makes no record of it and calls no gate.

**The origin bounds the claim.** A simulated claim is about a simulator and a measured one about something physical. A claim that a program only ran, or that rests on no evidence, supports neither, whatever its maturity or verdict says.

**Two canonical forms.** A record allows no binary fraction. The document behind a reference of a manifest may hold one, so its RFC 8785 form is made by a function of its own, which refuses a number that binary64 would change.

## Receipts

**One decision, one receipt.** A receipt lies in its store under the digest of the decision context: the submission, the trust policy, the judged record, the digests computed from the files, the grants and dispositions with whether they were in effect, a repaired refusal, the sealed sets of planted challenges and the edition of the rules. The time is stated in the receipt and is no part of the context.

**A second delivery finds the first.** Creating a file under a name that exists fails, so of many programs one stores its receipt. The others read it, decide again as of its time and return it when both agree. No lock and no order of events is needed.

**What follows from a receipt can be made again.** The digest file, the edges and the page for people are computed from the receipt and its submission. A missing one is added, and one that differs is reported.

## Adapters

**The same questions for every experiment.** An adapter declares its protocol, its units and its words once. Then it is asked about whole bundles of files: whether a bundle is accepted and what became of each planned unit, which declared word is the outcome, and whether two bundles agree. The package imports no experiment, and no answer names the bytes that it is about.

**A broken experiment refuses nothing.** The check asks an adapter everything twice, over copies in other folders and in the opposite order. An exception, a changed answer, a missing unit or an undeclared word is a fault of the adapter and never a finding about a bundle.

**The counts follow from the inspection.** Every planned unit has one state, so the counts of a submission are counted and not written by hand.

## Intended domain boundaries

| Record | Responsibility | Required evidence |
| --- | --- | --- |
| Record identity | Kinds, identity, canonical form and digests | Canonical bytes and their digest; the observation basis set by the verifier |
| Submission | What a domain submits | The judged attempt or evaluation; the digest of each artefact, a verdict or projection among them; the rights per use; the facts on custody, counts and replay |
| Loop outcome | What a loop reports to a domain | The domain's verdict unchanged, the ground of a refusal, the owner's decision on an update |
| Admission receipt | The admission decision | Status, first failing gate, verified and attested digests, policy digest |
| Claim ceiling | The computed claim strength | Reference, strength and every applied cap |
| Adapter protocol | The contract experiments implement | The declaration, the answers to three questions and their refusal forms |
| Golden vector package | Shared conformance data | Manifest, hand-stated expectations and digests |

## Isolation

- **No domain code.** Domain models and oracles are never imported; their outputs arrive as data.
- **Deterministic and offline.** Admission uses no network and no clock other than the recorded times it is given.
- **Dependencies.** A dependency between the group's repositories is a pinned local release (a wheel and its digest), never a sibling path or an editable install, and it points one way only.

## Planned record schemas

- `probantia_admission.record_identity.v1`
- `probantia_admission.submission.v1`
- `probantia_admission.loop_outcome.v1`
- `probantia_admission.admission_receipt.v1`
- `probantia_admission.claim_ceiling.v1`
- `probantia_admission.adapter_protocol.v1`
- `probantia_admission.golden_vector_package.v1`

The first four of them and the adapter protocol are implemented here as prototypes, with their schemas in `schemas/`. The other two are planned identifiers, and neither of them is registered or qualified here.

Read [validation tooling](validation-tooling.md) for the executable repository interfaces.
