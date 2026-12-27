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

**Files.** A record is written under a hidden name, synchronised and then given its own name, which fails when the name exists. It is read only from a regular file that has one name.

**Layers.** The command stands above the two groups `record` and `describe`. The reader of the form, the edge table and the file access lie below `record`, then the payload types, then the strict JSON reader. The import check of the repository holds this order.

## Intended domain boundaries

| Record | Responsibility | Required evidence |
| --- | --- | --- |
| Record identity | Kinds, identity, canonical form and digests | Canonical bytes and their digest; the observation basis set by the verifier |
| Submission | What a domain submits | Verdict verbatim, projection digest, replay receipt, rights per use |
| Admission receipt | The admission decision | Status, first failing gate, verified and attested digests, policy digest |
| Claim ceiling | The computed claim strength | Reference, strength and every applied cap |
| Adapter protocol | The contract experiments implement | Declared operations and their refusal forms |
| Golden vector package | Shared conformance data | Manifest, hand-stated expectations and digests |

## Isolation

- **No domain code.** Domain models and oracles are never imported; their outputs arrive as data.
- **Deterministic and offline.** Admission uses no network and no clock other than the recorded times it is given.
- **Dependencies.** A dependency between the group's repositories is a pinned local release (a wheel and its digest), never a sibling path or an editable install, and it points one way only.

## Planned record schemas

- `probantia_admission.record_identity.v1`
- `probantia_admission.submission.v1`
- `probantia_admission.admission_receipt.v1`
- `probantia_admission.claim_ceiling.v1`
- `probantia_admission.adapter_protocol.v1`
- `probantia_admission.golden_vector_package.v1`

The first of them is implemented here as a prototype, with its schema in `schemas/`. The other five are planned identifiers, and none of them is registered or qualified here.

Read [validation tooling](validation-tooling.md) for the executable repository interfaces.
