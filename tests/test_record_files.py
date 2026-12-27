# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-ADMISSION — record files and command
"""Store, read and report records through real files, folders and processes."""

from __future__ import annotations

import hashlib
import io
import json
import os
import resource
import signal
import socket
import subprocess
import sys
import tracemalloc
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

import probantia_admission
from probantia_admission import record
from probantia_admission.payload import Hypothesis, RecordError
from probantia_admission.record import Node, load_record, main, parse_record, store_record
from record_documents import edge, encode, node, sha256

#: What the installed command does.
PROCESS = "import sys; from probantia_admission.command import run; sys.exit(run())"


def run(*arguments: object) -> tuple[int, dict[str, Any]]:
    """Return the exit code and the report of the command."""
    output = io.StringIO()
    code = main([str(argument) for argument in arguments], output=output)
    assert output.getvalue().endswith("}\n") and output.getvalue().count("\n") == 1
    return code, json.loads(output.getvalue())


def stored(folder: Path, name: str, document: dict[str, Any]) -> Path:
    """Store a document as a record file and return its path."""
    path = folder / name
    assert store_record(parse_record(encode(document)), path) == sha256(document)
    return path


def test_a_record_is_stored_once_and_read_back(tmp_path: Path) -> None:
    """Write the one form under a new name, leave nothing beside it and never replace a file."""
    document = node("hypothesis")
    path = stored(tmp_path, "one.json", document)
    assert path.read_bytes() == encode(document)
    assert load_record(path) == parse_record(encode(document))
    other = parse_record(encode(node("decision")))
    (tmp_path / "folder").mkdir()
    (tmp_path / "dangling").symlink_to(tmp_path / "nowhere")
    for taken in ("one.json", "folder", "dangling"):
        with pytest.raises(RecordError) as error:
            store_record(other, tmp_path / taken)
        assert error.value.code == "record_exists"
    assert path.read_bytes() == encode(document)
    assert not (tmp_path / "nowhere").exists()
    assert sorted(os.listdir(tmp_path)) == ["dangling", "folder", "one.json"]


@pytest.mark.parametrize(("mask", "rights"), [(0o027, 0o640), (0o002, 0o664), (0o077, 0o600)])
def test_a_store_follows_the_umask(tmp_path: Path, mask: int, rights: int) -> None:
    """Leave the rights of the new file to the process, as for any file it writes."""
    before = os.umask(mask)
    try:
        path = stored(tmp_path, "one.json", node("hypothesis"))
    finally:
        os.umask(before)
    assert path.stat().st_mode & 0o777 == rights


def test_a_missing_or_wrong_folder_is_unavailable(tmp_path: Path) -> None:
    """Raise the error of the operating system when the folder cannot take a file."""
    made = parse_record(encode(node("hypothesis")))
    (tmp_path / "file").write_bytes(b"")
    with pytest.raises(FileNotFoundError):
        store_record(made, tmp_path / "missing" / "one.json")
    with pytest.raises(NotADirectoryError):
        store_record(made, tmp_path / "file" / "one.json")


def test_a_write_that_fails_leaves_no_file(tmp_path: Path) -> None:
    """Remove the hidden file when the system refuses more bytes, and give no name to the rest."""
    made = parse_record(encode(node("hypothesis", statement="x" * 100_000)))
    limit = resource.getrlimit(resource.RLIMIT_FSIZE)
    handler = signal.signal(signal.SIGXFSZ, signal.SIG_IGN)
    resource.setrlimit(resource.RLIMIT_FSIZE, (4096, limit[1]))
    try:
        with pytest.raises(OSError, match="File too large"):
            store_record(made, tmp_path / "one.json")
    finally:
        resource.setrlimit(resource.RLIMIT_FSIZE, limit)
        signal.signal(signal.SIGXFSZ, handler)
    assert os.listdir(tmp_path) == []


def test_only_a_regular_file_with_one_name_is_read(tmp_path: Path) -> None:
    """Refuse a link, a folder, a pipe, a socket and a second name, and follow a linked folder."""
    document = node("hypothesis")
    path = stored(tmp_path, "one.json", document)
    (tmp_path / "link").symlink_to(path)
    os.mkfifo(tmp_path / "pipe")
    with socket.socket(socket.AF_UNIX) as server:
        before = Path.cwd()
        os.chdir(tmp_path)  # the address of a socket holds only a short path
        try:
            server.bind("socket")
        finally:
            os.chdir(before)
    for name in ("link", "pipe", "socket", "."):
        with pytest.raises(RecordError) as error:
            load_record(tmp_path / name)
        found = "a symbolic link" if name == "link" else "no regular file"
        assert str(error.value) == f"not_regular_file: the path is {found}", name
    (tmp_path / "folder").symlink_to(tmp_path, target_is_directory=True)
    assert load_record(tmp_path / "folder" / "one.json") == parse_record(encode(document))
    with pytest.raises(FileNotFoundError):
        load_record(tmp_path / "missing")


def test_folders_that_link_in_a_circle_are_unavailable(tmp_path: Path) -> None:
    """Tell a path that leads nowhere from a path that is itself a link."""
    (tmp_path / "one").symlink_to(tmp_path / "two")
    (tmp_path / "two").symlink_to(tmp_path / "one")
    with pytest.raises(OSError, match="Too many levels of symbolic links"):
        load_record(tmp_path / "one" / "record.json")
    with pytest.raises(RecordError) as error:
        load_record(tmp_path / "one")
    assert error.value.code == "not_regular_file"


def test_a_record_with_a_second_name_is_refused_until_that_name_goes(tmp_path: Path) -> None:
    """Recover the state that a crash between the last two steps of storing leaves."""
    document = node("hypothesis")
    path = stored(tmp_path, "one.json", document)
    hidden = tmp_path / ".record-0123"
    os.link(path, hidden)
    for name in (path, hidden):
        with pytest.raises(RecordError) as error:
            load_record(name)
        assert error.value.code == "not_single_link"
    hidden.unlink()
    assert load_record(path) == parse_record(encode(document))


def test_a_file_longer_than_a_record_is_refused(tmp_path: Path) -> None:
    """Read one byte more than a record may have, and no more, before the refusal."""
    path = tmp_path / "long.json"
    with path.open("wb") as handle:
        handle.truncate(1 << 40)  # a file with no content on the disk
    tracemalloc.start()
    try:
        with pytest.raises(RecordError) as error:
            load_record(path)
        _, most = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    assert error.value.code == "document_too_large"
    assert most < 24 * 1024 * 1024


def test_the_longest_record_is_stored_and_read_back(tmp_path: Path) -> None:
    """Accept a record of exactly the bound; refuse to store one byte more, which nobody could load."""
    room = 16 * 1024 * 1024 - len(encode(node("hypothesis", statement="")))
    path = stored(tmp_path, "one.json", node("hypothesis", statement="x" * room))
    longest = load_record(path)
    assert path.stat().st_size == 16 * 1024 * 1024 and isinstance(longest, Node)
    longer = Hypothesis("x" * (room + 1), "One model of one grid.", "A review of earlier runs.")
    with pytest.raises(RecordError) as error:
        store_record(replace(longest, payload=longer), tmp_path / "two.json")
    assert error.value.code == "document_too_large"
    assert os.listdir(tmp_path) == ["one.json"]


def test_the_command_verifies_a_node_and_an_edge(tmp_path: Path) -> None:
    """Report the shape, the kind and the identity of a verified record."""
    left, right = node("hypothesis"), node("protocol_frame")
    joined = edge("frames", sha256(left), sha256(right))
    paths = [
        stored(tmp_path, "edge", joined),
        stored(tmp_path, "from", left),
        stored(tmp_path, "to", right),
    ]
    assert run("verify", paths[1]) == (
        0,
        {
            "kind": "hypothesis",
            "record": "node",
            "record_sha256": sha256(left),
            "status": "verified",
        },
    )
    about_edge = {
        "kind": "frames",
        "record": "edge",
        "record_sha256": sha256(joined),
        "status": "verified",
    }
    assert run("verify", paths[0]) == (0, about_edge)
    assert run("verify-edge", *paths) == (0, about_edge)
    code, report = run("verify-edge", paths[0], paths[2], paths[1])
    assert (code, report["code"]) == (2, "endpoint_digest_mismatch")
    assert "file" not in report  # no one of the three is at fault
    for wrong in (
        (paths[1], paths[1], paths[2]),
        (paths[0], paths[0], paths[2]),
        (paths[0], paths[1], paths[0]),
    ):
        code, report = run("verify-edge", *wrong)
        assert (code, report["status"], report["code"]) == (2, "refused", "wrong_type")


def test_the_command_names_the_file_at_fault(tmp_path: Path) -> None:
    """Give a refused or missing file the name that the usage gives it."""
    left, right = node("hypothesis"), node("protocol_frame")
    good = [
        stored(tmp_path, "edge", edge("frames", sha256(left), sha256(right))),
        stored(tmp_path, "from", left),
        stored(tmp_path, "to", right),
    ]
    broken = tmp_path / "broken"
    broken.write_bytes(encode(left) + b"\n")
    refused = {
        "code": "record_not_canonical",
        "detail": "the bytes are not the record's one form",
        "status": "refused",
    }
    missing = {"code": "file_unavailable", "status": "unavailable"}
    for at, name in enumerate(("EDGE", "FROM", "TO")):
        paths = [broken if place == at else path for place, path in enumerate(good)]
        assert run("verify-edge", *paths) == (2, {**refused, "file": name})
        paths[at] = tmp_path / "missing"
        assert run("verify-edge", *paths) == (3, {**missing, "file": name})
    assert run("verify", broken) == (2, {**refused, "file": "RECORD"})
    assert run("project", tmp_path / "missing", tmp_path / "new") == (
        3,
        {**missing, "file": "INPUT"},
    )
    code, report = run("project", broken, good[0])
    assert (code, report["code"], report["file"]) == (2, "record_exists", "OUTPUT")


def test_the_command_projects_a_document_into_a_record(tmp_path: Path) -> None:
    """Store the one form beside the received file, once."""
    document = node("outcome_ref")
    received = tmp_path / "received.json"
    received.write_text(json.dumps(document, indent=1), encoding="utf-8")
    code, report = run("project", received, tmp_path / "record.json")
    assert code == 0
    assert report["status"] == "stored" and report["record_sha256"] == sha256(document)
    assert report["full_byte_sha256"] == hashlib.sha256(received.read_bytes()).hexdigest()
    assert report["full_byte_sha256"] != report["record_sha256"]
    assert (tmp_path / "record.json").read_bytes() == encode(document)
    code, report = run("project", received, tmp_path / "record.json")
    assert (code, report["code"]) == (2, "record_exists")
    code, report = run("verify", received)
    assert (code, report["code"]) == (2, "record_not_canonical")


def test_the_command_reports_what_it_cannot_do(tmp_path: Path) -> None:
    """Tell a missing file, a folder and a wrong invocation apart by the exit code."""
    missing = {"code": "file_unavailable", "status": "unavailable"}
    assert run("verify", tmp_path / "missing") == (3, {**missing, "file": "RECORD"})
    path = stored(tmp_path, "one.json", node("hypothesis"))
    assert run("project", path, tmp_path / "none" / "two.json") == (
        3,
        {**missing, "file": "OUTPUT"},
    )
    code, report = run("verify", tmp_path)
    assert (code, report["code"]) == (2, "not_regular_file")
    invalid = (4, {"code": "invalid_arguments", "status": "invalid_invocation"})
    for arguments in (
        (),
        ("verify",),
        ("verify", path, path),
        ("verify-edge", path),
        ("admit", path),
        ("admit", "--help"),
        ("verify", path, "--help"),
    ):
        assert run(*arguments) == invalid, arguments


@pytest.mark.parametrize("arguments", [["--help"], ["-h"], ["verify", "--help"], ["project", "-h"]])
def test_the_command_prints_its_usage(arguments: list[str]) -> None:
    """Name the three forms and the exit codes, and exit with zero."""
    output = io.StringIO()
    assert main(arguments, output=output) == 0
    for form in (
        "record verify RECORD",
        "record verify-edge EDGE FROM TO",
        "record project INPUT OUTPUT",
    ):
        assert f"probantia-admission {form}\n" in output.getvalue()


def test_a_report_that_cannot_be_written_is_unavailable(tmp_path: Path) -> None:
    """Exit with three when the destination of the report is closed."""
    path = stored(tmp_path, "one.json", node("hypothesis"))
    closed = io.StringIO()
    closed.close()
    assert main(["verify", str(path)], output=closed) == 3
    assert main([], output=closed) == 4


def test_the_installed_command_runs_the_group(tmp_path: Path) -> None:
    """Verify a record in a process of its own through the project's command."""
    document = node("hypothesis")
    path = stored(tmp_path, "one.json", document)
    result = subprocess.run(
        [sys.executable, "-c", PROCESS, "record", "verify", str(path)],
        env={**os.environ, "PYTHONPATH": str(Path(record.__file__).parents[1])},
        capture_output=True,
        text=True,
        timeout=300,
        check=False,
    )
    assert (result.returncode, result.stderr) == (0, "")
    assert json.loads(result.stdout)["record_sha256"] == sha256(document)


def test_the_main_function_takes_the_arguments_and_the_output_of_its_process() -> None:
    """Call it in a real process without an argument, as the entry point of a console script does."""
    called = subprocess.run(
        [
            sys.executable,
            "-c",
            "import probantia_admission.record as m; raise SystemExit(m.main())",
            "-h",
        ],
        env={**os.environ, "PYTHONPATH": str(Path(probantia_admission.__file__).parents[1])},
        capture_output=True,
        text=True,
        check=False,
    )
    assert (called.returncode, called.stderr) == (0, "")
    assert called.stdout.startswith("usage: ")
