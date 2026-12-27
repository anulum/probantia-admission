<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA-ADMISSION — tutorial
-->

# Store a record and join it to another

This page takes a few minutes. It writes a hypothesis, gives it its one form and its identity, stores it, joins it to a frame and shows how the package refuses. The checks run every example on this page and compare its output.

## Install the package

From a checkout of the repository, with CPython 3.13.16 or later, up to 3.15:

```text
python -m pip install .
probantia-admission record --help
```

The second command prints the three forms of the `record` group.

## State a hypothesis

Every record names the program that wrote it and the opaque role of its author. The rest is the payload of its kind.

```pycon
>>> import json
>>> producer = {
...     "schema_id": "probantia_admission.record_identity.v1",
...     "producer_distribution": "example-producer",
...     "producer_version": "1.0.0",
...     "producer_commit_sha": "0" * 40,
...     "author_role_id": "role-a1",
... }
>>> hypothesis = {
...     "artifact_identity": producer,
...     "node_kind": "hypothesis",
...     "payload": {
...         "statement": "The third mode is damped below one per cent.",
...         "scope": "One model of one grid.",
...         "origin": "A review of earlier runs.",
...     },
... }
>>> received = json.dumps(hypothesis, indent=2).encode("utf-8")

```

## Give it its one form

`project_record` accepts any layout and returns the record with two digests: one of the bytes it received and one of the record itself. Only the second is the identity.

```pycon
>>> from probantia_admission.record import project_record
>>> projection = project_record(received)
>>> projection.full_byte_sha256 == projection.record_sha256
False
>>> project_record(json.dumps(hypothesis).encode("utf-8")).record_sha256 == projection.record_sha256
True

```

## Store it

A record is stored once under a new name. The file holds the one form, so its digest is the identity.

```pycon
>>> import hashlib
>>> import tempfile
>>> from pathlib import Path
>>> from probantia_admission.record import load_record, store_record
>>> folder = tempfile.TemporaryDirectory()
>>> path = Path(folder.name) / "hypothesis.json"
>>> identity = store_record(projection.record, path)
>>> identity == hashlib.sha256(path.read_bytes()).hexdigest()
True
>>> load_record(path) == projection.record
True

```

## Join it to a frame

An edge names two nodes by their identity. `verify_edge` holds it against the nodes themselves.

```pycon
>>> from probantia_admission.record import verify_edge
>>> frame = {
...     "artifact_identity": producer,
...     "node_kind": "protocol_frame",
...     "payload": {
...         "version": "0.1",
...         "text_sha256": "1" * 64,
...         "domain_choices_sha256": "2" * 64,
...         "verdict_sha256s": [],
...         "replay_capsule": {
...             "environment_kind": "wheelhouse",
...             "environment_sha256": "3" * 64,
...             "source_date_epoch": 315532800,
...             "schema_version": "1.0.0",
...         },
...     },
... }
>>> framed = project_record(json.dumps(frame).encode("utf-8"))
>>> edge = {
...     "artifact_identity": producer,
...     "edge_kind": "frames",
...     "from_sha256": identity,
...     "to_sha256": framed.record_sha256,
...     "anchor_reference": None,
... }
>>> joined = project_record(json.dumps(edge).encode("utf-8")).record
>>> verify_edge(joined, projection.record, framed.record)

```

No output means that the edge holds.

## See a refusal

The nodes in the other order are not the ones the edge names. The exception carries a fixed code.

```pycon
>>> from probantia_admission.payload import RecordError
>>> try:
...     verify_edge(joined, framed.record, projection.record)
... except RecordError as refused:
...     print(refused.code)
endpoint_digest_mismatch

```

A stored record is never replaced:

```pycon
>>> try:
...     store_record(projection.record, path)
... except RecordError as refused:
...     print(refused.code)
record_exists
>>> folder.cleanup()

```

The [record reference](../api/record.md) lists every kind of edge and every code.
