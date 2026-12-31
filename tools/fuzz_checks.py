# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-ADMISSION — properties a fuzzer holds the package to
"""Hold the readers of documents to their promises for one arbitrary document.

The fuzzing engine calls the checks with bytes of its own making; the tests call them with the documents worth keeping.
The engine starts from the files of the wheel check, which hold sound records and submissions.
"""

from __future__ import annotations

import hashlib
import json
import zipfile
from pathlib import Path

from probantia_admission._canonical_form import canonical_form
from probantia_admission._manifest_form import Manifest, manifest_document
from probantia_admission._planted_set import PlantedSet, planted_set
from probantia_admission._record_files import parse_document
from probantia_admission._strict_json import (
    JsonValue,
    StrictJsonError,
    canonical_bytes,
    parse_strict,
)
from probantia_admission._submission_form import (
    SubmissionDocument,
    document_sha256,
    submission_document,
)
from probantia_admission.payload import RecordError
from probantia_admission.record import Projection, parse_record, project_record, record_bytes

#: The largest document the reader is given; the engine stays far below it.
MAX_DOCUMENT_BYTES = 1 << 16


def require_canonical_form(value: JsonValue, canonical: bytes) -> None:
    """Require bytes to be the canonical form of a value.

    Parameters
    ----------
    value : JsonValue
        A value of the strict space.
    canonical : bytes
        The bytes said to be its canonical form.

    Raises
    ------
    AssertionError
        When the bytes do not read back as themselves, or differ from the independent encoder.
    """
    if canonical_bytes(parse_strict(canonical, max_bytes=MAX_DOCUMENT_BYTES)) != canonical:
        raise AssertionError("the canonical form does not read back as itself")
    # For ASCII text the standard library's sorted, compact output is an independent encoder of this form.
    text = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    if text.isascii() and text.encode("ascii") != canonical:
        raise AssertionError("the canonical form differs from the independent encoder")


def check_strict_json(data: bytes) -> None:
    """Require a refusal by name, or a value with a stable and independently confirmed canonical form.

    Any other exception passes through, so the engine reports it as a finding.

    Parameters
    ----------
    data : bytes
        One document, of any content.
    """
    try:
        value = parse_strict(data, max_bytes=MAX_DOCUMENT_BYTES)
    except StrictJsonError:
        return
    require_canonical_form(value, canonical_bytes(value))


def require_same_record(projection: Projection, received: bytes) -> None:
    """Require the one form of a record to read back as the record, under the digest that was given.

    Parameters
    ----------
    projection : Projection
        What the reader made of a document.
    received : bytes
        The bytes said to be the record's one form.

    Raises
    ------
    AssertionError
        When the bytes are another record or have another digest.
    """
    if parse_record(received) != projection.record:
        raise AssertionError("the one form of a record is another record")
    if hashlib.sha256(received).hexdigest() != projection.record_sha256:
        raise AssertionError("the digest of a record is not that of its one form")


def require_same_submission(stated: SubmissionDocument, value: JsonValue, again: JsonValue) -> None:
    """Require a submission to say the same when it is read from its canonical form.

    Parameters
    ----------
    stated : SubmissionDocument
        What the reader made of a document.
    value : JsonValue
        The parsed document.
    again : JsonValue
        The document as parsed from its canonical form.

    Raises
    ------
    AssertionError
        When the reader finds another submission or gives it another digest.
    """
    if submission_document(again) != stated or document_sha256(again) != document_sha256(value):
        raise AssertionError("the canonical form of a submission is another submission")


def require_exact_form(data: bytes, form: bytes) -> None:
    """Require the RFC 8785 form of a document to be its own form and to hold the same values.

    Parameters
    ----------
    data : bytes
        The document.
    form : bytes
        The bytes said to be its form.

    Raises
    ------
    AssertionError
        When the bytes have another form, or hold other values for the standard library.
    """
    if canonical_form(form) != form:
        raise AssertionError("the exact form of a document has another form")
    # A number is a binary64 value, also where the form writes it without a fraction and an exponent. The standard
    # library would take such digits as an integer, which can be another number than the value they stand for.
    if json.loads(form, parse_int=float) != json.loads(data, parse_int=float):
        raise AssertionError("the exact form of a document holds other values")


def check_exact_form(data: bytes) -> None:
    """Require a document to be refused by name, or to have one exact form with the same values.

    Any other exception passes through, so the engine reports it as a finding.

    Parameters
    ----------
    data : bytes
        One document, of any content.
    """
    try:
        form = canonical_form(data)
    except RecordError:
        return
    require_exact_form(data, form)


def require_same_manifest(stated: Manifest, again: JsonValue) -> None:
    """Require a manifest to say the same when it is read from its canonical form.

    Parameters
    ----------
    stated : Manifest
        What the reader made of a document.
    again : JsonValue
        The document as parsed from its canonical form.

    Raises
    ------
    AssertionError
        When the reader finds another manifest.
    """
    if manifest_document(again) != stated:
        raise AssertionError("the canonical form of a manifest is another manifest")


def require_same_set(planted: PlantedSet, again: JsonValue) -> None:
    """Require a sealed set to name the same files when it is read from its canonical form.

    Parameters
    ----------
    planted : PlantedSet
        What the reader made of a document.
    again : JsonValue
        The document as parsed from its canonical form.

    Raises
    ------
    AssertionError
        When the reader finds another set.
    """
    if planted_set(again) != planted:
        raise AssertionError("the canonical form of a set is another set")


def check_document(data: bytes) -> None:
    """Require a document to be refused by name in each known form, or to read back as itself.

    The known forms are a record, a submission, an evidence manifest and the sealed set of a planted
    challenge.

    Any other exception passes through, so the engine reports it as a finding. That includes a
    refusal of the form that the package itself wrote.

    Parameters
    ----------
    data : bytes
        One document, of any content.
    """
    try:
        projection = project_record(data)
    except RecordError:
        pass
    else:
        require_same_record(projection, record_bytes(projection.record))
        return
    check_exact_form(data)
    try:
        value = parse_document(data)
    except RecordError:
        return
    again = parse_document(canonical_bytes(value))
    try:
        stated = submission_document(value)
    except RecordError:
        pass
    else:
        require_same_submission(stated, value, again)
        return
    try:
        manifest = manifest_document(value)
    except RecordError:
        pass
    else:
        require_same_manifest(manifest, again)
        return
    try:
        planted = planted_set(value)
    except RecordError:
        return
    require_same_set(planted, again)


def write_seeds(cases: Path, archive: Path) -> int:
    """Write the JSON files of the wheel check into the archive that the engine starts from.

    Parameters
    ----------
    cases : Path
        The cases of the wheel check, each with the files of its folder.
    archive : Path
        The archive, which must not exist.

    Returns
    -------
    int
        The number of different documents.
    """
    listed = json.loads(cases.read_bytes())["cases"]
    texts = {
        text for case in listed for name, text in case["files"].items() if name.endswith(".json")
    }
    with zipfile.ZipFile(archive, "x") as target:
        for number, text in enumerate(sorted(texts)):
            target.writestr(f"{number}.json", text)
    return len(texts)
