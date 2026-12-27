# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-ADMISSION — the conformance package of the claim ceiling
"""Write and check the conformance package ``claim-ceiling-procedure``.

``write FOLDER AT`` puts the package into a new or empty folder. The bytes depend on this checkout and the stated time
only. ``check FOLDER`` reads any package of the form ``conformance_package.v1`` and names everything that a receiver of
it refuses. Exit 0 written or nothing to refuse, 2 refused, 3 a file is not available, 4 invalid invocation.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import TextIO

from conformance_cases import CASES, Case, Family, expected, families
from conformance_check import (
    CONTRACT_SHA256,
    DIGESTS,
    MANIFEST,
    MAX_FILE_BYTES,
    README,
    SCHEMA,
    Issue,
    check_files,
)
from probantia_admission._record_form import utc_second
from probantia_admission._strict_json import JsonValue, canonical_sha256
from probantia_admission.payload import RecordError
from process_exit import run_main

PACKAGE_ID = "claim-ceiling-procedure"
VERSION = "0.3.0"
README_SOURCE = "conformance_package.md"
_INPUT_PROFILE, _OUTPUT_PROFILE = "claim-ceiling-input.v1", "claim-ceiling-output.v1"
_SOURCES: list[JsonValue] = [
    {
        "path": "CLAIM_CEILING_CALCULUS_v0.2.md",
        "sha256": "bb3fa4e858b75a985da1252a20c2eaf6abda4659af9afa98f901fa79cfe5e0d9",
        "title": "Claim-ceiling calculus v0.2, aligned to the evidence-admission contract v1.0",
    }
]
# The tag is joined here, because the source check admits one licence declaration in a file, its own;
# this one belongs to the files of the package.
_LICENCE_TAG = "SPDX" + "-License-Identifier"
_SIDECAR = f"""\
# {_LICENCE_TAG}: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-ADMISSION — claim-ceiling-procedure conformance package (synthetic, public)
""".encode()


class PackageRefusal(Exception):
    """Carry the refusal of a command.

    Parameters
    ----------
    path : str
        The argument or the file that the reason belongs to.
    code : str
        The identifier of the reason.
    exit_code : int
        2 for a refusal and 3 for a file that is not available.
    """

    def __init__(self, path: str, code: str, exit_code: int = 2) -> None:
        super().__init__(path, code)
        self.path = path
        self.code = code
        self.exit_code = exit_code


def _encode(value: JsonValue) -> bytes:
    return (json.dumps(value, indent=2, ensure_ascii=True) + "\n").encode()


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _fixture(family_id: str, case: Case) -> dict[str, JsonValue]:
    described: dict[str, JsonValue] = (
        {} if case.description is None else {"description": case.description}
    )
    return {
        "fixture_id": f"{family_id}.{case.name}",
        "family_id": family_id,
        "publication_class": "public",
        "input_profile": _INPUT_PROFILE,
        **described,
        "input": case.stated,
        "expected": expected(case.stated),
    }


def _family_files(family: Family) -> tuple[dict[str, bytes], list[JsonValue]]:
    """Return the files of one family and what the index says about its fixtures."""
    fixtures = [_fixture(f"{PACKAGE_ID}.{family.name}", case) for case in family.cases]
    files: dict[str, bytes] = {}
    index: list[JsonValue] = []
    for fixture in fixtures:
        name = fixture["fixture_id"]
        path = f"fixtures/{name}.json" if family.table is None else f"tables/{family.table}.json"
        if family.table is None:
            files[path] = _encode(fixture)
        index.append(
            {
                "fixture_id": name,
                "family_id": fixture["family_id"],
                "publication_class": "public",
                "location": path if family.table is None else f"{path}#{name}",
                "input_sha256": canonical_sha256(fixture["input"]),
                "expected_sha256": canonical_sha256(fixture["expected"]),
                "expected_kind": "json-document",
            }
        )
    if family.table is not None:
        files[f"tables/{family.table}.json"] = _encode(
            {"table_id": family.table, "rows": [*fixtures]}
        )
    return files, index


def package_files(cases: bytes, readme: bytes, created_utc: str) -> dict[str, bytes]:
    """Return every file of the package by its path.

    Parameters
    ----------
    cases : bytes
        The content of ``conformance_cases.json``.
    readme : bytes
        The text that explains the package; it becomes ``README.md``.
    created_utc : str
        The time that the manifest states, such as ``2026-12-27T09:00:00Z``.

    Returns
    -------
    dict
        The bytes of each file. The same arguments give the same bytes.
    """
    files = {README: readme}
    index: list[JsonValue] = []
    described: list[JsonValue] = []
    for family in families(cases):
        added, entries = _family_files(family)
        files |= added
        index += entries
        described.append(
            {
                "family_id": f"{PACKAGE_ID}.{family.name}",
                "title": family.title,
                "input_profile": _INPUT_PROFILE,
                "output_profile": _OUTPUT_PROFILE,
                "runtimes": ["python", "typescript", "rust"],
            }
        )
    without_header = [MANIFEST, DIGESTS, *(path for path in files if path.endswith(".json"))]
    files |= {f"{path}.license": _SIDECAR for path in without_header}
    files[MANIFEST] = _encode(
        {
            "schema": SCHEMA,
            "package_id": PACKAGE_ID,
            "version": VERSION,
            "owner_group": "SCIENTIFIC-DISCOVERY-AND-EXPERIMENTATION",
            "contract_sha256": CONTRACT_SHA256,
            "normative_sources": _SOURCES,
            "licence": "AGPL-3.0-or-later",
            "created_utc": created_utc,
            "families": described,
            "fixtures": index,
            "files": [
                {"path": path, "sha256": _sha256(files[path]), "bytes": len(files[path])}
                for path in sorted(files)
            ],
        }
    )
    lines = [f"{_sha256(files[path])}  {path}\n" for path in sorted(files)]
    files[DIGESTS] = "".join(lines).encode()
    return files


def write_package(folder: Path, created_utc: str) -> str:
    """Write the package into a new or empty folder.

    Parameters
    ----------
    folder : Path
        The folder. One that holds anything is refused, so that no delivered package is changed.
    created_utc : str
        The time that the manifest states.

    Returns
    -------
    str
        The SHA-256 of the written manifest.
    """
    try:
        utc_second(created_utc, "AT")
    except RecordError as error:
        raise PackageRefusal("AT", "not_a_utc_time") from error
    here = Path(__file__).resolve().parent
    cases, readme = ((here / name).read_bytes() for name in (CASES, README_SOURCE))
    files = package_files(cases, readme, created_utc)
    try:
        folder.mkdir(exist_ok=True)
        if any(folder.iterdir()):
            raise PackageRefusal("FOLDER", "folder_not_empty")
        for path, data in files.items():
            target = folder / path
            target.parent.mkdir(exist_ok=True)
            with target.open("xb") as stream:
                stream.write(data)
    except OSError as error:
        raise PackageRefusal("FOLDER", "folder_unavailable", 3) from error
    return _sha256(files[MANIFEST])


def read_package(folder: Path) -> dict[str, bytes]:
    """Return the bytes of every file of a package.

    Parameters
    ----------
    folder : Path
        The folder of the package.

    Returns
    -------
    dict
        The bytes of each file by its path. A link, a file that is too long or a package without
        its three fixed files is refused.
    """
    files: dict[str, bytes] = {}
    try:
        for path in sorted(folder.rglob("*")):
            name = path.relative_to(folder).as_posix()
            if path.is_symlink():
                raise PackageRefusal(name, "link_refused")
            if path.is_file():
                with path.open("rb") as stream:
                    files[name] = stream.read(MAX_FILE_BYTES + 1)
                if len(files[name]) > MAX_FILE_BYTES:
                    raise PackageRefusal(name, "file_too_large")
    except OSError as error:
        raise PackageRefusal("FOLDER", "folder_unavailable", 3) from error
    for name in (MANIFEST, DIGESTS, README):
        if name not in files:
            raise PackageRefusal(name, "file_missing", 3)
    return files


def _reason(issue: Issue) -> dict[str, str]:
    reason = {"path": issue.path, "code": issue.code}
    return {**reason, "detail": issue.detail} if issue.detail else reason


class _Arguments(argparse.Namespace):
    command: str
    folder: str
    at: str


def _run(args: _Arguments) -> tuple[int, dict[str, object]]:
    folder = Path(args.folder)
    if args.command == "write":
        return 0, {"status": "written", "manifest_sha256": write_package(folder, args.at)}
    files = read_package(folder)
    issues = check_files(files)
    status = "refused" if issues else "passed"
    return 2 if issues else 0, {
        "status": status,
        "manifest_sha256": hashlib.sha256(files[MANIFEST]).hexdigest(),
        "reasons": [_reason(issue) for issue in issues],
    }


def main(argv: list[str] | None = None, *, output: TextIO | None = None) -> int:
    """Run ``write`` or ``check`` and write one JSON report.

    Parameters
    ----------
    argv : list of str or None
        Command arguments, or the current process arguments.
    output : text stream or None
        Report destination, defaulting to standard output.

    Returns
    -------
    int
        Zero when written or when nothing is refused, 2 for a refusal, 3 for an unavailable file
        and 4 for an invalid invocation. Help is informational.
    """
    parser = argparse.ArgumentParser(description=__doc__, exit_on_error=False)
    commands = parser.add_subparsers(dest="command", required=True)
    write = commands.add_parser("write", exit_on_error=False)
    write.add_argument("folder", metavar="FOLDER")
    write.add_argument("at", metavar="AT")
    commands.add_parser("check", exit_on_error=False).add_argument("folder", metavar="FOLDER")
    document: dict[str, object]
    try:
        args, unknown = parser.parse_known_args(argv, namespace=_Arguments())
    except argparse.ArgumentError:
        unknown = ["invalid_arguments"]
    if unknown:
        code, document = 4, {"status": "invalid", "reasons": ["invalid_arguments"]}
    else:
        try:
            code, document = _run(args)
        except PackageRefusal as refusal:
            code = refusal.exit_code
            document = {
                "status": {2: "refused", 3: "unavailable"}[code],
                "reasons": [{"path": refusal.path, "code": refusal.code}],
            }
    destination = sys.stdout if output is None else output
    try:
        report = {"gate": "conformance-package", **document}
        destination.write(json.dumps(report, sort_keys=True, indent=2) + "\n")
        destination.flush()
    except (OSError, ValueError):
        return max(3, code)
    return code


if __name__ == "__main__":
    raise SystemExit(run_main(main))
