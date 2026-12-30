<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA-ADMISSION — evidence manifest reference
-->

# Evidence manifests

A domain can seal its evidence with a manifest before anybody decides about it. The manifest names by their digests the bytes that a claim rests on, says where they come from, and repeats what the producer says about them. `manifest read` takes over what a manifest states and computes what can be computed:

```text
probantia-admission manifest read MANIFEST [FILE...]
```

`MANIFEST` is one JSON document of the schema `evidence_manifest_toolkit.manifest.v1`. The tool that seals such documents is not needed. Every `FILE` is one that the manifest refers to, in any order. It is found by its digest, its length and the basis of the reference, never by its name.

A manifest is no submission. It grants no right, counts no target and names no scorer, so no ceiling and no receipt follows from it. Binding a claim of a manifest into the records of a submission is planned; it will come with the first manifest of a simulated or measured claim.

## The report

| Member | What it says |
| --- | --- |
| `canonical_sha256`, `full_byte_sha256` | The identity of the document, whatever its layout is, and of exactly these bytes. |
| `created_at`, `producer` | What the manifest says about its time and about who sealed it. |
| `references` | Every reference with its `place`, a JSON Pointer into the manifest, its digest and its basis. `argument` is the place of the file with these bytes after the word `manifest`, or `null` when no file was handed over. The digest is then the word of the producer. |
| `claims` | Every claim with its origin, what it can support, the words of the producer about a check and a verdict, and in `not_computed` the references of this claim whose files are not here. |

A reference with the basis `raw_bytes` means the bytes of a file. One with the basis `jcs_content` means the canonical form of the JSON document in it, by RFC 8785, so any layout of the same document fits. The payload of a manifest always has this basis and names its schema.

## What a claim can support

The origin of a claim says what a claim about it can be about at most:

| Origin | Is evidence | `supports` |
| --- | --- | --- |
| `architecture_only` | no | `null` |
| `executed` | yes | `null`: a program ran, and the manifest does not say about what |
| `simulated` | yes | `simulator` |
| `measured` | yes | `physical` |

A measured claim names four records, of the target, the instrument, the acceptance and the uncertainty; without them the manifest is refused. A strong word of the producer changes nothing here. That somebody else reproduced a claim stays what the producer says about it, in `validation`.

## Refusals

A refusal names the file by its place after the word `manifest` and one of the [codes of a record](record.md#codes-in-the-report). `reference_mismatch` belongs to manifests: no reference has the bytes of the file. A file that was altered by one byte is refused in this way, and so is one that does not belong here. When the file is a JSON document that has no canonical form, for example because of a number that binary64 would change, the detail says so.

A manifest of another form is refused at the first member that does not fit. Two claims with one identifier, and a producer who claims to have reproduced their own claim independently, are refused as well. A file is read up to 16 MiB.

**Limits.** Signatures are not looked at. Whether the bytes that nobody handed over exist, and whether the producer is who the manifest names, is not known here.

::: probantia_admission.manifest
