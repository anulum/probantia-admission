# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-ADMISSION — tests of reading a manifest with its files
"""Hold manifests and real files against each other, in process and as installed."""

from __future__ import annotations

import hashlib
import io
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from manifest_documents import (
    CANONICAL_PAYLOAD,
    FILES,
    REPRODUCED,
    claim,
    manifest,
    reference,
    write,
)
from probantia_admission import manifest as module
from probantia_admission._record_files import MAX_RECORD_BYTES
from probantia_admission.manifest import check_manifest, main
from probantia_admission.payload import RecordError

EVERY = tuple(FILES)
#: One claim of each origin; the measured one was reproduced by somebody else, says its producer.
FULL = manifest(
    claim("measured", validation=REPRODUCED, evidence_maturity="validated", verdict="pass"),
    claim("simulated"),
    claim("executed", verdict="fail"),
    claim("architecture_only"),
    derived_from=[reference(b"an older manifest")],
)
#: Every reference of that manifest with the file that it means, written by hand.
PLACES = [
    ("/payload_ref", "payload"),
    ("/source_ref", "source"),
    ("/environment_ref", "environment"),
    ("/claims/0/scope/conditions_ref", "conditions"),
    ("/claims/0/source_refs/0", "trace"),
    ("/claims/0/validation/record_ref", "check"),
    ("/claims/0/measurement/target_ref", "target"),
    ("/claims/0/measurement/instrument_ref", "instrument"),
    ("/claims/0/measurement/acceptance_record_ref", "acceptance"),
    ("/claims/0/measurement/uncertainty_record_ref", "uncertainty"),
    ("/claims/1/scope/conditions_ref", "conditions"),
    ("/claims/1/source_refs/0", "trace"),
    ("/claims/2/scope/conditions_ref", "conditions"),
    ("/claims/2/source_refs/0", "trace"),
    ("/claims/3/scope/conditions_ref", "conditions"),
    ("/claims/3/source_refs/0", "trace"),
    ("/derived_from/0", None),
]


def run(*arguments: object) -> tuple[int, dict[str, Any]]:
    """Return the exit code and the report of the command."""
    stream = io.StringIO()
    code = main([str(one) for one in arguments], output=stream)
    report: dict[str, Any] = json.loads(stream.getvalue())
    return code, report


def test_every_reference_finds_its_file(tmp_path: Path) -> None:
    """Name the file behind each place, whatever the order of the files is."""
    path, files = write(tmp_path, FULL, *EVERY)
    for order in (files, files[::-1]):
        checked = check_manifest(path, order)
        found = [
            (one.place, None if one.file is None else order[one.file].stem)
            for one in checked.references
        ]
        assert found == PLACES
    data = path.read_bytes()
    assert checked.full_byte_sha256 == hashlib.sha256(data).hexdigest()
    form = json.dumps(FULL, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    assert checked.canonical_sha256 == hashlib.sha256(form).hexdigest()


def test_the_report_says_what_each_claim_can_support(tmp_path: Path) -> None:
    """Compare the whole report of the command with one written by hand."""
    path, files = write(tmp_path, FULL, "payload", "trace", "conditions")
    code, report = run("read", path, *files)
    assert code == 0
    argument = {"payload": 3, "trace": 4, "conditions": 5}
    assert report.pop("references") == [
        {
            "place": place,
            "sha256": hashlib.sha256(
                CANONICAL_PAYLOAD
                if name == "payload"
                else b"an older manifest"
                if name is None
                else FILES[name]
            ).hexdigest(),
            "digest_basis": "jcs_content" if name == "payload" else "raw_bytes",
            "argument": argument.get(name or ""),
        }
        for place, name in PLACES
    ]
    measured = [f"/claims/0/measurement/{one}_ref" for one in ("target", "instrument")]
    measured += [f"/claims/0/measurement/{one}_record_ref" for one in ("acceptance", "uncertainty")]
    assert report.pop("claims") == [
        {
            "claim_id": f"the-{origin}-one",
            "place": f"/claims/{at}",
            "origin": origin,
            "is_evidence": origin != "architecture_only",
            "supports": supports,
            "validation": "not_claimed" if at else "independently_reproduced",
            "verdict": verdict,
            "not_computed": [] if at else ["/claims/0/validation/record_ref", *measured],
        }
        for at, (origin, supports, verdict) in enumerate(
            [
                ("measured", "physical", "pass"),
                ("simulated", "simulator", "not_evaluated"),
                ("executed", None, "fail"),
                ("architecture_only", None, "not_evaluated"),
            ]
        )
    ]
    assert report.pop("producer") == FULL["producer"]
    assert report.pop("created_at") == FULL["created_at"]
    assert report.pop("full_byte_sha256") == hashlib.sha256(path.read_bytes()).hexdigest()
    assert len(report.pop("canonical_sha256")) == 64
    assert report == {"status": "read"}


@pytest.mark.parametrize(
    ("name", "data"),
    [
        ("trace", FILES["trace"] + b"\n"),
        ("trace", FILES["trace"][:-1]),
        ("trace", b""),
        ("payload", b'{"rate": 0.26, "count": 3}'),
        ("payload", b'{"rate": 0.25, "count": 3'),
        ("payload", b"\xff\xfe"),
    ],
    ids=["one byte more", "one byte less", "empty", "another number", "no JSON", "no text"],
)
def test_a_changed_file_is_refused_with_its_place(tmp_path: Path, name: str, data: bytes) -> None:
    """Refuse a file that no reference means, and name it."""
    path, files = write(tmp_path, FULL, "conditions", name)
    files[1].write_bytes(data)
    assert run("read", path, *files) == (
        2,
        {
            "status": "refused",
            "code": "reference_mismatch",
            "detail": "no reference of the manifest has the bytes of the file",
            "argument": 4,
        },
    )
    with pytest.raises(RecordError) as error:
        check_manifest(path, files)
    assert (error.value.code, error.value.detail.partition(":")[0]) == ("reference_mismatch", "2")


@pytest.mark.parametrize(
    ("data", "reason"),
    [
        (b'{"rate": 0.25000000000000001, "count": 3}', "a number says another value than binary64"),
        (b'{"rate": 1e-9999615999999999996}', "a number says another value than binary64"),
        (b'{"rate": 0.25, "rate": 0.25, "count": 3}', "an object repeats a key"),
        (b'{"rate": NaN, "count": 3}', "NaN and infinities are not JSON numbers"),
    ],
    ids=["a number that binary64 changes", "a long exponent", "a key twice", "not a number"],
)
def test_a_document_without_a_canonical_form_is_refused_with_the_reason(
    tmp_path: Path, data: bytes, reason: str
) -> None:
    """Say why no reference by its canonical form can mean a JSON document."""
    path, files = write(tmp_path, FULL, "payload")
    files[0].write_bytes(data)
    code, report = run("read", path, *files)
    assert (code, report["code"], report["argument"]) == (2, "reference_mismatch", 3)
    assert "the bytes of the file; it has no canonical form: " in report["detail"]
    assert reason in report["detail"]
    stated = manifest(source_ref=reference(data))
    path, _ = write(tmp_path, stated)
    assert check_manifest(path, files).references[1].file == 0


def test_the_basis_of_a_reference_decides(tmp_path: Path) -> None:
    """Tell raw bytes from their canonical form, and find a file that is meant in both ways."""
    path, files = write(tmp_path, manifest(), "payload")
    raw = manifest(payload_ref=reference(FILES["payload"], "raw_bytes", "example.payload.v1"))
    assert check_manifest(path, files).references[0].file == 0
    path, files = write(tmp_path, raw, "payload")
    assert check_manifest(path, files).references[0].file == 0
    wrong = manifest(payload_ref=reference(FILES["payload"], "jcs_content", "example.payload.v1"))
    path, files = write(tmp_path, wrong, "payload")
    assert run("read", path, *files)[1]["code"] == "reference_mismatch"
    both = manifest(
        payload_ref=reference(CANONICAL_PAYLOAD, "jcs_content", "example.payload.v1"),
        source_ref=reference(FILES["payload"]),
    )
    path, files = write(tmp_path, both, "payload")
    assert [one.file for one in check_manifest(path, files).references[:3]] == [0, 0, None]
    path, files = write(
        tmp_path, manifest(derived_from=[reference(CANONICAL_PAYLOAD, "jcs_content")]), "payload"
    )
    found = [one.place for one in check_manifest(path, files).references if one.file == 0]
    assert found == ["/payload_ref", "/derived_from/0"]


@pytest.mark.parametrize("basis", ["raw_bytes", "jcs_content"])
def test_the_length_counts_beside_the_digest(tmp_path: Path, basis: str) -> None:
    """Refuse a file whose digest is right and whose length the manifest states otherwise."""
    data = CANONICAL_PAYLOAD if basis == "jcs_content" else FILES["payload"]
    stated = {**reference(data, basis, "example.payload.v1"), "byte_length": str(len(data) + 1)}
    path, files = write(tmp_path, manifest(payload_ref=stated), "payload")
    assert run("read", path, *files)[1]["code"] == "reference_mismatch"


def test_a_file_that_is_no_file_stops_the_reading(tmp_path: Path) -> None:
    """Refuse a link, a folder and a file that is too long, and report one that is absent."""
    path, files = write(tmp_path, FULL, "trace")
    link, long = tmp_path / "link", tmp_path / "long"
    link.symlink_to(files[0])
    with long.open("wb") as handle:
        handle.truncate(MAX_RECORD_BYTES + 1)
    for file, code in ((link, "not_regular_file"), (long, "document_too_large")):
        assert run("read", path, files[0], file)[1] == {
            "status": "refused",
            "code": code,
            "detail": run("read", path, file)[1]["detail"],
            "argument": 4,
        }
    assert run("read", long)[1]["argument"] == 2
    assert run("read", path, tmp_path / "absent") == (
        3,
        {"status": "unavailable", "code": "file_unavailable", "argument": 3},
    )
    with pytest.raises(FileNotFoundError):
        check_manifest(tmp_path / "absent")
    with long.open("wb") as handle:
        handle.truncate(MAX_RECORD_BYTES)
    longest = manifest(source_ref=reference(long.read_bytes()))
    path, _ = write(tmp_path, longest)
    assert check_manifest(path, [long]).references[1].file == 0


@pytest.mark.parametrize("arguments", [[], ["read"], ["write", "x"], ["--help", "x"]])
def test_other_arguments_are_no_invocation(arguments: list[str]) -> None:
    """Say so with exit code 4, whatever the files are."""
    assert run(*arguments) == (4, {"code": "invalid_arguments", "status": "invalid_invocation"})


@pytest.mark.parametrize("arguments", [["--help"], ["-h"], ["read", "--help"], ["read", "-h"]])
def test_help_prints_the_usage(arguments: list[str]) -> None:
    """Print the usage alone or after the word of the group."""
    stream = io.StringIO()
    assert main(arguments, output=stream) == 0
    assert stream.getvalue().startswith("usage: probantia-admission manifest read MANIFEST")


def test_the_installed_command_reads_a_manifest(tmp_path: Path) -> None:
    """Run the group in a process of its own, with the arguments and the output of that process."""
    path, files = write(tmp_path, FULL, *EVERY)
    program = f"import sys; from {module.__name__} import main; sys.exit(main())"
    ended = subprocess.run(
        [sys.executable, "-c", program, "read", str(path), *map(str, files)],
        env={**os.environ, "PYTHONPATH": os.pathsep.join(filter(None, sys.path))},
        capture_output=True,
        text=True,
        timeout=300,
        check=False,
    )
    assert (ended.returncode, ended.stderr) == (0, "")
    assert json.loads(ended.stdout) == run("read", path, *files)[1]
