# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-ADMISSION — the reports of the command
"""Write the one JSON report of a command and give each outcome its exit code."""

from __future__ import annotations

import json
from collections.abc import Generator
from contextlib import contextmanager
from typing import NoReturn, TextIO

from probantia_admission._strict_json import JsonValue
from probantia_admission.payload import RecordError


class FileFault(Exception):
    """A refusal or failure of one file, with the name that the usage or a document gives it."""

    def __init__(self, file: str, cause: RecordError | OSError) -> None:
        super().__init__(file)
        self.file = file
        self.cause = cause

    def reraise(self) -> NoReturn:
        """Raise the cause for a caller that has no report; a refusal keeps the name of the file."""
        if isinstance(self.cause, RecordError):
            raise RecordError(self.cause.code, f"{self.file}: {self.cause.detail}") from self
        raise self.cause from None


@contextmanager
def named_file(name: str) -> Generator[None]:
    """Name the file at which the work inside stops."""
    try:
        yield
    except (RecordError, OSError) as error:
        raise FileFault(name, error) from error


def emit(output: TextIO, text: str, code: int) -> int:
    """Write and flush one text; a destination that fails turns the exit code into 3 or higher."""
    try:
        output.write(text)
        output.flush()
    except (OSError, ValueError):
        return max(3, code)
    return code


def report(output: TextIO, content: dict[str, JsonValue], code: int) -> int:
    """Write one report as a line of JSON."""
    return emit(
        output,
        json.dumps(content, sort_keys=True, ensure_ascii=False, allow_nan=False) + "\n",
        code,
    )


def invalid_invocation(output: TextIO) -> int:
    """Report arguments that the usage does not know."""
    return report(output, {"status": "invalid_invocation", "code": "invalid_arguments"}, 4)


def fault(output: TextIO, error: RecordError | OSError, **place: JsonValue) -> int:
    """Report a refusal with its code and detail, or a file that cannot be read or written."""
    if isinstance(error, RecordError):
        refused = {"status": "refused", "code": error.code, "detail": error.detail}
        return report(output, {**refused, **place}, 2)
    return report(output, {"status": "unavailable", "code": "file_unavailable", **place}, 3)
