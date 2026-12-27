# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-ADMISSION — the documents between an experiment and its caller
"""Open and write the documents in which an experiment and its caller speak.

Every document names the edition of the interface and its own kind. The other members are read in
:mod:`probantia_admission.adapter`, beside the classes that they become.
"""

from __future__ import annotations

from collections.abc import Callable, Hashable
from typing import cast

from probantia_admission._record_files import parse_document
from probantia_admission._record_form import Members, array, document
from probantia_admission._strict_json import JsonValue, StrictJsonError, canonical_bytes
from probantia_admission.payload import RecordError

__all__ = ["SCHEMA_ID", "listed", "opened", "written"]

#: The one edition of the interface that this package knows.
SCHEMA_ID = "probantia_admission.adapter_protocol.v1"


def opened(data: bytes, kind: str) -> Members:
    """Parse a document of one kind and return the members that only this kind has."""
    entry = Members(parse_document(data), kind)
    if entry.text("schema_id") != SCHEMA_ID:
        raise RecordError("wrong_schema", f"{kind}.schema_id is not {SCHEMA_ID}")
    entry.choice("document_kind", (kind,))
    return entry


def listed[T: Hashable](
    entry: Members, name: str, read: Callable[[JsonValue, str], T], *, minimum: int = 0
) -> tuple[T, ...]:
    """Take an array whose order means something, and refuse a repeated member."""
    value, where = entry.take(name)
    items = array(value, where)
    if len(items) < minimum:
        raise RecordError("empty_set", f"{where} has no member")
    found = tuple(read(item, f"{where}[{at}]") for at, item in enumerate(items))
    if len(set(found)) < len(found):
        raise RecordError("duplicate_member", f"{where} repeats a member")
    return found


def written(kind: str, stated: object) -> bytes:
    """Return the canonical bytes of a document; whether it has its form is for the reader to say."""
    own = cast("dict[str, JsonValue]", document(stated))
    try:
        return canonical_bytes({"schema_id": SCHEMA_ID, "document_kind": kind, **own})
    except StrictJsonError as error:
        raise RecordError(error.code, error.detail) from None
