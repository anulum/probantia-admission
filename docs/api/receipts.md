<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA-ADMISSION — receipts reference
-->

# Receipts

A receipt keeps one decision on one submission. It is a [record](record.md) of the kind `admission_receipt`, so the SHA-256 of its bytes is its identity.

```text
probantia-admission receipt write SUBMISSION AT TRUST_POLICY STORE ROLE COMMIT [SET ...]
probantia-admission receipt verify RECEIPT SUBMISSION TRUST_POLICY [SET ...]
```

| Argument | Is |
| --- | --- |
| `SUBMISSION` | The [submission](gates.md#deciding-on-files), in one folder with the files that it names. |
| `AT` | The time of the decision, such as `2026-12-27T09:00:00Z`. |
| `TRUST_POLICY` | The file with the trust policy that applies. The receipt holds its digest; nothing here reads what it says. |
| `STORE` | An existing folder for the receipts, on a Linux file system that can hold a file without a name, as ext4, XFS, Btrfs and tmpfs can. |
| `ROLE`, `COMMIT` | The opaque role that decides, such as `role-ad1`, and the commit of the installed program. Both are taken as stated. |
| `RECEIPT` | A receipt in its store, under the name that it was given. |
| `SET` | The sealed set of a [planted challenge](gates.md#files-of-a-planted-challenge), whose files are no evidence. |

## One decision, one receipt

A receipt lies in the store under the digest of its decision context. The context is everything on which the decision rests:

- the submission, by the digest of its canonical form;
- the trust policy and the judged record, by digest;
- the digest computed from each file, beside the one that is cited;
- each grant and disposition that was read, with whether it was in effect;
- the refusal that a repair answers;
- the sealed sets of planted challenges that the submission was held against, by digest;
- the edition of the rules, `evidence-admission-contract.v1.0`.

The time, the role and the commit are no part of it. The same submission in the same circumstances therefore has one receipt, however often and by however many programs it is delivered. A later delivery decides again as of the time in the receipt, compares, and returns the first one with the status `found`. When something in the context has changed, such as a withdrawal that has come into effect, the decision is another one and gets a receipt of its own. The first stays.

## What stands beside a receipt

| File | Holds |
| --- | --- |
| `CONTEXT.receipt.json` | The receipt. |
| `CONTEXT.receipt.json.sha256` | Its digest, for `sha256sum --check`. |
| `CONTEXT.judges.json` | The edge `admits` or `refuses` to the judged attempt or evaluation. |
| `CONTEXT.repairs.json` | For a repair, the edge `repairs` to the receipt of the refusal. |
| `CONTEXT.receipt.md` | The same content as a page for people. |

The last four follow from the receipt and its submission. A delivery that was interrupted before all of them were written is completed by the next one. A file that is there and says something else is reported, and nothing is ever replaced.

## What a receipt says

A stored receipt is `admitted` with its [ceiling](ceiling.md), or `refused` with the ground of the first gate that refuses and the digests of what that ground is about. `verified_digests` lists what was computed here from a file and is the cited digest: artefacts in every [role](gates.md#the-roles-of-the-artefacts), the judged record, grants, dispositions, the records of a repair, and the sealed sets of planted challenges by their canonical form. `receipt verify` needs the same sets; without them the files give another decision. `attested_digests` lists what somebody vouches for, with the role and whether the statement is signed; no signature is checked. `outward_verifiable` is true when the study has an independent anchor outside. It does not say that the order of events was resolved; an unresolved order lowers the ceiling.

So every digest that the submission cites stands in one of the two lists, with one exception: an artefact whose bytes have another digest stands in neither. The receipt names it when the sixth gate is the first that refuses. A scorer that only the judged evaluation names, and that the submission does not list, stands in neither list too. The receipt does not say which signed statements nobody checked; `submission decide` names them for the same files.

Give the refusal and its edge to the next submission as [`repairs`](gates.md#deciding-on-files), and the new receipt is joined to the earlier one.

## Reports and exit codes

A report gives the `status`, the decision with its ground and time, `context_sha256` and `receipt_sha256`. The status is `stored` for a new receipt, `found` for one that was there and `verified` after `verify`.

| Exit | Meaning |
| --- | --- |
| 0 | The submission is admitted, or the receipt and everything beside it are the ones that the files give. |
| 2 | The submission does not have its form, or the store holds something else than the files give. |
| 3 | A file or folder cannot be used, or the report cannot be written. |
| 4 | The invocation is invalid. |
| 5 | A gate refuses, and the refusal is stored. |

A refused document or store is reported with the `file` and one of the [codes of a record](record.md#codes-in-the-report). `receipt_mismatch` is the code of a receipt that says something else than the files give, or that lies under another name. `companion_mismatch` is the code of a file beside the receipt that does not follow from it.

The JSON Schema `probantia_admission.admission_receipt.v1` states the form of a receipt, and the package ships it. Its receipt part is the one of the record schema.

::: probantia_admission.receipts
