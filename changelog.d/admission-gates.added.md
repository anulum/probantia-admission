<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA-ADMISSION — changelog entry
-->

`probantia-admission submission decide` decides whether a submission may support a claim about one attempt or
evaluation. It reads the submission with the evidence, approvals, grants and dispositions that it names, computes
their digests, and prints the ground of every gate that refuses or the claim ceiling. The envelope, the record of the
counts, the scorers and a replay are listed like the evidence, so every cited digest is computed here or comes with the
role that vouches for it. Each artefact says whether a signed statement inside it was checked and holds. Ten gates look
at a submission in a fixed order; `probantia_admission.gates` offers them to a program. A study that scored no target
can be submitted too, so that such a result does not disappear, and targets that the frozen protocol leaves out of the
scoring have a count of their own. `probantia-admission outcome check` compares what a loop reports to a domain with the
domain's own verdict and the owner's decision. The package ships the schemas `probantia_admission.submission.v1` and
`probantia_admission.loop_outcome.v1`. No admission receipt is written yet.
