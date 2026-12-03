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

These are planned identifiers. None of them is registered or qualified here.

Read [validation tooling](validation-tooling.md) for the executable repository interfaces.
