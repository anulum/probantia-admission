<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA-ADMISSION — adapter reference
-->

# Adapters

An adapter answers for one experiment. A loop can ask any experiment the same questions, and neither of them imports the code of the other: the experiment keeps its own rules, words and files, and the loop reads only what this page describes.

An experiment is asked about a bundle: a folder with the list of its files, as `bundle_at` returns it. The question is always about the whole bundle, because what holds for one unit may depend on the units before it.

## The declaration

An adapter says once, before it is asked about any bundle, what it serves.

| Member | Holds |
| --- | --- |
| `schema_id` | The edition of the interface, `probantia_admission.adapter_protocol.v1`. |
| `name` | A name for the experiment, which means nothing here. |
| `freeze_sha256s` | The digests of its freezes in their order, at least one. The last is that of the frozen protocol that the experiment serves. |
| `units` | Every planned unit in the order of the protocol, each with a `name` of its own and a `parent`: what it is a part of, such as the specimen of a repeated measurement, or null. A parent is carried as stated and never counted. |
| `refusal_grounds` | Every ground on which the experiment can refuse a bundle, at least one. |
| `outcome_words` | Every word that the outcome can have, at least one. |
| `decided_by` | `experiment` when the experiment computes the outcome, `domain` when the domain returns it. |
| `scorer_sha256` | The digest of the scorer. |

## The three questions

| Question | Answer |
| --- | --- |
| `inspect(bundle)` | An inspection. `ground` is null for an accepted bundle, or one declared ground. `units` gives every planned unit of an accepted bundle once, in the order of the declaration, and is empty for a refused bundle. |
| `outcome(bundle)` | The outcome of an accepted bundle: one declared `word`, in `scored_zero` the number of scores that are exactly zero, and `decided_by` as declared. A refused bundle has no outcome, and the answer is `None`. |
| `compare(first, second)` | A comparison. `result` is `agrees`, `differs` or `undecided`. `deciding` lists what the result rests on: the differences that count, or what stands in the way of a decision; it is empty exactly when the bundles agree. `reported` lists differences that change nothing. |

A refused bundle is an answer. An experiment that breaks, or that answers in another form, has refused nothing: that is a fault of the adapter.

An answer never says which bytes it is about. Whoever asks computes the digests of the bundle.

## The states of a unit

| State | Is |
| --- | --- |
| `scored` | The unit was observed and has a score. |
| `abstained` | It was observed, and the candidate gave no forecast. |
| `excluded` | It was observed, and the frozen protocol leaves it out of the scoring. A unit that only warms something up belongs here. |
| `missing` | It was not observed. |

Every state but `scored` has a `reason`, and a scored unit has none.

`cohort` turns an inspection into the counts of a [submission](gates.md#the-counts). The number of zero scores comes from the outcome, and the digest from the caller: it names the record that states the counts, for which the document of the inspection can serve. The number of openings stands in the submission alone, so the ninth gate notices an excluded unit that an inspection calls scored.

## Checking an adapter

`check_adapter` takes what makes an adapter, for example its class, and some bundles. It copies every bundle twice into folders of other names and asks every question about the first copies, also the comparison of each pair. Then it makes a new adapter and asks everything again about the second copies, in the opposite order. It returns every fault that shows as data, and an empty tuple when none does. An answer that is missing or malformed is not held against the declaration, so another fault can show after its repair.

| Code | Found when |
| --- | --- |
| `raised` | The adapter raises an exception or ends the program. |
| `malformed_answer` | An answer does not have its form, for example because it names a unit twice, or the adapter was handed a document that the reader refuses. |
| `answer_changed` | The second answer to a question is another one. |
| `bundle_changed` | A copy of a bundle has a file or folder more or less, or other bytes in a file. |
| `units_differ` | The units of an accepted bundle are not the planned ones in their order. |
| `undeclared_word` | A ground, the word of an outcome or who decided is not as declared. |
| `outcome_state_mismatch` | A refused bundle has an outcome, or an accepted one has none. |
| `scored_zero_mismatch` | More scores are zero than units are scored. |
| `same_bundle_differs` | A bundle differs from its own copy. `undecided` is no fault. |

A fault is about the adapter and says nothing about a bundle. Give the check a bundle that the experiment accepts and one that it refuses: what no bundle shows, no check finds. The copies lie in the temporary folder of the system while the check runs, and need twice the room of the bundles.

## Taking the answers

`examine_adapter` runs the same check and returns the answers that passed it. Whoever uses an experiment takes them from here: a question asked again after the check would get an answer that nobody has checked. When a fault shows, it returns the faults and no answer, also when the fault concerns another bundle.

An `Examination` holds:

| Member | Holds |
| --- | --- |
| `declaration` | The declaration. |
| `bundles` | For each folder in the order given: `files`, the name and the SHA-256 digest of every file that the adapter was given; `inspection`; and `outcome`, which is `None` exactly for a refused bundle. |
| `comparisons` | A row for each folder with a comparison for each folder: `comparisons[0][1]` says whether the second bundle agrees with the first. |

The digests are those of the copies that the adapter read.

## The documents

The declaration and each answer have a JSON document, so an experiment can run in a process or an environment of its own. `answer_bytes` writes one and `parse_answer` reads it. A document has the members above, `schema_id` and `document_kind`: `declaration`, `inspection`, `outcome` or `comparison`. A refused bundle has no document of an outcome.

The JSON Schema `probantia_admission.adapter_protocol.v1` states their form, and the package ships it. Four rules are left to the reader:

- the document has at most 16 MiB;
- it is strict JSON: a member occurs once, a number is an integer in one form, and nothing nests deeper than 64 levels;
- two planned units have different names, also under different parents;
- a unit has one state in an inspection.

A refusal is a `RecordError` with one of the [codes](record.md#codes-in-the-report) of the records. An instance that a program makes itself is checked by the same reader when `answer_bytes` writes it, `cohort` counts it or `examine_adapter` receives it. Making it checks nothing.

## What is not checked

- `check_adapter` and `examine_adapter` run the adapter in their own process and with its rights. They are no protection against code that you do not trust, and an adapter that never returns stops them.
- Whether a state, a score or an outcome is right is not known here.
- An adapter that writes into a bundle and removes everything again is not noticed, and neither is one that writes elsewhere.
- That the frozen protocol, the scorer and the freezes exist under the declared digests is taken as stated.
- An answer that depends on the machine, the time of day or the network shows only when that changes between the two rounds.

Today the interface has one edition, and this repository holds only the small adapters of its tests and of the [tutorial](../tutorials/connect-an-experiment.md). A later edition will let an experiment name the planted challenges on which it was tried. Arrays, tolerances and rules on retention will stay with the experiment.

::: probantia_admission.adapter
