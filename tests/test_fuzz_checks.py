# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-ADMISSION — fuzzing tests
"""Run the fuzzers' checks on the documents worth keeping and hold their image to the selected releases."""

from __future__ import annotations

import cProfile
import json
import re
import subprocess
import sys
import zipfile
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from types import CodeType

import pytest

from fuzz_checks import (
    MAX_DOCUMENT_BYTES,
    check_document,
    check_strict_json,
    require_canonical_form,
    require_exact_form,
    require_same_manifest,
    require_same_record,
    require_same_set,
    require_same_submission,
    write_seeds,
)
from manifest_documents import SOUND_CLAIMS, claim, manifest
from probantia_admission._canonical_form import canonical_form
from probantia_admission._manifest_form import manifest_document
from probantia_admission._planted_set import planted_set
from probantia_admission._submission_form import submission_document
from probantia_admission.payload import RecordError
from probantia_admission.record import project_record
from record_documents import PAYLOADS, digest, edge, encode, node
from scheduled_workflow_rules import FUZZ_IMAGES
from workflow_rules import SETUP_UV_INPUTS

ROOT = Path(__file__).resolve().parents[1]
DOCKERFILE = (ROOT / ".clusterfuzzlite/Dockerfile").read_text(encoding="utf-8")
BUILD = (ROOT / ".clusterfuzzlite/build.sh").read_text(encoding="utf-8")


def _reached(check: Callable[[bytes], None], data: bytes, comparison: CodeType) -> bool:
    """Run a check and return whether it came to a comparison."""
    profile = cProfile.Profile()
    profile.runcall(check, data)
    return any(entry.code is comparison for entry in profile.getstats())


def _compared(data: bytes) -> bool:
    """Run the check and return whether it came to the comparison of the canonical form."""
    return _reached(check_strict_json, data, require_canonical_form.__code__)


@pytest.mark.parametrize(
    "data",
    [
        b'{"b":[1,-0,true,null],"a":{"":"\\u0041\\/"}}',
        # The standard library escapes this character only in its ASCII mode, the canonical form never.
        b'"\x7f"',
        '{"é":"\U0001f600","z":"\u2028"}'.encode(),
        b" [ ] ",
    ],
)
def test_accepted_documents_keep_their_canonical_form(data: bytes) -> None:
    """Accept values of every kind and come to the comparison, which the independent encoder joins for ASCII."""
    assert _compared(data)


@pytest.mark.parametrize(
    "data",
    [
        b"",
        b"\xff\xfe",
        b'{"a":1,"a":1}',
        b"1.5",
        b"9007199254740992",
        b'"\\ud800"',
        b"[" * 100_000,
        b"[" * 65 + b"]" * 65,
        b" " * (MAX_DOCUMENT_BYTES + 1),
    ],
)
def test_refused_documents_end_the_check(data: bytes) -> None:
    """Treat a named refusal as an answer, never as a finding, and compare nothing."""
    assert not _compared(data)


@pytest.mark.parametrize(
    ("claimed", "reason"),
    [
        (b'{"a": 1}', "does not read back as itself"),
        (b'{"a":2}', "differs from the independent encoder"),
    ],
)
def test_a_wrong_canonical_form_is_a_finding(claimed: bytes, reason: str) -> None:
    """Report bytes that are not in the canonical form, and those of another value."""
    with pytest.raises(AssertionError, match=reason):
        require_canonical_form({"a": 1}, claimed)


def test_the_image_builds_with_the_selected_releases() -> None:
    """Pin both images by digest and use the uv release and the interpreter of the other workflows."""
    images = re.findall(r"^FROM (\S+)", DOCKERFILE, re.MULTILINE)
    assert len(images) == 2 and all(re.search(r"@sha256:[0-9a-f]{64}$", image) for image in images)
    assert f"/uv:{SETUP_UV_INPUTS['version']}@" in images[0]
    assert f"uv venv --python {SETUP_UV_INPUTS['python-version']} " in DOCKERFILE
    assert "--require-hashes --only-binary :all:" in DOCKERFILE
    receipt = json.loads((ROOT / "workflow-provenance.json").read_bytes())["fuzzing_images"]
    assert receipt["images"] == [
        *images,
        *(image.removeprefix("docker://") for image in FUZZ_IMAGES),
    ]


def test_every_kind_of_record_reads_back_as_itself() -> None:
    """Come to the comparison for each kind of node and an edge, in the one form and in another layout."""
    documents = [
        *(node(kind) for kind in sorted(PAYLOADS)),
        edge("frames", digest("a"), digest("b")),
    ]
    for document in documents:
        assert _reached(check_document, encode(document), require_same_record.__code__)
        assert _reached(
            check_document, json.dumps(document, indent=1).encode(), require_same_record.__code__
        )


@pytest.fixture(scope="module")
def seeds(tmp_path_factory: pytest.TempPathFactory) -> dict[str, bytes]:
    """Return the documents that the engine starts from, by their names in the archive."""
    archive = tmp_path_factory.mktemp("seeds") / "seeds.zip"
    count = write_seeds(ROOT / "tools/wheel_boundary_cases.json", archive)
    with zipfile.ZipFile(archive) as stored:
        documents = {name: stored.read(name) for name in stored.namelist()}
    assert len(documents) == len({*documents.values()}) == count
    return documents


def test_the_engine_starts_from_sound_documents(seeds: dict[str, bytes]) -> None:
    """Find a document of each known form that reaches its comparison, and one that is refused."""
    records = [
        _reached(check_document, one, require_same_record.__code__) for one in seeds.values()
    ]
    submissions = [
        _reached(check_document, one, require_same_submission.__code__) for one in seeds.values()
    ]
    assert sum(records) >= 5
    manifests = [
        _reached(check_document, one, require_same_manifest.__code__) for one in seeds.values()
    ]
    sets = [_reached(check_document, one, require_same_set.__code__) for one in seeds.values()]
    assert sum(submissions) >= 2
    assert sum(manifests) >= 1
    assert sum(sets) >= 1
    known = [sum(forms) for forms in zip(records, submissions, manifests, sets, strict=True)]
    assert set(known) == {0, 1}
    assert all(name.endswith(".json") for name in seeds)


def test_an_archive_is_not_replaced(tmp_path: Path) -> None:
    """Refuse to write over an archive that is there."""
    archive = tmp_path / "seeds.zip"
    archive.write_bytes(b"kept")
    with pytest.raises(FileExistsError):
        write_seeds(ROOT / "tools/wheel_boundary_cases.json", archive)
    assert archive.read_bytes() == b"kept"


@pytest.mark.parametrize("data", [b"", b"[]", b"{", b'{"schema_id":"x"}', b"\xff"])
def test_a_document_of_no_known_form_ends_the_check(data: bytes) -> None:
    """Treat the refusals of both readers as an answer and compare nothing."""
    assert not _reached(check_document, data, require_same_record.__code__)
    assert not _reached(check_document, data, require_same_submission.__code__)
    assert not _reached(check_document, data, require_same_manifest.__code__)
    assert not _reached(check_document, data, require_same_set.__code__)


def test_every_kind_of_claim_reads_back_as_itself() -> None:
    """Come to the comparison for a manifest with each sound claim, in any layout."""
    for one in SOUND_CLAIMS.values():
        data = json.dumps(manifest(one), indent=1).encode()
        assert _reached(check_document, data, require_same_manifest.__code__)


def test_another_manifest_is_a_finding() -> None:
    """Report the form of another manifest."""
    stated = manifest_document(manifest())
    require_same_manifest(stated, manifest())
    with pytest.raises(AssertionError, match="another manifest"):
        require_same_manifest(stated, manifest(claim("executed")))


def test_another_set_is_a_finding() -> None:
    """Come to the comparison for a sealed set in any layout, and report the form of another one."""
    sealed = json.loads((ROOT / "tests/planted_challenge_set.json").read_bytes())
    data = json.dumps(sealed, indent=1).encode()
    assert _reached(check_document, data, require_same_set.__code__)
    require_same_set(planted_set(sealed), sealed)
    with pytest.raises(AssertionError, match="another set"):
        require_same_set(planted_set(sealed), {**sealed, "name": "another-one"})


def test_a_document_with_a_fraction_has_one_exact_form() -> None:
    """Come to the comparison of the exact form, which no record may have, and not for a refusal."""
    assert _reached(check_document, b'{"b": 1.50, "a": 1e2}', require_exact_form.__code__)
    assert not _reached(check_document, b"[9007199254740993]", require_exact_form.__code__)
    assert not _reached(check_document, b"1e-9999615999999999996", require_exact_form.__code__)


def test_a_large_number_is_compared_as_the_value_it_stands_for() -> None:
    """Take a form without an exponent for a binary64 value: its digits are the shortest, not the exact ones."""
    form = canonical_form(b"660000008161279E2")
    assert form == b"66000000816127900"
    assert int(float(form)) == 66000000816127904
    require_exact_form(b"660000008161279E2", form)
    with pytest.raises(AssertionError, match="holds other values"):
        require_exact_form(b"660000008161279E2", b"66000000816127920")


@pytest.mark.parametrize(
    ("form", "reason"), [(b"[1.50]", "has another form"), (b"[2.5]", "holds other values")]
)
def test_a_wrong_exact_form_is_a_finding(form: bytes, reason: str) -> None:
    """Report bytes that are not in the exact form, and those of another value."""
    with pytest.raises(AssertionError, match=reason):
        require_exact_form(b"[1.5]", form)


def test_another_record_is_a_finding() -> None:
    """Report the form of another record, a form that is refused, and a digest of other bytes."""
    document = encode(node("hypothesis"))
    projection = project_record(document)
    with pytest.raises(AssertionError, match="another record"):
        require_same_record(projection, encode(node("frame_review")))
    with pytest.raises(RecordError, match="record_not_canonical"):
        require_same_record(projection, document + b"\n")
    with pytest.raises(AssertionError, match="not that of its one form"):
        require_same_record(replace(projection, record_sha256=digest("other")), document)


def test_another_submission_is_a_finding(seeds: dict[str, bytes]) -> None:
    """Report a submission with another member, and one whose digest differs although it reads the same."""
    data = next(
        one
        for one in seeds.values()
        if _reached(check_document, one, require_same_submission.__code__)
    )
    value = json.loads(data)
    stated = submission_document(value)
    require_same_submission(stated, value, json.loads(data))
    with pytest.raises(AssertionError, match="another submission"):
        require_same_submission(stated, value, {**value, "attempt_id": "run-9"})
    with pytest.raises(AssertionError, match="another submission"):
        require_same_submission(stated, {**value, "more": 1}, value)


@pytest.mark.parametrize("check", ["strict_json", "document"])
def test_the_launchers_hand_over_the_tested_checks(check: str) -> None:
    """Let the image's launchers name the checks the tests run, and hold no other statement of the package."""
    loop, _, rest = BUILD.partition("<<LAUNCHER\n")
    assert "\nfor check in strict_json document; do\n" in loop
    launcher = rest.partition("LAUNCHER\n")[0].replace("$check", check)
    assert f"from fuzz_checks import check_{check}\n" in launcher
    assert launcher.endswith(f"atheris.Setup(sys.argv, check_{check})\natheris.Fuzz()\n")


def test_the_image_writes_the_starting_documents(tmp_path: Path) -> None:
    """Run the last command of the build as it stands and find the archive under the name the engine expects."""
    command = BUILD[BUILD.index("PYTHONPATH=src:tools python") :]
    environment = {
        "OUT": str(tmp_path),
        "PATH": f"{Path(sys.executable).parent}:/usr/bin:/bin",
        "PYTHONDONTWRITEBYTECODE": "1",
    }
    subprocess.run(["/bin/bash", "-euc", command], cwd=ROOT, env=environment, check=True)
    archive = tmp_path / "fuzz_document_seed_corpus.zip"
    with zipfile.ZipFile(archive) as stored:
        assert "0.json" in stored.namelist()
