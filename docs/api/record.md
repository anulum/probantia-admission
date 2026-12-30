<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA-ADMISSION — record reference
-->

# Records

A record is one node or one edge of the record graph, as one JSON object in its RFC 8785 serialisation. The SHA-256 of its bytes is its identity. The `record` group of the [`probantia-admission` command](command.md) works on record files:

```text
probantia-admission record verify RECORD
probantia-admission record verify-edge EDGE FROM TO
probantia-admission record project INPUT OUTPUT
```

- `verify` checks that a file is a record in its one form.
- `verify-edge` also checks the two nodes that an edge joins: their identity, their kinds and what they say.
- `project` reads a document in any JSON layout, with its members and sets in any order, and stores the one form under a new name. It never replaces a file. Its report adds the digest of the received bytes.

Each prints one JSON report and exits 0 when verified or stored, 2 when refused, 3 when a file is unavailable or the report cannot be written and 4 for an invalid invocation. When one file is at fault, the report names it as the lines above do, for example `"file": "FROM"`.

A verified record is well formed and has the identity it is cited by. Whether it is true, or may support a claim, is not checked.

## The common part

Every record carries `artifact_identity`: the schema, the distribution, version and source commit of the program that wrote it, and the opaque role of its author. A node adds `node_kind` and `payload`. An edge adds `edge_kind`, `from_sha256`, `to_sha256` and `anchor_reference`, which is null or an anchor that is older than the edge. Neither the age of an anchor nor the holder of a role is checked.

Every field is always present. A field that does not apply is null. Text is compared as it was written and never normalised: two spellings of a word are two texts, and so are a word and the same word with a blank after it.

## What an outcome rests on

An `outcome_ref` makes one or more statements. Each names its predicate and the exact place of the value in its source, and one basis for them, here from the weakest to the strongest:

| Basis | Meaning |
| --- | --- |
| `blocked_missing_source` | Something that the statement needs is absent. The reason says what; no digest is put in its place. |
| `conditional_recomputation` | The value was computed again under a premise that nobody has shown. The reason states the premise. |
| `historical_as_reported` | The value stands so in the source, and nothing more was done. |
| `independently_verified` | Someone other than the producer checked it. The digest of their receipt stands in `verification_sha256`, which is null for every other basis. |

`derived_from` cites the statements of other outcomes from which this one follows. The edge `derives` then refuses a derived statement that is stronger than a statement it cites. A basis that has changed is a new outcome, and a disposition `superseded` on the old one names it.

When a domain can give no value, `unavailability` holds its reason and, by digest, the record of its diagnostics. Such an outcome is neither missing nor failed, and only a blocked statement may be derived from it. When the outcome is a delivered interval, `interval_custody` binds the subject as delivered, the calibration as requested and the artefact as issued, so two deliveries with equal coverage stay two outcomes.

## What a receipt decides

An `admission_receipt` names the submission it decides on by the digest of its canonical form, `submission_sha256`, and in `decided_utc` the time as of which it was decided: withdrawals and restorations count at that time, so whoever has the submission can decide on it again. It states one of four things. `admitted` comes with a ceiling and `pending` with its reason. `refused` comes with one ground from this list and, in `affected_sha256s`, the digest of each artefact that the ground is about. `not_submitted` comes with none of them, and with no submission.

| Ground | Meaning |
| --- | --- |
| `target_data_present` | The submission carries target values, which must stay with their owner. |
| `custody_invalid` | The signed envelope does not verify, or a signed statement inside an artefact does not hold. |
| `custody_stale_without_existence_anchor` | The key of the envelope has expired or was revoked, and nothing independent shows that the envelope is older. |
| `custody_unavailable_at_admission` | The envelope could not be checked, or there is none and only the author vouches for an artefact. |
| `withdrawn_active` | An artefact is withdrawn and has not been restored. |
| `custody_digest_mismatch` | A cited digest is not the digest of the bytes it names. |
| `attempt_identity_mismatch` | An artefact or the judged record belongs to another attempt, or it has been superseded. |
| `use_not_covered_by_rights` | The requested use goes beyond what was granted, or an approval belongs to no grant. |
| `cohort_accounting_mismatch` | The numbers of targets do not add up, or a target is missing, abstained or excluded without a reason. |
| `replay_not_reproduced` | A replay did not give the recorded result, or the scorer is not the frozen one. |

A record holds the decision of whoever made it. The package decides itself with [`submission decide`](gates.md#deciding-on-files) and keeps the decision with [`receipt write`](receipts.md).

## Edges

| Edge | From | To | The nodes must say |
| --- | --- | --- | --- |
| `admits` | admission receipt | attempt, evaluation | The receipt has the status admitted and lists, verified or attested, the digest of the attempt's exact bytes or of the evaluation's result. |
| `attempts` | attempt | request | |
| `bundles` | replication bundle | receipt, attempt, evaluation, forecast, freeze record, opening record, outcome, frame, verdict | The bundle lists the member. |
| `chains` | freeze record | freeze record | The later one names the earlier one. |
| `costs` | cost record | request, attempt | |
| `decides` | domain decision; decision | request; model update proposal | The decision names what it decides. |
| `derives` | outcome | outcome | The first cites a statement of the second, and nothing it derives is stronger than what it cites. |
| `disposes` | disposition | every kind but a disposition | The disposition names its target. |
| `evaluates` | evaluation | outcome | |
| `forecasts` | forecast | frame | The forecast names the frame. |
| `frames` | hypothesis | frame | |
| `freezes` | freeze record | frame | The freeze names the frame. |
| `grants` | rights grant | attempt, evaluation, outcome, replication bundle | The grant names the artefact. |
| `holds` | admission receipt | attempt, evaluation | The receipt has the status pending. |
| `judges` | verdict | attempt | |
| `opened_in` | outcome | opening record | The outcome names the opening record, which lists the domain's digest of the outcome. |
| `opens` | opening record | forecast | The opening names the forecast. |
| `produces` | attempt | outcome | |
| `proposes` | model update proposal | admission receipt | The proposal lists the receipt, which has the status admitted. |
| `references` | hypothesis; frame | hypothesis of a domain; freeze of a domain | |
| `refuses` | admission receipt | attempt, evaluation | The receipt has the status refused. |
| `repairs` | admission receipt | admission receipt | The earlier receipt has the status refused. |
| `requests` | request | frame | The request names the frame. |
| `reviews` | frame review | frame | The review names the frame. |
| `supersedes` | hypothesis, frame, forecast, request, model update proposal, replication bundle | the same kind | |

Where the last column is empty, the edge itself is the statement: nothing in the two nodes repeats it, and `verify-edge` checks their kinds only.

## The schema

The JSON Schema `probantia_admission.record_identity.v1` states the form of both shapes, and the package ships it. A schema looks at one value at a time, so these rules are left to `verify`:

- the file has at most 16 MiB, and its bytes are the one form, with every set in its order;
- a set names one thing once, also under members that differ: one name, one digest, one resource in one unit, one predicate at one place;
- an attempt is not its own parent, an artefact not its own replacement, and a digest not both verified and attested;
- a parent has one role in the ancestry of an attempt;
- the three artefacts of an interval differ;
- a time exists in the calendar;
- an edge joins two different nodes.

What an edge asks of its two nodes is checked by `verify-edge`.

## Codes in the report

A refusal names its code and the rule that failed, for a field with its place in the record, and never repeats content of the record. A file that cannot be read or written is reported as `file_unavailable`, an invalid invocation as `invalid_arguments`.

A record is written into a file without a name, which gets its name in one step when all of it is on the disk. If the system stops before, nothing is left. The folder must lie on a Linux file system that can hold such a file, as ext4, XFS, Btrfs and tmpfs can; on another one storing ends with `file_unavailable`.

| Code of a refusal | Meaning |
| --- | --- |
| `byte_order_mark` | The file starts with a byte order mark. |
| `companion_mismatch` | A file beside a [receipt](receipts.md) does not follow from it. |
| `cross_role_lineage_overlap` | One parent stands in the ancestry of an attempt in two roles. |
| `document_too_large` | The file, or the record to be stored, is longer than 16 MiB. |
| `duplicate_key` | An object holds a key twice. |
| `duplicate_member` | A set holds the same member twice. |
| `duplicate_occurrence` | A set names one thing twice under members that differ, an attempt stands among its own parents, an artefact is its own replacement, a digest is both verified and attested, or one artefact fills two places of an interval. |
| `edge_payload_mismatch` | What the two nodes say contradicts the edge. |
| `edge_to_itself` | An edge names one node at both ends. |
| `empty_set` | A set that needs a member has none. |
| `empty_text` | A text holds only blank characters. |
| `endpoint_digest_mismatch` | A node is not the one the edge names. |
| `endpoint_kind_mismatch` | The edge kind does not join these two node kinds. |
| `field_state_mismatch` | A field is set in a state that does not have it, or null in the state that asks for it. |
| `float_not_allowed` | A number has a fraction or an exponent. |
| `integer_out_of_range` | An integer is outside ±9007199254740991. |
| `invalid_unicode` | A string holds a lone surrogate. |
| `invalid_value` | A digest, name, role, amount, time or word has an invalid form, or a number is too small. |
| `missing_field` | An object lacks a field. |
| `nesting_too_deep` | The document nests deeper than 64 levels. |
| `non_finite_number` | A number is infinite or not a number. |
| `not_exactly_one` | Two fields of which one must be set are both set or both null. |
| `not_json` | The document is not one JSON value. |
| `not_regular_file` | The path is a symbolic link, a folder, a device, a pipe or a socket. |
| `not_single_link` | The file has a second name. |
| `not_utf8` | The file is not UTF-8. |
| `number_not_exact` | A file behind a reference of a [manifest](manifest.md) holds a number that binary64 would change, so it has no canonical form. A report states this in the detail of `reference_mismatch`. |
| `receipt_mismatch` | A [receipt](receipts.md) says something else than its files give, or lies under another name. |
| `record_exists` | The output path exists already. |
| `record_not_canonical` | The bytes say a record, but not in its one form. |
| `reference_mismatch` | No reference of a [manifest](manifest.md) has the bytes of a file. |
| `unexpected_field` | An object has a field that does not belong to it. |
| `unknown_kind` | The record is of no known node or edge kind. |
| `unsupported_value` | A value given to the library is none that a strict document holds. |
| `wrong_schema` | The record names another schema. |
| `wrong_type` | A value has another JSON type than its place asks for, or a node stands where an edge belongs. |

::: probantia_admission.record

::: probantia_admission.payload
