<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA-ADMISSION — tutorial about an evidence manifest
-->

# Read an evidence manifest

This page takes a few minutes. It seals the result of a small simulation with a manifest, reads the manifest without and with the files, and shows what a changed byte does. The checks run every example on this page and compare its output.

## Install the package

With CPython 3.13.16 or later, up to 3.15:

```text
pip install probantia-admission
probantia-admission manifest --help
```

The second command prints the one form of the `manifest` group.

## Lay out the evidence

The result is a JSON document; the program, its environment and the conditions are files of their own.

```pycon
>>> import hashlib, json, tempfile
>>> from pathlib import Path
>>> folder = tempfile.TemporaryDirectory()
>>> place = Path(folder.name)
>>> contents = {
...     "result.json": b'{"count":3,"rate":0.25}',
...     "program.py": b"print('one run')\n",
...     "environment.txt": b"python==3.13.18\n",
...     "conditions.txt": b"One temperature.\n",
... }
>>> for name, data in contents.items():
...     _ = (place / name).write_bytes(data)

```

## State the claim

A reference gives the digest and the length of the bytes that it means, here of the bytes as they lie in the file. The payload is always meant in the canonical form of its JSON document and names its schema. The result above is written in that form already.

```pycon
>>> def reference(name):
...     return {
...         "digest": "sha256:" + hashlib.sha256(contents[name]).hexdigest(),
...         "byte_length": str(len(contents[name])),
...         "media_type": "application/octet-stream",
...         "digest_basis": "raw_bytes",
...     }
>>> claim = {
...     "claim_id": "rate-below-one-half",
...     "statement": "The rate stays below one half.",
...     "scope": {
...         "subject_digest": reference("result.json")["digest"],
...         "input_class": "one grid",
...         "observation_window": "one run",
...         "conditions_ref": reference("conditions.txt"),
...         "exclusions": ["another temperature"],
...     },
...     "source_refs": [reference("result.json")],
...     "origin": "simulated",
...     "evidence_maturity": "simulated",
...     "validation": {"status": "not_claimed"},
...     "verdict": "not_evaluated",
...     "limitations": ["One run."],
... }
>>> manifest = {
...     "schema_id": "evidence_manifest_toolkit.manifest.v1",
...     "producer": {"tool": "example-runner", "version": "1.0", "principal": "alpha-domain"},
...     "created_at": "2026-12-30T09:00:00Z",
...     "canonical_profile": "rfc8785-jcs-v1",
...     "payload_ref": reference("result.json")
...     | {"digest_basis": "jcs_content", "schema_id": "example.result.v1"},
...     "source_ref": reference("program.py"),
...     "environment_ref": reference("environment.txt"),
...     "claims": [claim],
...     "derived_from": [],
... }
>>> _ = (place / "manifest.json").write_text(json.dumps(manifest, indent=2))

```

## Read it alone

Without the files every digest is the word of the producer. The claim is about a simulator, whatever its statement says.

```pycon
>>> from probantia_admission.manifest import check_manifest, supported_reference
>>> alone = check_manifest(place / "manifest.json")
>>> [one.place for one in alone.references if one.file is None]
['/payload_ref', '/source_ref', '/environment_ref', '/claims/0/scope/conditions_ref', '/claims/0/source_refs/0']
>>> supported_reference(alone.manifest.claims[0])
'simulator'

```

## Read it with the files

Files are handed over in any order. Each is found by its bytes, here the result behind two references.

```pycon
>>> handed = [place / "conditions.txt", place / "result.json"]
>>> checked = check_manifest(place / "manifest.json", handed)
>>> [(one.place, one.file) for one in checked.references if one.file is not None]
[('/payload_ref', 1), ('/claims/0/scope/conditions_ref', 0), ('/claims/0/source_refs/0', 1)]
>>> checked.canonical_sha256 == alone.canonical_sha256
True

```

The command `probantia-admission manifest read manifest.json conditions.txt result.json` prints the same as one JSON report.

## Change one byte

A file that was altered belongs to no reference any more. The refusal names it by its place, the manifest being 0.

```pycon
>>> _ = (place / "result.json").write_bytes(b'{"count":3,"rate":0.35}')
>>> check_manifest(place / "manifest.json", handed)
Traceback (most recent call last):
    ...
probantia_admission.payload.RecordError: reference_mismatch: 2: no reference of the manifest has the bytes of the file
>>> folder.cleanup()

```

The [manifest reference](../api/manifest.md) lists every member of the report and every refusal. A manifest decides nothing: the [submission tutorial](decide-on-a-submission.md) shows what a decision needs beside the evidence.
