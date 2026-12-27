# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-ADMISSION — records with one identity
"""Read, identify and store records: the nodes and edges of the record graph.

A record is one JSON object in one form only, its RFC 8785 serialisation, so the SHA-256 of its
bytes is its identity. Every record names the program that produced it and the opaque role of
its author. A node says one of 21 kinds of thing (:mod:`probantia_admission.payload`); an edge
joins two nodes by their digests.

What a record says is not judged here. A verified record is well formed and has the identity it
is cited by; whether it may support a claim is another question.

Examples
--------
A record as somebody wrote it, with its members in any order, is projected to its one form:

>>> import json
>>> statement = {
...     "node_kind": "hypothesis",
...     "payload": {"statement": "The mode is damped.", "scope": "One model.", "origin": "A review."},
...     "artifact_identity": {
...         "schema_id": "probantia_admission.record_identity.v1",
...         "producer_distribution": "example-producer",
...         "producer_version": "1.0.0",
...         "producer_commit_sha": "0" * 40,
...         "author_role_id": "role-a1",
...     },
... }
>>> received = json.dumps(statement, indent=2).encode()
>>> projection = project_record(received)
>>> projection.full_byte_sha256 == projection.record_sha256
False
>>> data = record_bytes(projection.record)
>>> parse_record(data) == projection.record
True

Bytes in another form are refused as a record, although they say the same:

>>> parse_record(received)
Traceback (most recent call last):
...
probantia_admission.payload.RecordError: record_not_canonical: the bytes are not the record's one form

A record is stored once, and the command verifies what is stored:

>>> import io, tempfile
>>> from pathlib import Path
>>> with tempfile.TemporaryDirectory() as folder:
...     path = Path(folder) / "hypothesis.json"
...     stored = store_record(projection.record, path)
...     loaded = load_record(path)
...     report = io.StringIO()
...     code = main(["verify", str(path)], output=report)
>>> stored == projection.record_sha256, loaded == projection.record, code
(True, True, 0)
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
from collections.abc import Generator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import TextIO

from probantia_admission._edge_rules import EDGE_KINDS, endpoint_rule
from probantia_admission._record_files import (
    MAX_RECORD_BYTES,
    read_record_file,
    write_record_file,
)
from probantia_admission._record_form import Members, anchor, document, read_payload
from probantia_admission._strict_json import (
    JsonValue,
    StrictJsonError,
    canonical_bytes,
    parse_strict,
)
from probantia_admission.payload import Anchor, NodePayload, RecordError

__all__ = [
    "ArtifactIdentity",
    "Edge",
    "Node",
    "Projection",
    "load_record",
    "main",
    "parse_record",
    "project_record",
    "record_bytes",
    "record_sha256",
    "store_record",
    "verify_edge",
]

SCHEMA_ID = "probantia_admission.record_identity.v1"

_DISTRIBUTION = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,62}[a-z0-9])?")
_VERSION = re.compile(r"[0-9][0-9a-z.!+-]{0,63}")
_COMMIT = re.compile(r"[0-9a-f]{40}(?:[0-9a-f]{24})?")


@dataclass(frozen=True, slots=True)
class ArtifactIdentity:
    """Which schema a record follows, which program wrote it, and in which opaque role."""

    producer_distribution: str
    producer_version: str
    producer_commit_sha: str
    author_role_id: str
    schema_id: str = SCHEMA_ID


@dataclass(frozen=True, slots=True)
class Node:
    """One statement with its producer."""

    artifact_identity: ArtifactIdentity
    payload: NodePayload


@dataclass(frozen=True, slots=True)
class Edge:
    """One relation between two nodes, named by their digests."""

    artifact_identity: ArtifactIdentity
    edge_kind: str
    from_sha256: str
    to_sha256: str
    anchor_reference: Anchor | None


@dataclass(frozen=True, slots=True)
class Projection:
    """A record beside the digest of the bytes it was received in."""

    full_byte_sha256: str
    record_sha256: str
    record: Node | Edge


def _identity(value: JsonValue, where: str) -> ArtifactIdentity:
    entry = Members(value, where)
    if entry.text("schema_id") != SCHEMA_ID:
        raise RecordError("wrong_schema", f"{where}.schema_id is not {SCHEMA_ID}")
    identity = ArtifactIdentity(
        producer_distribution=entry.matching("producer_distribution", _DISTRIBUTION),
        producer_version=entry.matching("producer_version", _VERSION),
        producer_commit_sha=entry.matching("producer_commit_sha", _COMMIT),
        author_role_id=entry.role("author_role_id"),
    )
    entry.close()
    return identity


def _edge_kind(value: JsonValue, where: str) -> str:
    if not isinstance(value, str) or value not in EDGE_KINDS:
        raise RecordError("unknown_kind", f"{where} is none of: {', '.join(EDGE_KINDS)}")
    return value


def _edge(entry: Members) -> Edge:
    edge = Edge(
        artifact_identity=entry.part("artifact_identity", _identity),
        edge_kind=entry.part("edge_kind", _edge_kind),
        from_sha256=entry.digest("from_sha256"),
        to_sha256=entry.digest("to_sha256"),
        anchor_reference=entry.maybe("anchor_reference", lambda name: entry.part(name, anchor)),
    )
    if edge.from_sha256 == edge.to_sha256:
        raise RecordError("edge_to_itself", "record joins a node to itself")
    return edge


def _node(entry: Members) -> Node:
    identity = entry.part("artifact_identity", _identity)
    kind, _ = entry.take("node_kind")
    value, _ = entry.take("payload")
    return Node(identity, read_payload(kind, value))


def _record(value: JsonValue) -> Node | Edge:
    entry = Members(value, "record")
    record = _edge(entry) if isinstance(value, dict) and "edge_kind" in value else _node(entry)
    entry.close()
    return record


def _document(record: Node | Edge) -> JsonValue:
    if isinstance(record, Edge):
        return document(record)
    return {
        "artifact_identity": document(record.artifact_identity),
        "node_kind": record.payload.kind,
        "payload": document(record.payload),
    }


def _strict(data: bytes) -> JsonValue:
    try:
        return parse_strict(data, max_bytes=MAX_RECORD_BYTES)
    except StrictJsonError as error:
        raise RecordError(error.code, error.detail) from None


def record_bytes(record: Node | Edge) -> bytes:
    """Return the one form of a record, after checking it like a received one.

    Parameters
    ----------
    record : Node | Edge
        A record that was parsed or made by hand. Its fields have the types that the classes state.

    Returns
    -------
    bytes
        The RFC 8785 bytes, with every set in canonical order.

    Raises
    ------
    RecordError
        For an instance made by hand that no received record could give.

    Examples
    --------
    >>> from probantia_admission.payload import Hypothesis
    >>> identity = ArtifactIdentity("example-producer", "1.0.0", "0" * 40, "seat-7")
    >>> record_bytes(Node(identity, Hypothesis("The mode is damped.", "One model.", "A review.")))
    Traceback (most recent call last):
    ...
    probantia_admission.payload.RecordError: invalid_value: record.artifact_identity.author_role_id has an invalid form
    """
    try:
        data = canonical_bytes(_document(_record(_document(record))))
    except StrictJsonError as error:
        raise RecordError(error.code, error.detail) from None
    if len(data) > MAX_RECORD_BYTES:
        raise RecordError("document_too_large", "the record is longer than a record may be")
    return data


def record_sha256(record: Node | Edge) -> str:
    """Return the identity of a record: the SHA-256 of its one form.

    Parameters
    ----------
    record : Node | Edge
        A record that was parsed or made by hand.

    Returns
    -------
    str
        Sixty-four lowercase hexadecimal characters.
    """
    return hashlib.sha256(record_bytes(record)).hexdigest()


def project_record(data: bytes) -> Projection:
    """Check a record in any JSON layout and give it its one form.

    White space, the escapes in a string, the sign of a zero, the order of members and the order of
    a set may differ from the one form. Everything else is held to the same rules as in
    :func:`parse_record`.

    Parameters
    ----------
    data : bytes
        The exact received bytes, at most 16 MiB.

    Returns
    -------
    Projection
        The record with its identity and the digest of the received bytes, which stay the
        evidence of what was received.

    Notes
    -----
    Any strict JSON refusal and any rule of the form that does not hold raise ``RecordError``.
    """
    record = _record(_strict(data))
    return Projection(
        full_byte_sha256=hashlib.sha256(data).hexdigest(),
        record_sha256=record_sha256(record),
        record=record,
    )


def parse_record(data: bytes) -> Node | Edge:
    """Verify the bytes of a record and return it.

    Parameters
    ----------
    data : bytes
        The exact received bytes, at most 16 MiB.

    Returns
    -------
    Node | Edge
        The record, whose identity is the SHA-256 of ``data``.

    Raises
    ------
    RecordError
        As :func:`project_record`, and ``record_not_canonical`` for bytes in another form.
    """
    record = _record(_strict(data))
    if canonical_bytes(_document(record)) != data:
        raise RecordError("record_not_canonical", "the bytes are not the record's one form")
    return record


def load_record(path: Path) -> Node | Edge:
    """Read and verify a record file.

    Parameters
    ----------
    path : Path
        A regular file with one name. A path that is itself a symbolic link is refused; a link
        among the folders before it is followed.

    Returns
    -------
    Node | Edge
        The verified record.

    Notes
    -----
    ``not_regular_file``, ``not_single_link`` and every refusal of :func:`parse_record` raise
    ``RecordError``. A file that cannot be opened or read raises ``OSError``.

    Examples
    --------
    A folder is not a record file:

    >>> import tempfile
    >>> with tempfile.TemporaryDirectory() as folder:
    ...     load_record(Path(folder))
    Traceback (most recent call last):
    ...
    probantia_admission.payload.RecordError: not_regular_file: the path is no regular file
    """
    return parse_record(read_record_file(path))


def store_record(record: Node | Edge, path: Path) -> str:
    """Store a record under a new name and return its identity.

    The file appears whole or not at all, and an existing file is never changed. File and folder
    are synchronised with the disk before the function returns.

    Parameters
    ----------
    record : Node | Edge
        The record to store; it is checked like a received one.
    path : Path
        The new file, in an existing folder of a file system that knows hard links.

    Returns
    -------
    str
        The identity of the stored record.

    Notes
    -----
    ``record_exists`` is raised as ``RecordError`` when the name is taken, and ``OSError`` when
    the file cannot be written. After an ``OSError`` or a crash of the system the name may exist:
    the record under it is whole, but it may have a second, hidden name ``.record-…`` in the same
    folder, and :func:`load_record` refuses it until that name is removed.
    """
    data = record_bytes(record)
    write_record_file(path, data)
    return hashlib.sha256(data).hexdigest()


def verify_edge(edge: Node | Edge, source: Node | Edge, target: Node | Edge) -> None:
    """Hold an edge against the two nodes it joins.

    The three records are checked like received ones first.

    Parameters
    ----------
    edge : Node | Edge
        The edge; a node in its place is refused.
    source : Node | Edge
        The node whose digest is ``edge.from_sha256``.
    target : Node | Edge
        The node whose digest is ``edge.to_sha256``.

    Raises
    ------
    RecordError
        ``wrong_type`` when an edge stands for a node or a node for the edge,
        ``endpoint_digest_mismatch`` when a node is not the one the edge names,
        ``endpoint_kind_mismatch`` when the edge kind does not join these two node kinds, and
        ``edge_payload_mismatch`` when what the nodes say contradicts the edge.
    """
    if not isinstance(edge, Edge) or not isinstance(source, Node) or not isinstance(target, Node):
        raise RecordError("wrong_type", "an edge and two nodes are needed, in this order")
    record_bytes(edge)
    if (edge.from_sha256, edge.to_sha256) != (record_sha256(source), record_sha256(target)):
        raise RecordError("endpoint_digest_mismatch", "a node is not the one the edge names")
    rule = endpoint_rule(edge.edge_kind, source.payload, target.payload)
    if rule is None:
        raise RecordError("endpoint_kind_mismatch", "the edge kind does not join these node kinds")
    if not rule(source.payload, target.payload, edge.to_sha256):
        raise RecordError("edge_payload_mismatch", "the nodes contradict the edge")


_USAGE = (
    "usage: probantia-admission record verify RECORD\n"
    "       probantia-admission record verify-edge EDGE FROM TO\n"
    "       probantia-admission record project INPUT OUTPUT\n"
    "Exit 0 verified or stored, 2 refused, 3 unavailable file, 4 invalid invocation.\n"
)
_ARGUMENTS = {"verify": 1, "verify-edge": 3, "project": 2}


def _emit(output: TextIO, text: str, code: int) -> int:
    """Write and flush one report; a destination that fails turns the exit code into 3 or higher."""
    try:
        output.write(text)
        output.flush()
    except (OSError, ValueError):
        return max(3, code)
    return code


def _report(output: TextIO, report: dict[str, JsonValue], code: int) -> int:
    return _emit(output, json.dumps(report, sort_keys=True, ensure_ascii=False) + "\n", code)


def _described(record: Node | Edge, status: str) -> dict[str, JsonValue]:
    """Return what a report says about a record: its shape, kind, identity and the status."""
    if isinstance(record, Edge):
        shape, kind = "edge", record.edge_kind
    else:
        shape, kind = "node", record.payload.kind
    return {
        "kind": kind,
        "record": shape,
        "record_sha256": record_sha256(record),
        "status": status,
    }


class _FileFault(Exception):
    """A refusal or failure of one file, with the name that the usage gives the file."""

    def __init__(self, file: str, cause: RecordError | OSError) -> None:
        super().__init__(file)
        self.file = file
        self.cause = cause


@contextmanager
def _file(name: str) -> Generator[None]:
    """Name the file at which the work inside stops."""
    try:
        yield
    except (RecordError, OSError) as error:
        raise _FileFault(name, error) from error


def _load(name: str, path: Path) -> Node | Edge:
    with _file(name):
        return load_record(path)


def _verify_edge_files(paths: Sequence[Path]) -> dict[str, JsonValue]:
    edge, source, target = map(_load, ("EDGE", "FROM", "TO"), paths)
    verify_edge(edge, source, target)
    return _described(edge, "verified")


def _project_file(source: Path, target: Path) -> dict[str, JsonValue]:
    with _file("INPUT"):
        projection = project_record(read_record_file(source))
    with _file("OUTPUT"):
        store_record(projection.record, target)
    return {
        **_described(projection.record, "stored"),
        "full_byte_sha256": projection.full_byte_sha256,
    }


def _fault(output: TextIO, error: RecordError | OSError, **place: JsonValue) -> int:
    """Report a refusal with its code and detail, or a file that cannot be read or written."""
    if isinstance(error, RecordError):
        refused = {"status": "refused", "code": error.code, "detail": error.detail}
        return _report(output, {**refused, **place}, 2)
    return _report(output, {"status": "unavailable", "code": "file_unavailable", **place}, 3)


def main(argv: Sequence[str] | None = None, *, output: TextIO | None = None) -> int:
    """Run the record command and print one JSON report.

    Parameters
    ----------
    argv : Sequence[str] | None
        ``verify RECORD``, ``verify-edge EDGE FROM TO`` or ``project INPUT OUTPUT``; the process
        arguments when omitted. ``--help``, alone or after one of the three, prints usage.
    output : TextIO | None
        Report destination, defaulting to standard output.

    Returns
    -------
    int
        Zero when verified or stored, 2 for a refusal, 3 for a file that cannot be read or written
        or a report that cannot be written, and 4 for an invalid invocation. Help exits zero.

    Examples
    --------
    The module example verifies a record file. A missing argument is an invalid invocation:

    >>> import io
    >>> report = io.StringIO()
    >>> main(["verify"], output=report)
    4
    >>> print(report.getvalue(), end="")
    {"code": "invalid_arguments", "status": "invalid_invocation"}
    """
    stream = sys.stdout if output is None else output
    arguments = list(sys.argv[1:] if argv is None else argv)
    if arguments[-1:] in (["--help"], ["-h"]) and (
        len(arguments) == 1 or (len(arguments) == 2 and arguments[0] in _ARGUMENTS)
    ):
        return _emit(stream, _USAGE, 0)
    if not arguments or _ARGUMENTS.get(arguments[0]) != len(arguments) - 1:
        return _report(stream, {"status": "invalid_invocation", "code": "invalid_arguments"}, 4)
    paths = [Path(argument) for argument in arguments[1:]]
    try:
        if arguments[0] == "verify":
            report = _described(_load("RECORD", paths[0]), "verified")
        elif arguments[0] == "verify-edge":
            report = _verify_edge_files(paths)
        else:
            report = _project_file(*paths)
    except _FileFault as error:
        return _fault(stream, error.cause, file=error.file)
    except RecordError as error:
        return _fault(stream, error)
    return _report(stream, report, 0)
