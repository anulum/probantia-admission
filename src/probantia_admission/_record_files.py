# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-ADMISSION — reading a record file and storing one once
"""Read files within their bounds and store a record without ever replacing a file."""

from __future__ import annotations

import errno
import hashlib
import os
import secrets
import stat
from io import BufferedReader
from pathlib import Path

from probantia_admission._strict_json import JsonValue, StrictJsonError, parse_strict
from probantia_admission.payload import RecordError

# The contract's envelope boundary: heavier content travels by digest.
MAX_RECORD_BYTES = 16 * 1024 * 1024


def _open_regular(path: Path) -> BufferedReader:
    """Open a file whose content nobody can exchange under another name.

    The path must name a regular file that has one name. A symbolic link, a folder, a pipe, a
    socket or a device is refused with ``not_regular_file``, and a file with a second name,
    through which it could change, with ``not_single_link``. A file that cannot be opened or read
    raises ``OSError``.
    """
    try:
        descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
    except OSError as error:
        if error.errno == errno.ELOOP and path.is_symlink():  # and no circle of links before it
            raise RecordError("not_regular_file", "the path is a symbolic link") from error
        if error.errno == errno.ENXIO:  # a socket cannot be opened at all
            raise RecordError("not_regular_file", "the path is no regular file") from error
        raise
    try:
        found = os.fstat(descriptor)
        if not stat.S_ISREG(found.st_mode):
            raise RecordError("not_regular_file", "the path is no regular file")
        if found.st_nlink != 1:
            raise RecordError("not_single_link", "the file has a second name")
        return os.fdopen(descriptor, "rb")
    except BaseException:
        os.close(descriptor)
        raise


def read_record_file(path: Path) -> bytes:
    """Read at most one byte more than a record may have.

    A path that names no regular file with one name is refused. The caller's parser refuses
    content longer than ``MAX_RECORD_BYTES``.
    """
    with _open_regular(path) as handle:
        return handle.read(MAX_RECORD_BYTES + 1)


def file_sha256(path: Path) -> str:
    """Return the SHA-256 of a file of any length, read piece by piece.

    A path that names no regular file with one name is refused, as for a record.
    """
    with _open_regular(path) as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def write_record_file(path: Path, data: bytes) -> None:
    """Store the bytes under a new name, whole or not at all.

    The bytes are written and synchronised under a hidden name in the same folder. A hard link
    then gives them the asked name, which fails when that name exists, and the hidden name goes.
    The folder is synchronised last. A crash between the two last steps leaves the hidden name
    beside the record, and the reader refuses the record until the hidden name is removed.

    Parameters
    ----------
    path : Path
        The new file. Its folder must exist and its file system must know hard links.
    data : bytes
        The bytes to store.

    Raises
    ------
    RecordError
        ``record_exists`` when the name is taken, by a file or anything else.
    """
    folder = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
    try:
        hidden = f".record-{secrets.token_hex(16)}"
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC
        descriptor = os.open(hidden, flags, 0o666, dir_fd=folder)
        try:
            with os.fdopen(descriptor, "wb") as handle:
                handle.write(data)
                handle.flush()
                os.fsync(handle.fileno())
            os.link(hidden, path.name, src_dir_fd=folder, dst_dir_fd=folder)
        except FileExistsError:
            raise RecordError("record_exists", "the path exists already") from None
        finally:
            os.unlink(hidden, dir_fd=folder)
        os.fsync(folder)
    finally:
        os.close(folder)


def parse_document(data: bytes) -> JsonValue:
    """Parse the bytes of one file as strict JSON and refuse them with the code of the parser."""
    try:
        return parse_strict(data, max_bytes=MAX_RECORD_BYTES)
    except StrictJsonError as error:
        raise RecordError(error.code, error.detail) from None
