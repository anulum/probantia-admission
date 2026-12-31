<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA-ADMISSION — repository foundation
-->

<p align="center">
  <img src="docs/assets/probantia_admission_header.png" width="1280" alt="Probantia Admission — deterministic admission with computed claim ceilings">
</p>

# Probantia Admission

[![Repository correctness](https://github.com/anulum/probantia-admission/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/anulum/probantia-admission/actions/workflows/ci.yml)
[![Documentation](https://github.com/anulum/probantia-admission/actions/workflows/docs.yml/badge.svg?branch=main)](https://github.com/anulum/probantia-admission/actions/workflows/docs.yml)
[![Coverage](https://codecov.io/gh/anulum/probantia-admission/graph/badge.svg)](https://codecov.io/gh/anulum/probantia-admission)
[![PyPI](https://img.shields.io/pypi/v/probantia-admission)](https://pypi.org/project/probantia-admission/)
[![Sponsor](https://img.shields.io/badge/Sponsor-GitHub%20Sponsors-ea4aaa?logo=githubsponsors&logoColor=white)](https://github.com/sponsors/anulum)
[![Buy Me a Coffee](https://img.shields.io/badge/Buy%20Me%20a%20Coffee-anulum-ffdd00?logo=buymeacoffee&logoColor=black)](https://buymeacoffee.com/anulum)
[![License: AGPL v3](https://img.shields.io/badge/License-AGPL_v3-blue.svg)](LICENSE)
[![REUSE status](https://api.reuse.software/badge/github.com/anulum/probantia-admission)](https://api.reuse.software/info/github.com/anulum/probantia-admission)
[![OpenSSF Best Practices](https://www.bestpractices.dev/projects/17490/badge)](https://www.bestpractices.dev/projects/17490)
[![OpenSSF Scorecard](https://api.scorecard.dev/projects/github.com/anulum/probantia-admission/badge)](https://scorecard.dev/viewer/?uri=github.com/anulum/probantia-admission)
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.24905848.svg)](https://doi.org/10.5281/zenodo.24905848)

Probantia Admission is being built to decide, deterministically, whether a piece of scientific evidence submitted by a domain project may enter the record, and how strong a claim it can carry. It covers:

- the record model: record kinds, identity rules, the canonical form and digests;
- the ordered admission gates, from target data present to replay not reproduced;
- the claim-ceiling calculus, which computes a claim's strength from chronology, evaluator and custodian independence and caps, so that no one asserts it;
- receipts that separate digests the verifier recomputed from digests that were only attested;
- the experiment adapter protocol that experiment packages implement;
- golden vectors, published as data.

Probantia Admission is part of the **Scientific Discovery and Experimentation** group (SCIENTIFIC-DISCOVERY-AND-EXPERIMENTATION). The [group and project map](https://github.com/anulum/probantia/blob/main/docs/ecosystem.md) shows the group's seven repositories, their dependencies and where this repository sits.

**What this checkout holds:** the record model, the ten admission gates, the claim-ceiling calculus, the writer of receipts and the interface to an experiment, in the package `probantia-admission`, with the repository's validation tooling and documentation. Full foundation qualification is in progress.

The command `probantia-admission submission decide` decides on a submission, and `probantia-admission receipt write` also keeps the decision as a receipt. It does not replay anything and checks no signature, and it takes the state of custody, the replay and the independence of people as a submission states them.

**What does not exist yet:**

- an adapter of an actual experiment;
- the schemas of the claim ceiling and the golden vector package;
- a decision on the evidence of any actual study.

## Boundary

**What this project owns:**

| Record | Scope |
|---|---|
| Record identity | Record kinds, identity rules, canonical form (RFC 8785) and digests; the observation basis of every value (historical as reported, conditional recomputation, independently verified, blocked by a missing source) |
| Submission | What a domain submits for one use of one attempt or evaluation: its evidence by digest, a verdict or a projection among it as the domain wrote it; the approvals, grants and dispositions; and the facts on custody, counts and replay |
| Loop outcome | What a loop reports to a domain: the domain's verdict unchanged, the decision, and an update of a model only as its owner decided |
| Admission receipt | Admitted, refused or pending, the first failing gate in fixed order, verified and attested digests with the attesting role, and the trust policy digest |
| Claim ceiling | The computed reference and strength with every cap that applied; computed from the facts of the procedure, never stated by a submitter |
| Adapter protocol | What a loop asks of an experiment: a declaration, the inspection of a bundle of files, its outcome and the comparison of two bundles. A later edition will also name planted challenges |
| Golden vector package | Fixture families with hand-stated expectations, shipped as data with a manifest and digests |

**Static imports:** none of the group's repositories; this is the lowest layer. A dependency between the group's repositories is a pinned local release (a wheel and its digest), never a sibling path or an editable install, and it points one way only.

**Records read without importing their code:**

| Source | Records consumed |
|---|---|
| Domain projects | submissions, domain verdicts and replay receipts, as data |
| The evidence-admission contract | the normative gates, caps and receipts this repository implements |
| The custody envelope and the transparency log | verification results and inclusion proofs, owned and operated elsewhere |

**Planned downstream:** Congruentia Benchmark, Probantia, Probantia Experiments, Probantia Registry, Probantia Agent Calibration and Probantia Laboratory Bridge import it.

**Explicit non-claims and operating boundaries:**

- Admission computes no scientific value and no domain verdict, and it returns the domain's verdict unchanged.
- A ceiling is computed at admission and never asserted. A receipt record that another program made carries the ceiling that its author wrote, until `receipt verify` has computed it again.
- A refusal is a first-class record, never an error to be retried away.
- A source digest that was only registered is an attestation; it does not promote a value.

## Current tooling

Repository controls inspect:

- metadata and source attribution;
- workflows and dependency alignment;
- native documentation and repository inventory;
- preflight orchestration.

Metadata declares computational-prototype maturity with eight implemented capabilities, the record model, the submission, the admission gates, the claim ceiling, the receipts, the loop outcome, the adapter protocol and the evidence manifest, and an empty claim inventory.

## Install

The package is published on PyPI ([release notes](https://github.com/anulum/probantia-admission/releases)). It needs Python 3.13.16 or later, up to 3.15:

```bash
pip install probantia-admission
probantia-admission describe
```

The second command prints what the package holds as one JSON report. Each published file carries a PEP 740 attestation from this repository's publication workflow.

## Records

`probantia_admission.record` reads, identifies and stores the nodes and edges of the record graph. A record has one form, its RFC 8785 serialisation, so the SHA-256 of its bytes is its identity. There are 21 node kinds and 25 edge kinds, and the edge table says which kinds an edge may join and what the two nodes must say.

The command `probantia-admission record` verifies a stored record, checks an edge against its two nodes, and turns a document in any JSON layout into the one form. A verified record is well formed; whether it may support a claim is not decided here. See the [record tutorial](docs/tutorials/store-a-record.md), the [record reference](docs/api/record.md) and [Validation](VALIDATION.md#record-identity).

- Use the exact environment in [Contributing](CONTRIBUTING.md).
- Full CI and preflight belong in CI or in an explicitly admitted pre-push environment.
- See [Validation](VALIDATION.md) for the maintained validation scope.

## Admission gates

A submission is a JSON document in one folder with the files that it names: the evidence, the approvals, the envelope, the counts, the scorer, and the records of the judged attempt or evaluation, of grants and of dispositions. The command reads them all, computes the digest of every file and lets ten gates decide:

```text
probantia-admission submission decide submission.json 2026-12-27T09:00:00Z
```

The report states the ground of every gate that refuses with the artefacts it is about, or the ceiling of the admitted submission. The digests that were computed and agree stand apart from those that somebody only attests. After the time the command takes the sealed sets of planted challenges, whose files were made to test a check; an artefact that is one of them is refused. The command exits with 0 when the submission is admitted and with 5 when a gate refuses.

`probantia-admission outcome check` looks at what a loop reports back to a domain: the domain's verdict must be unchanged, only the owner of a model accepts or rejects an update of it, and a refusal states one of the ten grounds. See the [submission tutorial](docs/tutorials/decide-on-a-submission.md), the [gates reference](docs/api/gates.md) and [Validation](VALIDATION.md#admission-gates).

## Receipts

`receipt write` decides like `submission decide` and keeps the decision in a folder, here `store`:

```text
probantia-admission receipt write submission.json 2026-12-27T09:00:00Z policy.txt store role-ad1 "$COMMIT"
```

`role-ad1` is the role that decides, and `COMMIT` holds the commit of the installed program.

The receipt is a record in the one form, with a digest file for `sha256sum`, an edge to what was judged and a page for people. The same submission in the same circumstances has one receipt: a second delivery, also one at the same moment, finds the first and changes nothing. A refusal stays when its repair is admitted, and an edge joins the two. `receipt verify` decides again from the files and compares everything. See the [submission tutorial](docs/tutorials/decide-on-a-submission.md#keep-the-refusal), the [receipts reference](docs/api/receipts.md) and [Validation](VALIDATION.md#admission-receipt).

## Claim ceilings

`probantia_admission.ceiling` computes the strongest claim that a procedure can support, from when the labels were opened, what proves that order, and how far evaluator and custodian stand from the author. The result names the rule that set the ceiling and every limit that applied:

```python
from probantia_admission.ceiling import Procedure, claim_ceiling

study = Procedure(
    reference="physical",
    openings=("sealed_until_after_registration", "opened_before_registration"),
    anchor_tier="external_independent",
    chronology_order="resolved",
    evaluator="distinct_vendor",
    custodian="distinct_vendor",
    envelope_issued=True,
    scores_attested_by_author_only=False,
    reanalysis_with_changed_scorer=False,
)
eligibility = claim_ceiling(study)
print(eligibility.ceiling.strength, "because of", eligibility.set_by)
# development_comparison because of partial_cohort_minimum
```

A ceiling is a bound on procedure and never a result. See the [ceiling reference](docs/api/ceiling.md) and [Validation](VALIDATION.md#claim-ceiling).

## Adapters

An adapter answers for one experiment, so that a loop can ask any experiment the same questions without importing its code. The experiment declares its frozen protocol, its planned units and its words. Then it says whether a bundle of files is accepted, what became of every planned unit, which declared word is the outcome, and whether two bundles agree. `check_adapter` runs an adapter twice over copies of bundles and returns its faults, and `examine_adapter` returns the answers when there are none:

```python
from probantia_admission.adapter import check_adapter

for fault in check_adapter(MyAdapter, [accepted_bundle, refused_bundle]):
    print(fault.code, fault.where, fault.detail)
```

`cohort` counts the units of an inspection for a submission, and each answer has a JSON document, so an experiment can run in a process of its own. See the [adapter tutorial](docs/tutorials/connect-an-experiment.md), the [adapter reference](docs/api/adapter.md) and [Validation](VALIDATION.md#adapter-protocol).

## Evidence manifests

A domain can seal its evidence with a manifest that names every file by its digest. `manifest read` reads such a document of the schema `evidence_manifest_toolkit.manifest.v1` without the tool that sealed it, holds the files against it and says of each claim what it can be about:

```text
probantia-admission manifest read manifest.json result.json conditions.txt
```

A simulated claim can be about a simulator and a measured one about something physical; a claim without evidence supports nothing. A file that no reference means is refused with 2. Nothing is decided by it: joining a claim of a manifest to the records of a submission is planned and will come with the first manifest of a simulated or measured claim. See the [manifest tutorial](docs/tutorials/read-a-manifest.md), the [manifest reference](docs/api/manifest.md) and [Validation](VALIDATION.md#evidence-manifest).

## Intended evidence

A receipt is canonical JSON with a digest file beside it and names its trust policy by digest. The domain's verdict, the refusal and any repair are separate records.

The schemas `probantia_admission.record_identity.v1`, `probantia_admission.submission.v1`, `probantia_admission.loop_outcome.v1`, `probantia_admission.admission_receipt.v1` and `probantia_admission.adapter_protocol.v1` are implemented as prototypes. Neither of the other two planned record schemas is registered or qualified here.

## Documentation and support

The [documentation](https://anulum.github.io/probantia-admission/) has five tutorials, the command, record, gates, manifest, receipts, ceiling and adapter references and the validation tooling. Read also [Architecture](ARCHITECTURE.md), [support](SUPPORT.md), [security reporting](SECURITY.md) and [citation metadata](CITATION.cff). Each release is archived on Zenodo. The DOI badge links the concept DOI, which always resolves to the newest archived release.

**Not claimed:**

- a hosted service;
- a decision on any actual study, its ceiling or a conformance result.

## Licence

Source is licensed under [AGPL-3.0-or-later](LICENSE). A commercial licence is available through the contact in [NOTICE](NOTICE.md).

<p align="center">
  <a href="https://www.anulum.li">
    <img src="docs/assets/protoscience_logo.png" height="44" alt="PROTOSCIENCE">
  </a>
  <br><br>
  <a href="https://www.anulum.li">
    <img src="docs/assets/brand/anulum_aaa_transparent.png" height="70" alt="ANULUM">
  </a>
  &nbsp;&nbsp;&nbsp;&nbsp;
  <a href="https://www.anulum.li">
    <img src="docs/assets/fortis_studio_logo.jpg" height="70" alt="Fortis Studio">
  </a>
  <br>
  <em>Developed by <a href="https://www.anulum.li">ANULUM</a> / Fortis Studio under PROTOSCIENCE</em>
</p>

## Text and data mining reservation

The rightsholder, Miroslav Šotek (ANULUM), expressly reserves the use of the
works in this repository for text and data mining, including the collection of
this content for, and its use in, training, fine-tuning or evaluating machine
learning and artificial intelligence models, in accordance with Article 4(3) of
Directive (EU) 2019/790 and the national provisions transposing it.

No permission for such use has been granted beyond what the licence in
`LICENSE` grants. This reservation does not change that licence: uses the
licence permits remain permitted on its terms, including its attribution and
share-alike conditions.

Reservation made on 2026-12-03. Requests for permission: contact the
rightsholder through the contact listed in this repository.
