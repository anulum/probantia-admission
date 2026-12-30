# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-ADMISSION — evidence manifests
"""Read an evidence manifest, compute every digest that can be computed, and say what it shows.

A domain can seal its evidence with a manifest: which bytes a claim rests on, where they come from
and what the producer says about them. A manifest is no submission. It grants no right, counts no
target and names no scorer. This module takes over what it states, holds the files that are handed
over against its references, and says of each claim what it could support at most:

.. code-block:: text

    probantia-admission manifest read MANIFEST [FILE...]

Examples
--------
>>> import tempfile
>>> with tempfile.TemporaryDirectory() as folder:
...     empty = Path(folder) / "manifest.json"
...     _ = empty.write_text("{}")
...     main(["read", str(empty)])
{"argument": 2, "code": "missing_field", "detail": "manifest lacks schema_id", "status": "refused"}
2
"""

from __future__ import annotations

import hashlib
import sys
from collections.abc import Iterator, Sequence
from dataclasses import dataclass, fields, is_dataclass
from functools import cached_property
from pathlib import Path
from typing import TextIO, cast

from probantia_admission._canonical_form import canonical_form
from probantia_admission._command_report import (
    FileFault,
    emit,
    fault,
    invalid_invocation,
    named_file,
    report,
)
from probantia_admission._manifest_form import (
    BlobRef,
    Claim,
    Manifest,
    Origin,
    manifest_document,
)
from probantia_admission._record_files import (
    MAX_RECORD_BYTES,
    parse_document,
    read_record_file,
)
from probantia_admission._strict_json import JsonValue, canonical_sha256
from probantia_admission.payload import ClaimReference, RecordError

__all__ = ["CheckedManifest", "Reference", "check_manifest", "main", "supported_reference"]

#: What a claim of each origin can be about. A program that ran says neither.
_REFERENCES: dict[Origin, ClaimReference | None] = {
    "architecture_only": None,
    "executed": None,
    "simulated": "simulator",
    "measured": "physical",
}


@dataclass(frozen=True, slots=True)
class Reference:
    """One reference of a manifest, and the file whose bytes were computed for it.

    Attributes
    ----------
    place : str
        Where it stands, as a JSON Pointer into the manifest.
    blob : BlobRef
        What it says.
    file : int | None
        The place of the file among those handed over, from zero, or ``None`` when none has these
        bytes. The digest is then the word of the producer.
    """

    place: str
    blob: BlobRef
    file: int | None


@dataclass(frozen=True, slots=True)
class CheckedManifest:
    """A manifest with the digests that were computed here.

    Attributes
    ----------
    manifest : Manifest
        What it says.
    canonical_sha256 : str
        The identity of its canonical form, whatever its layout is.
    full_byte_sha256 : str
        The digest of its exact bytes.
    references : tuple[Reference, ...]
        Every reference, in the order in which the manifest holds them.
    """

    manifest: Manifest
    canonical_sha256: str
    full_byte_sha256: str
    references: tuple[Reference, ...]


#: The member of the manifest behind each field that is called otherwise here.
_NAMES = {
    "payload": "payload_ref",
    "source": "source_ref",
    "environment": "environment_ref",
    "conditions": "conditions_ref",
    "sources": "source_refs",
    "record": "record_ref",
    "target": "target_ref",
    "instrument": "instrument_ref",
    "acceptance_record": "acceptance_record_ref",
    "uncertainty_record": "uncertainty_record_ref",
}


def _blobs(value: object, place: str) -> Iterator[tuple[str, BlobRef]]:
    """Yield every reference inside a value with its place in the manifest."""
    if isinstance(value, BlobRef):
        yield place, value
    elif isinstance(value, tuple):
        for at, one in enumerate(cast("tuple[object, ...]", value)):
            yield from _blobs(one, f"{place}/{at}")
    elif is_dataclass(value):
        for field in fields(value):
            name = _NAMES.get(field.name, field.name)
            yield from _blobs(getattr(value, field.name), f"{place}/{name}")


class _File:
    """One file that was handed over, with the digests of its bytes and of its canonical form."""

    def __init__(self, data: bytes) -> None:
        self._data = data
        self._raw = (hashlib.sha256(data).hexdigest(), len(data))
        self.without_form = ""

    def is_meant(self, blob: BlobRef) -> bool:
        """Whether these are the bytes of a reference, on the basis that it names."""
        wanted = (blob.sha256, blob.byte_length)
        if blob.digest_basis == "raw_bytes":
            return wanted == self._raw
        return wanted == self._canonical

    @cached_property
    def _canonical(self) -> tuple[str, int]:
        try:
            form = canonical_form(self._data)
        except RecordError as error:  # so no reference by a canonical form means it
            if error.code not in ("not_json", "not_utf8"):
                self.without_form = f"; it has no canonical form: {error.detail}"
            return "", 0
        return hashlib.sha256(form).hexdigest(), len(form)


def _read(path: Path) -> bytes:
    data = read_record_file(path)
    if len(data) > MAX_RECORD_BYTES:
        raise RecordError("document_too_large", f"the file exceeds {MAX_RECORD_BYTES} bytes")
    return data


def _checked(path: Path, files: Sequence[Path]) -> CheckedManifest:
    """Read the manifest and the files; a :class:`FileFault` names the argument that stops it."""
    with named_file("0"):
        data = _read(path)
        value = parse_document(data)
        manifest = manifest_document(value)
    read: list[_File] = []
    for at, file in enumerate(files, 1):
        with named_file(str(at)):
            read.append(_File(_read(file)))
    references = tuple(
        Reference(
            place, blob, next((at for at, one in enumerate(read) if one.is_meant(blob)), None)
        )
        for place, blob in _blobs(manifest, "")
    )
    meant = {one.file for one in references}
    for at, one in enumerate(read):
        if at not in meant:
            with named_file(str(at + 1)):
                raise RecordError(
                    "reference_mismatch",
                    f"no reference of the manifest has the bytes of the file{one.without_form}",
                )
    return CheckedManifest(
        manifest, canonical_sha256(value), hashlib.sha256(data).hexdigest(), references
    )


def check_manifest(path: Path, files: Sequence[Path] = ()) -> CheckedManifest:
    """Read a manifest and hold the files that are there against its references.

    Parameters
    ----------
    path : Path
        The manifest, of the schema ``evidence_manifest_toolkit.manifest.v1``.
    files : Sequence[Path]
        Files that it refers to, in any order. Each is found by its digest, its length and the
        basis of the reference.

    Returns
    -------
    CheckedManifest
        The manifest, its identities, and for each reference the file that has its bytes.

    Notes
    -----
    A manifest of another form, a file that is no regular file with one name, one that is longer
    than 16 MiB and, with ``reference_mismatch``, one that no reference means raise
    :class:`~probantia_admission.payload.RecordError`. Its detail begins with the place of the file,
    the manifest being 0. A file that cannot be read raises ``OSError``. Signatures are not looked
    at.
    """
    try:
        return _checked(path, files)
    except FileFault as error:
        error.reraise()


def supported_reference(claim: Claim) -> ClaimReference | None:
    """Return what a claim can be about: a simulator, something physical, or nothing that it states.

    Parameters
    ----------
    claim : Claim
        A claim of a manifest that was read here.

    Returns
    -------
    ClaimReference | None
        ``simulator`` for a simulated and ``physical`` for a measured origin. ``None`` for a claim
        without evidence and for one that says only that a program ran.
    """
    return _REFERENCES[claim.origin]


def _claim_report(claim: Claim, at: int, references: Sequence[Reference]) -> JsonValue:
    place = f"/claims/{at}"
    stated: list[JsonValue] = [
        one.place for one in references if one.file is None and one.place.startswith(f"{place}/")
    ]
    return {
        "claim_id": claim.claim_id,
        "place": place,
        "origin": claim.origin,
        "is_evidence": claim.origin != "architecture_only",
        "supports": supported_reference(claim),
        "validation": claim.validation.status,
        "verdict": claim.verdict,
        "not_computed": stated,
    }


def _content(checked: CheckedManifest, first: int) -> dict[str, JsonValue]:
    manifest = checked.manifest
    return {
        "status": "read",
        "canonical_sha256": checked.canonical_sha256,
        "full_byte_sha256": checked.full_byte_sha256,
        "created_at": manifest.created_at,
        "producer": {
            "tool": manifest.producer.tool,
            "version": manifest.producer.version,
            "principal": manifest.producer.principal,
        },
        "references": [
            {
                "place": one.place,
                "sha256": one.blob.sha256,
                "digest_basis": one.blob.digest_basis,
                "argument": None if one.file is None else first + one.file,
            }
            for one in checked.references
        ],
        "claims": [
            _claim_report(claim, at, checked.references) for at, claim in enumerate(manifest.claims)
        ],
    }


_USAGE = (
    "usage: probantia-admission manifest read MANIFEST [FILE...]\n"
    "Read an evidence manifest and compute the digests of the files that it refers to.\n"
    "Exit 0 read, 2 refused, 3 unavailable file, 4 invalid invocation.\n"
)


def main(argv: Sequence[str] | None = None, *, output: TextIO | None = None) -> int:
    """Run the manifest command and print one JSON report.

    Parameters
    ----------
    argv : Sequence[str] | None
        ``read``, the manifest and any files that it refers to; the process arguments when
        omitted. ``--help``, alone or after ``read``, prints usage.
    output : TextIO | None
        Report destination, defaulting to standard output.

    Returns
    -------
    int
        Zero for a manifest that was read, 2 for a refused manifest or file, 3 when a file cannot
        be read or the report cannot be written, and 4 for an invalid invocation. Help exits zero.
        A refusal names the file by its place after the word ``manifest``.
    """
    stream = sys.stdout if output is None else output
    arguments = list(sys.argv[1:] if argv is None else argv)
    if arguments in (["--help"], ["-h"], ["read", "--help"], ["read", "-h"]):
        return emit(stream, _USAGE, 0)
    if arguments[:1] != ["read"] or len(arguments) == 1:
        return invalid_invocation(stream)
    manifest, *files = map(Path, arguments[1:])
    try:
        checked = _checked(manifest, files)
    except FileFault as error:
        return fault(stream, error.cause, argument=int(error.file) + 2)
    return report(stream, _content(checked, 3), 0)
