<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA-ADMISSION — gates reference
-->

# Admission gates

Ten gates look at a submission in a fixed order. The first one that refuses decides, and its ground names the artefacts it is about. A submission that passes all ten gets the [ceiling](ceiling.md) of its procedure.

A refusal is no verdict on a result and an admission is none either. A failed study with sound records is admitted, and it stays failed.

## The gates in their order

| Ground | Refuses | Names |
| --- | --- | --- |
| `target_data_present` | An artefact that carries target values. | The artefact. |
| `custody_invalid` | A custody envelope that does not verify, and an artefact with a signed statement that does not hold, whatever the envelope says. | The envelope or the artefact. |
| `custody_stale_without_existence_anchor` | An envelope whose key has expired or was revoked, when no anchor that the signer cannot write shows that the envelope is older. | The envelope. |
| `custody_unavailable_at_admission` | An envelope that could not be checked. When no envelope was ever issued: an artefact for which only the author vouches. | The envelope or the artefact. |
| `withdrawn_active` | An artefact that its owner has withdrawn, and a judged record that was withdrawn. | The artefact or the record. |
| `custody_digest_mismatch` | An artefact whose bytes have another digest than the cited one. | The artefact, by the cited digest. |
| `attempt_identity_mismatch` | An artefact of another attempt, a judged record of another attempt, an artefact or a judged record that has been superseded, and a file of a [planted challenge](#files-of-a-planted-challenge). | The artefact or the record. |
| `use_not_covered_by_rights` | Evidence for which no approved grant permits exactly the requested use, and an approval that no grant in force refers to. | The evidence or the approval. |
| `cohort_accounting_mismatch` | Counts that do not add up, a missing, abstained or excluded target without a reason, or another number of openings than of scored targets; in a study that scored none, than of enrolled ones. | The record of the counts. |
| `replay_not_reproduced` | A replay that did not give the recorded result, and an original or a replay with another scorer than the frozen one, whether the submission states it or the judged evaluation names it. | The replay or the scorer. |

`decide` returns the first refusal or the eligibility. `refusals` returns every gate that refuses, so that a submitter can repair everything at once; only the first is the ground of the decision.

## The roles of the artefacts

Every digest that a submission cites belongs to one of its artefacts. So each one was computed here from a file, or somebody vouches for it, and the gates look at all of them for a withdrawal, other bytes and another attempt.

| Role | What it is | Cited in |
| --- | --- | --- |
| `evidence` | What the claim rests on. | A grant. |
| `approval` | What allows a grant. | The grant. |
| `envelope` | The custody envelope, once it was issued. | `envelope` |
| `counts` | The record of the counts. | `cohort` |
| `scorer` | The scorer that was used and the frozen one, often the same. | `scorer_sha256`, `frozen_scorer_sha256` and the judged evaluation. |
| `replay` | The record of the replay, when there was one. | `replay` |

An envelope, a record of counts, a scorer or a replay that is cited and not listed in its role is a fault of the document, and so is one that is listed and cited nowhere. A digest has one role. When the counts stand in a file that is evidence as well, give them a file of their own.

A scorer that only the judged evaluation names may be missing from the list. The tenth gate then refuses an original and a replay, and names the digest; a reanalysis must list it.

## The counts

Four things that look alike are kept apart: a target without an outcome (`missing_acquisition`), a target for which the candidate gave no forecast (`candidate_abstained`), a target with an outcome that the frozen protocol leaves out of the scoring (`excluded_by_protocol`) and a target whose score is zero (`scored_zero`). The counts add up when all of these hold:

- `enrolled` is `observed` and `missing_acquisition` together;
- `observed` is `paired`, `candidate_abstained` and `excluded_by_protocol` together;
- `scored_zero` is at most `paired`;
- the procedure states as many openings as there are paired targets or, when none is paired, as there are enrolled ones. A target whose opening is not recorded counts under `missing` there, which lowers the ceiling and is no fault of the counts.

An excluded target stays among the enrolled and the observed ones, so nobody can take it for one that never was. It counts as excluded only when the protocol named the rule before the first outcome was opened. A target that was dropped later for another reason has no count, and the numbers do not add up without it.

## The rights

A grant permits one use of one artefact: its derivative scope, the use, the audience and the purpose must all be those of the request. It counts only when the approval that it refers to by digest is among the artefacts of the submission and its bytes were read. An approval that somebody only attests covers nothing. An approval that no grant in force refers to is refused by the same gate, so the withdrawal of a grant also names its approval. The other roles need no grant. The rights of an earlier version do not cover a revised one, because its bytes have another digest; a grant for something that the submission does not list is read and covers nothing.

## Withdrawn, restored, superseded

A disposition is a record of its own, and its authority is the role that wrote it. Dispositions count from the second in which they take effect:

- a withdrawn artefact is refused until every role that withdrew it has restored it; one restoration ends all earlier withdrawals by the same role;
- a restored artefact is judged like any other. The restoration alone admits nothing: the rights and the ceiling are looked at again;
- a superseded artefact is refused, and a new submission names its replacement. An artefact that is both withdrawn and superseded counts as withdrawn;
- the record of the judged attempt or evaluation can be withdrawn, restored and superseded like an artefact, also when the evidence that it is about is not;
- a grant that is withdrawn or superseded permits nothing;
- a withdrawal and a restoration of one artefact by one role that took effect in the same second have no order. When the state depends on it, nothing is decided and the command exits with 2;
- a disposition about something that the submission does not list is refused in the same way.

## Files of a planted challenge

A planted challenge hands files to a check to find out what it notices, and in some of them somebody has planted a defect. `probantia-experiments challenge seal` makes them. None of these files is a result, whether it has a defect or not, and one that strays into a study must not become evidence.

The party that decides gives the sealed sets of the challenges that it knows of. A set names every file by its digest and does not say which ones have a defect. An artefact whose cited digest, or whose bytes, are those of such a file is refused by the seventh gate, in whatever role it stands: it belongs to the challenge, and to no attempt. The report lists each set in `planted_sets`, with its digest and the number of its files, and every such artefact in `planted_sha256s`. Both lists are empty when no set was given, so a decision that was held against none says so.

- Only the members `schema_id` and `cases` of the form `probantia_experiments.planted_challenge_set.v1` are read. A set that names no file, or names it otherwise than by a SHA-256, is refused, and nothing is decided.
- The submission itself has no member for this. Whoever submits a planted file may not know that it is one.
- A planted file inside another file, or one that was changed by a byte, has another digest and is not found.

## Six readings of the contract

The ten gates and their order come from the evidence-admission contract of the programme, which is not published. It leaves six cases open, and this package decides them so:

- a target that was observed and that the frozen protocol excludes from the scoring has a count of its own;
- without an envelope, an artefact for which only the author vouches is refused by the fourth gate;
- a superseded artefact is refused by the seventh gate. The eighth would be untrue, because a grant for exactly this artefact may exist;
- the authority behind a disposition is the role in its record, not a name that the submission states;
- a file of a planted challenge is refused by the seventh gate. The contract does not know such files; its seventh gate is the one that asks whether an artefact belongs to the attempt;
- an original with another scorer than the frozen one is refused by the tenth gate, like a replay. A reanalysis with another scorer is admitted, and its ceiling is `internal_development` at most.

## Deciding on files

The [submission tutorial](../tutorials/decide-on-a-submission.md) shows a decision from the first file to the ceiling.

```text
probantia-admission submission decide SUBMISSION AT [SET ...]
```

`SUBMISSION` is a JSON document of the form `probantia_admission.submission.v1`. It lies in one folder with every file that it names. A name has at most 128 characters, all of them ASCII letters, digits, underscores, dots or hyphens, and begins with a letter, a digit or an underscore; a path or a space is refused. A name of nothing but capitals and underscores, such as `SUBMISSION`, is refused too, because a report calls the arguments of a command so. `AT` is the time of the decision, such as `2026-12-27T09:00:00Z`. The clock is never read, so the same files give the same report on every day. Each `SET` is the sealed set of a [planted challenge](#files-of-a-planted-challenge); a report calls the first of them `SET 1`.

| Member | Holds |
| --- | --- |
| `schema_id` | `probantia_admission.submission.v1`. |
| `artifacts` | Each artefact: `name`, its [`role`](#the-roles-of-the-artefacts), the cited digest `sha256`, and either its `file` or an `attestation`; `attempt_id`, or null when it states none; `carries_target_data`; `signed_statement`. |
| `attestation` | Of an artefact without a file: in `attested_by` whether the `author` or an `other_person` vouches for the digest, in `attesting_role_id` the role of that person, and in `signed` whether the statement is signed. Beside an issued envelope every attestation must be signed. One role is the author or another person in all attestations of a submission, never both. |
| `signed_statement` | What the check of a signed statement inside the artefact gave: `verified`, `unchecked` when nobody could check it, or `invalid`; `none` when there is no such statement. An invalid one is refused by the second gate. An unchecked one passes, and the report names the artefact. |
| `subject` | The file of the judged record, an [`attempt_ref` or `evaluation_ref`](record.md). The bytes that the attempt or the result has in its domain must be listed evidence. An attempt with another `attempt_id` than the submission is refused by the seventh gate. |
| `grants`, `dispositions` | The files of [records](record.md) of these kinds, each record once. |
| `repairs` | Null, or the files of three records: the receipt of an earlier refusal, the attempt or evaluation that it refused, and the edge `refuses` between them. [`receipt write`](receipts.md) stores the first and the third; a refusal that was only reported cannot be named. |
| `envelope`, `requested_use`, `cohort`, `submitted_as`, `scorer_sha256`, `frozen_scorer_sha256`, `replay`, `attempt_id` | The facts that the gates compare. |
| `procedure` | The facts of the [ceiling](ceiling.md). `openings` gives the number of scored targets with each opening, or of enrolled targets when none was scored, together at least one and at most 1,000,000. |

Three facts of the procedure are no members, because they follow from the rest: whether an envelope was issued, whether only the author vouches for something that scores rest on, which is evidence, the counts, a scorer or a replay, and whether a reanalysis changed the scorer.

The report names every gate that refuses with what it is about: each digest, and the name of the artefact, or null for the judged record and for a scorer that is not listed. `subject_sha256` is the identity of the judged record. `verified_sha256s` lists the digests that were computed from the files and are the cited ones, and `attested` those that somebody only attests, each with the role and whether it is signed. An artefact with other bytes stands in neither list; the sixth gate names it. The report also lists the artefacts that state no attempt, those with a signed statement that nobody checked, and every grant and disposition that was read with whether it was in effect.

## Checking what a loop reports

```text
probantia-admission outcome check OUTCOME VERDICT
```

`OUTCOME` is a document of the form `probantia_admission.loop_outcome.v1`, and `VERDICT` is the record of the domain's own verdict.

| Member | Holds |
| --- | --- |
| `schema_id` | `probantia_admission.loop_outcome.v1`. |
| `submission_sha256` | The digest of the submission; null only when nothing was submitted. |
| `domain_verdict` | The domain's verdict in the form of a [`verdict_ref`](record.md): where it stands, its value, its scope and its authority. |
| `loop_status`, `ground`, `pending_reason` | `admitted`, `refused`, `pending` or `not_submitted`, the ground of a refusal, and why a decision is pending. |
| `owner_update`, `proposal_sha256` | `none`, `proposal_pending_owner_decision`, `accepted_by_owner` or `rejected_by_owner`, and the digest of the proposed update of a model. |
| `owner_decision` | The file of the owner's decision, a record in the folder of `OUTCOME`; null as long as the owner has not accepted or rejected. |

The check finds three things, in this order:

| Diagnostic | Found when |
| --- | --- |
| `domain_verdict_altered` | The outcome refers to the domain's verdict in any other way than the record: another value, scope, authority, place or source. |
| `domain_update_authority` | An update of a model is reported as accepted or rejected without a decision that is written in the owner's role, about this proposal and with this answer. Also: `none` with a proposal, a pending update without one, either of them with a decision, or an unknown word. An owner who defers an answer leaves the update pending, and the outcome cites nothing. |
| `refusal_ground_not_closed` | A refusal states none of the ten grounds, or another status states a ground. |

## Exit codes

| Code | Meaning |
| --- | --- |
| 0 | The submission is admitted, or the outcome is sound. |
| 2 | A document or a record does not have its form, or two of them contradict each other. Also a named file that is a folder, a symbolic link or no regular file, or that has a second name. The `status` of the report is `refused`: the document is refused, and nothing was decided. |
| 3 | A file is unavailable, or the report could not be written. The codes 4 and 5 stay when it cannot be written. |
| 4 | The invocation is invalid. |
| 5 | A gate refuses: the `status` is `decided` and the `admission_status` is `refused`. Or an outcome that has its form breaks one of the three rules: the `status` is `malformed`. |

A study that scored no target, because the candidate abstained every time, the protocol excluded every target or no outcome could be acquired, is submitted like any other. Its procedure is judged by the openings of the enrolled targets, and the domain's verdict stands as it is.

## What is taken as stated

Digests, records, times and counts are compared. These facts cannot be checked here and are taken as stated:

- whether target values were found in an artefact;
- the state of the custody envelope, and whether an anchor shows that it is older;
- what the check of a signed statement inside an artefact gave: this package checks no signature;
- that a role is the author or another person, as its attestation says;
- whether a replay agreed;
- the digest of the frozen scorer, and that of the one that was used when an attempt is judged; the record of an evaluation names its scorer, and one that is not the frozen one counts whatever the submission states;
- the counts of the cohort, also that an excluded target was left out by a rule of the frozen protocol, and the facts of the [procedure](ceiling.md#what-is-not-decided-here);
- the attempt of an artefact, also when it states none;
- that no disposition was left out: a withdrawal that is not listed is not seen;
- that a listed grant is in force, since a grant has no time of its own;
- that the refused artefact of a repair and the new submission belong together;
- that the role which a decision names as owner owns the model;
- the status, the ground and the submission of a loop outcome: no decision is computed again, and the digest of the submission is not compared;
- that `VERDICT` is the domain's own: the report gives the role that wrote it, and the domain's record behind it is not opened.

The report names every grant and every disposition that was read, so that a reader who knows the archive can find what was left out.

`Submission` will grow with the parts that are still planned, so its fields are not stable yet.

::: probantia_admission.gates

::: probantia_admission.submission

::: probantia_admission.outcome
