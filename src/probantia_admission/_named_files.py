# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-ADMISSION — files that a document names
"""Read the records that a document names, which lie in the folder of the document."""

from __future__ import annotations

import re
from pathlib import Path

from probantia_admission._command_report import named_file
from probantia_admission._record_form import Members, matching
from probantia_admission._strict_json import JsonValue
from probantia_admission.payload import NodePayload, RecordError
from probantia_admission.record import Edge, Node, load_record

# A name of a file in the folder of the document, never a path: no slash and no dot in front.
# A report calls an argument by its word in the usage, all in capitals, so no named file is called so.
_FILE_NAME = re.compile(r"(?![A-Z_]+\Z)[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}")


def file_member(entry: Members, name: str) -> str:
    """Take the member of an object that names a file."""
    return entry.matching(name, _FILE_NAME)


def file_name(value: JsonValue, where: str) -> str:
    """Return the name of a file that stands in a list."""
    return matching(value, where, _FILE_NAME)


def record_at(name: str, path: Path) -> Node | Edge:
    """Return the record at a path; a refusal or failure carries the name of the file."""
    with named_file(name):
        return load_record(path)


def any_node_at(name: str, path: Path) -> Node:
    """Return the node at a path, whatever its kind is."""
    record = record_at(name, path)
    with named_file(name):
        if isinstance(record, Edge):
            raise RecordError("endpoint_kind_mismatch", "the record is an edge and no node")
        return record


def node_at[T: NodePayload](name: str, path: Path, kind: type[T]) -> tuple[Node, T]:
    """Return the node at a path and its payload, which must be of one kind."""
    record = any_node_at(name, path)
    with named_file(name):
        if not isinstance(record.payload, kind):
            raise RecordError("endpoint_kind_mismatch", f"the record is no {kind.kind}")
        return record, record.payload


def edge_at(name: str, path: Path, kind: str) -> Edge:
    """Return the edge at a path, which must be of one kind."""
    record = record_at(name, path)
    with named_file(name):
        if not isinstance(record, Edge) or record.edge_kind != kind:
            raise RecordError("endpoint_kind_mismatch", f"the record is no edge {kind}")
        return record
