# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-ADMISSION — writing and checking the conformance package
"""Write the conformance package, take it as its receiver does, and damage it in every way that a receiver refuses.

The digests are computed here again with :mod:`hashlib` and :mod:`json`, and once with ``sha256sum``. A damaged
package gets its lists renewed, unless the damage is in the lists, so that each case meets the rule it is about.
"""

from __future__ import annotations

import hashlib
import io
import json
import os
import re
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from conformance_check import MAX_FILE_BYTES, check_files
from conformance_package import VERSION, main, read_package

ROOT = Path(__file__).resolve().parents[1]
AT = "2026-12-27T09:00:00Z"
ONE = "claim-ceiling-procedure.simulator-caps.no-envelope"
ONE_FILE = f"fixtures/{ONE}.json"
TABLE = "tables/gate_order.json"

type Files = dict[str, bytes]


def run(*arguments: str) -> tuple[int, dict[str, Any]]:
    """Run the command in process; return the exit code and the parsed report."""
    stream = io.StringIO()
    code = main([*arguments], output=stream)
    report: dict[str, Any] = json.loads(stream.getvalue())
    assert report.pop("gate") == "conformance-package"
    return code, report


@pytest.fixture(scope="module")
def package(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Write the package once for the module; no test changes it."""
    folder = tmp_path_factory.mktemp("package") / "written"
    code, report = run("write", str(folder), AT)
    assert (code, report["status"]) == (0, "written")
    return folder


def canonical(value: object) -> str:
    """Return the SHA-256 of the canonical form; for ASCII text without floats this is RFC 8785."""
    text = json.dumps(value, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode()).hexdigest()


def test_the_package_states_its_files_and_fixtures_as_they_are(package: Path) -> None:
    """Compute every digest and number of the manifest again, and find every fixture in its place."""
    manifest = json.loads((package / "MANIFEST.json").read_bytes())
    paths = {path.relative_to(package).as_posix() for path in package.rglob("*") if path.is_file()}
    assert {entry["path"] for entry in manifest["files"]} == paths - {"MANIFEST.json", "SHA256SUMS"}
    bare = {path for path in paths if path.endswith(".json")} | {"SHA256SUMS"}
    assert {path for path in paths if path.endswith(".license")} == {
        f"{one}.license" for one in bare
    }
    for entry in manifest["files"]:
        data = (package / entry["path"]).read_bytes()
        assert (entry["sha256"], entry["bytes"]) == (hashlib.sha256(data).hexdigest(), len(data))
    fixtures: dict[str, Any] = {}
    for path in paths:
        if path.startswith("fixtures/") and path.endswith(".json"):
            fixtures[path] = json.loads((package / path).read_bytes())
        elif path.startswith("tables/") and path.endswith(".json"):
            table = json.loads((package / path).read_bytes())
            assert path == f"tables/{table['table_id']}.json"
            fixtures |= {f"{path}#{row['fixture_id']}": row for row in table["rows"]}
    assert {entry["location"] for entry in manifest["fixtures"]} == {*fixtures}
    for entry in manifest["fixtures"]:
        fixture = fixtures[entry["location"]]
        assert entry["input_sha256"] == canonical(fixture["input"])
        assert entry["expected_sha256"] == canonical(fixture["expected"])
        assert fixture["fixture_id"] == entry["fixture_id"]
        assert len(entry["fixture_id"]) <= 96
        assert re.fullmatch(r"claim-ceiling-procedure(\.[a-z0-9-]+){2}", entry["fixture_id"])
    results = {(entry["input_sha256"], entry["expected_sha256"]) for entry in manifest["fixtures"]}
    assert len(results) == len({one for one, _ in results}) == len(fixtures) == 300
    assert (manifest["version"], manifest["created_utc"]) == (VERSION, AT)
    assert f"`claim-ceiling-procedure` {VERSION}\n" in (package / "README.md").read_text()


def test_the_list_of_digests_is_what_sha256sum_writes(package: Path) -> None:
    """Compare the list with the output of the program, which also accepts it."""
    listed = (package / "SHA256SUMS").read_text()
    names = [line.split("  ")[1] for line in listed.splitlines()]
    command = ["sha256sum", "--", *names]
    written = subprocess.run(command, cwd=package, capture_output=True, text=True, check=True)
    assert written.stdout == listed
    assert {*names} == {*read_package(package)} - {"SHA256SUMS"}


def test_the_same_time_gives_the_same_bytes(package: Path, tmp_path: Path) -> None:
    """Write the package again, and once with another time, which only the manifest states."""
    again, later = tmp_path / "again", tmp_path / "later"
    again.mkdir()
    assert run("write", str(again), AT)[0] == 0
    assert read_package(again) == read_package(package)
    assert run("write", str(later), "2026-12-27T09:00:01Z")[0] == 0
    first, second = read_package(package), read_package(later)
    changed = {path for path in first if first[path] != second[path]}
    assert changed == {"MANIFEST.json", "SHA256SUMS"}


def test_a_receiver_takes_the_package(package: Path) -> None:
    """Report no reason to refuse it, with the digest of the manifest."""
    manifest = hashlib.sha256((package / "MANIFEST.json").read_bytes()).hexdigest()
    code, report = run("check", str(package))
    assert (code, report) == (0, {"status": "passed", "manifest_sha256": manifest, "reasons": []})


def renewed(files: Files) -> Files:
    """Return the files with a manifest and a list of digests that agree with the others."""
    manifest = json.loads(files["MANIFEST.json"])
    others = sorted({*files} - {"MANIFEST.json", "SHA256SUMS"})
    manifest["files"] = [
        {
            "path": path,
            "sha256": hashlib.sha256(files[path]).hexdigest(),
            "bytes": len(files[path]),
        }
        for path in others
    ]
    return summed({**files, "MANIFEST.json": json.dumps(manifest).encode()})


def summed(files: Files) -> Files:
    """Return the files with a list of digests that agrees with the others."""
    lines = [
        f"{hashlib.sha256(files[path]).hexdigest()}  {path}\n"
        for path in files
        if path != "SHA256SUMS"
    ]
    return {**files, "SHA256SUMS": "".join(lines).encode()}


def edited(path: str, change: Callable[[Any], object]) -> Callable[[Files], Files]:
    """Return a damage that changes one JSON file and renews the lists."""

    def damage(files: Files) -> Files:
        document = json.loads(files[path])
        change(document)
        return renewed({**files, path: json.dumps(document).encode()})

    return damage


def listed(change: Callable[[Any], object]) -> Callable[[Files], Files]:
    """Return a damage that changes the manifest and leaves its list of files as it then is."""

    def damage(files: Files) -> Files:
        manifest = json.loads(files["MANIFEST.json"])
        change(manifest)
        return summed({**files, "MANIFEST.json": json.dumps(manifest).encode()})

    return damage


def entry(name: str, value: object) -> Callable[[Any], object]:
    """Return a change of what the manifest says about one fixture."""

    def change(manifest: Any) -> None:
        next(one for one in manifest["fixtures"] if one["fixture_id"] == ONE)[name] = value

    return change


def moved(name: str, family: str) -> Callable[[Files], Files]:
    """Return a damage that gives one fixture another name and family everywhere."""

    def damage(files: Files) -> Files:
        fixture = {**json.loads(files[ONE_FILE]), "fixture_id": name, "family_id": family}
        path = f"fixtures/{name}.json"
        manifest = json.loads(files["MANIFEST.json"])
        one = next(one for one in manifest["fixtures"] if one["fixture_id"] == ONE)
        one.update(fixture_id=name, family_id=family, location=path)
        kept = {key: data for key, data in files.items() if key != ONE_FILE}
        changed = {
            path: json.dumps(fixture).encode(),
            "MANIFEST.json": json.dumps(manifest).encode(),
        }
        return renewed({**kept, **changed})

    return damage


def result(change: Callable[[dict[str, Any]], object], kind: str) -> Callable[[Files], Files]:
    """Return a damage that changes one expected result, with its digest and kind in the index."""

    def damage(files: Files) -> Files:
        fixture = json.loads(files[ONE_FILE])
        change(fixture["expected"])
        manifest = json.loads(files["MANIFEST.json"])
        one = next(one for one in manifest["fixtures"] if one["fixture_id"] == ONE)
        one.update(expected_sha256=canonical(fixture["expected"]), expected_kind=kind)
        return renewed(
            {
                **files,
                ONE_FILE: json.dumps(fixture).encode(),
                "MANIFEST.json": json.dumps(manifest).encode(),
            }
        )

    return damage


def repeated(manifest: Any) -> None:
    """Name one fixture twice, with another digest."""
    manifest["fixtures"].append({**manifest["fixtures"][0], "input_sha256": "0" * 64})


FAMILY = "claim-ceiling-procedure.simulator-caps"
ROW = "claim-ceiling-procedure.gate-order.target-data-before-invalid-envelope"
DAMAGED: list[tuple[str, Callable[[Files], Files], list[tuple[str, str]]]] = [
    (
        "a manifest of another schema",
        edited("MANIFEST.json", lambda data: data.update(schema="conformance_package.v2")),
        [("MANIFEST.json", "invalid_value")],
    ),
    (
        "a manifest without a member",
        edited("MANIFEST.json", lambda data: data.pop("licence")),
        [("MANIFEST.json", "missing_field")],
    ),
    (
        "a manifest with a further member",
        edited("MANIFEST.json", lambda data: data.update(more=1)),
        [("MANIFEST.json", "unexpected_field")],
    ),
    (
        "a manifest of a time that is none",
        edited("MANIFEST.json", lambda data: data.update(created_utc="2026-02-30T00:00:00Z")),
        [("MANIFEST.json", "invalid_value")],
    ),
    (
        "a manifest that is no JSON",
        lambda files: {**files, "MANIFEST.json": b"{"},
        [("MANIFEST.json", "digest_list_differs"), ("MANIFEST.json", "not_json")],
    ),
    (
        "one identifier for two fixtures",
        edited("MANIFEST.json", repeated),
        [("MANIFEST.json", "duplicate_occurrence")],
    ),
    (
        "another contract",
        edited("MANIFEST.json", lambda data: data.update(contract_sha256="0" * 64)),
        [("MANIFEST.json", "invalid_value")],
    ),
    (
        "an unknown runtime",
        edited("MANIFEST.json", lambda data: data["families"][0].update(runtimes=["cobol"])),
        [("MANIFEST.json", "invalid_value")],
    ),
    (
        "a fixture without a class of publication",
        edited(
            "MANIFEST.json",
            lambda data: [one.pop("publication_class") for one in data["fixtures"]],
        ),
        [("MANIFEST.json", "missing_field")],
    ),
    (
        "a capital letter in a name",
        moved(f"{FAMILY}.No-envelope", FAMILY),
        [(f"{FAMILY}.No-envelope", "name_breaks_the_rule")],
    ),
    (
        "a name that is too long",
        moved(f"{FAMILY}.{'n' * 58}", FAMILY),
        [(f"{FAMILY}.{'n' * 58}", "name_breaks_the_rule")],
    ),
    (
        "a name under another family",
        moved("claim-ceiling-procedure.base.no-envelope", FAMILY),
        [("claim-ceiling-procedure.base.no-envelope", "name_of_another_family")],
    ),
    (
        "a family that nobody declared",
        moved("claim-ceiling-procedure.more.no-envelope", "claim-ceiling-procedure.more"),
        [("claim-ceiling-procedure.more.no-envelope", "family_not_declared")],
    ),
    (
        "a family of another package",
        moved("another-package.more.no-envelope", "another-package.more"),
        [
            ("another-package.more.no-envelope", "family_not_declared"),
            ("another-package.more.no-envelope", "name_of_another_family"),
        ],
    ),
    (
        "other bytes than both lists say",
        lambda files: {**files, "README.md": files["README.md"] + b"\n"},
        [("README.md", "digest_list_differs"), ("README.md", "manifest_differs")],
    ),
    (
        "another length than the file has",
        listed(lambda data: data["files"][0].update(bytes=data["files"][0]["bytes"] + 1)),
        [("MANIFEST.json.license", "manifest_differs")],
    ),
    (
        "a file listed twice",
        listed(lambda data: data["files"].append({**data["files"][0], "bytes": 1})),
        [("MANIFEST.json", "duplicate_occurrence")],
    ),
    (
        "a family declared twice",
        listed(lambda data: data["families"].append({**data["families"][0], "title": "More."})),
        [("MANIFEST.json", "duplicate_occurrence")],
    ),
    (
        "a file that no list names",
        lambda files: {**files, "more.txt": b""},
        [("more.txt", "digest_list_differs"), ("more.txt", "manifest_differs")],
    ),
    (
        "a listed file that is missing",
        lambda files: {path: data for path, data in files.items() if path != TABLE + ".license"},
        [(TABLE + ".license", "digest_list_differs"), (TABLE + ".license", "manifest_differs")],
    ),
    (
        "a list with one blank between digest and name",
        lambda files: {**files, "SHA256SUMS": files["SHA256SUMS"].replace(b"  README", b" README")},
        [("README.md", "digest_list_differs"), ("SHA256SUMS", "not_a_digest_of_a_new_file")],
    ),
    (
        "a list that names a file twice",
        lambda files: {
            **files,
            "SHA256SUMS": files["SHA256SUMS"] + files["SHA256SUMS"].splitlines(keepends=True)[0],
        },
        [("SHA256SUMS", "not_a_digest_of_a_new_file")],
    ),
    (
        "another name than the index says",
        edited(ONE_FILE, lambda data: data.update(fixture_id=f"{ONE}-2")),
        [(ONE, "invalid_value")],
    ),
    (
        "another family than the index says",
        edited(ONE_FILE, lambda data: data.update(family_id="claim-ceiling-procedure.base")),
        [(ONE, "invalid_value")],
    ),
    (
        "another input than the index says",
        edited(ONE_FILE, lambda data: data["input"].update(evaluator="same_seat")),
        [(ONE, "input_digest_differs")],
    ),
    (
        "another result than the index says",
        edited(ONE_FILE, lambda data: data["expected"].update(document=None)),
        [(ONE, "expected_digest_differs")],
    ),
    (
        "a location that is not there",
        edited("MANIFEST.json", entry("location", "fixtures/nowhere.json")),
        [(ONE_FILE, "fixture_not_indexed"), (ONE, "location_not_found")],
    ),
    (
        "a private fixture",
        lambda files: edited("MANIFEST.json", entry("publication_class", "private"))(
            edited(ONE_FILE, lambda data: data.update(publication_class="private"))(files)
        ),
        [(ONE, "fixture_private")],
    ),
    (
        "a fixture of another class than the index says",
        edited(ONE_FILE, lambda data: data.update(publication_class="private")),
        [(ONE, "invalid_value")],
    ),
    (
        "a fixture with a further member",
        edited(ONE_FILE, lambda data: data.update(more=1)),
        [(ONE, "unexpected_field")],
    ),
    (
        "a fixture that is a list",
        lambda files: renewed({**files, ONE_FILE: b"[]"}),
        [(ONE, "wrong_type")],
    ),
    (
        "a fixture that is no JSON",
        lambda files: renewed({**files, ONE_FILE: b"0.5"}),
        [(ONE_FILE, "float_not_allowed"), (ONE, "location_not_found")],
    ),
    (
        "a row that the index does not know",
        edited(TABLE, lambda data: data["rows"].append({**data["rows"][0], "fixture_id": "more"})),
        [(f"{TABLE}#more", "fixture_not_indexed")],
    ),
    (
        "a row that is there twice",
        edited(TABLE, lambda data: data["rows"].append({**data["rows"][0], "input": {}})),
        [(f"{TABLE}#{ROW}", "fixture_stated_twice")],
    ),
    (
        "free text beside an exit code",
        result(
            lambda data: data.update(
                kind="exit-code-and-json", exit_code=2, stderr_class="No such file: x"
            ),
            "exit-code-and-json",
        ),
        [(ONE, "invalid_value")],
    ),
    (
        "an exit code beside a plain document",
        result(lambda data: data.update(exit_code=2), "json-document"),
        [(ONE, "unexpected_field")],
    ),
    (
        "another kind than the index says",
        result(
            lambda data: data.update(kind="exit-code-and-json", exit_code=3, stderr_class=None),
            "json-document",
        ),
        [(ONE, "invalid_value")],
    ),
    (
        "an exit code that is no number",
        result(
            lambda data: data.update(kind="exit-code-and-json", exit_code="3", stderr_class=None),
            "exit-code-and-json",
        ),
        [(ONE, "wrong_type")],
    ),
]


@pytest.mark.parametrize(
    ("damage", "reasons"), [case[1:] for case in DAMAGED], ids=[case[0] for case in DAMAGED]
)
def test_a_receiver_refuses_a_damaged_package(
    package: Path, damage: Callable[[Files], Files], reasons: list[tuple[str, str]]
) -> None:
    """Name exactly the damage: its file or fixture and its kind."""
    found = [(issue.path, issue.code) for issue in check_files(damage(read_package(package)))]
    assert found == sorted(reasons)


@pytest.mark.parametrize(
    ("change", "code"),
    [({"table_id": "another"}, "invalid_value"), ({"more": 1}, "unexpected_field")],
)
def test_a_table_of_another_form_loses_all_its_rows(
    package: Path, change: dict[str, Any], code: str
) -> None:
    """Name the table once and every fixture that the index looks for in it."""
    damage = edited(TABLE, lambda data: data.update(change))
    found = [(issue.path, issue.code) for issue in check_files(damage(read_package(package)))]
    rows = json.loads((package / TABLE).read_bytes())["rows"]
    lost = [(row["fixture_id"], "location_not_found") for row in rows]
    assert found == sorted([(TABLE, code), *lost])


@pytest.mark.parametrize("error", ["file_unavailable", None])
def test_a_result_with_an_exit_code_can_be_taken(package: Path, error: str | None) -> None:
    """Take the second kind of result with a class of error or none."""
    change = result(
        lambda data: data.update(kind="exit-code-and-json", exit_code=3, stderr_class=error),
        "exit-code-and-json",
    )
    assert check_files(change(read_package(package))) == ()


def test_a_name_of_the_greatest_length_is_taken(package: Path) -> None:
    """Accept a name of 96 characters, the longest that the rule allows."""
    name = f"{FAMILY}.{'n' * (96 - len(FAMILY) - 1)}"
    assert check_files(moved(name, FAMILY)(read_package(package))) == ()


@pytest.mark.parametrize(
    ("profile", "codes"),
    [("claim-ceiling-input.v1", ["equal_input_with_another_result"]), ("another-input.v1", [])],
)
def test_one_input_has_one_result_in_its_profile(
    package: Path, profile: str, codes: list[str]
) -> None:
    """Refuse a second result for the input of another fixture, unless it means something else."""
    files = read_package(package)
    family = "claim-ceiling-procedure.more"
    twin = f"{family}.twin"
    fixture = {**json.loads(files[ONE_FILE]), "fixture_id": twin, "family_id": family}
    fixture["expected"]["document"]["ground"] = "withdrawn_active"
    manifest = json.loads(files["MANIFEST.json"])
    one = next(one for one in manifest["fixtures"] if one["fixture_id"] == ONE)
    assert manifest["families"][0]["input_profile"] == "claim-ceiling-input.v1"
    manifest["families"].append(
        {**manifest["families"][0], "family_id": family, "input_profile": profile}
    )
    path = f"fixtures/{twin}.json"
    indexed = {"fixture_id": twin, "family_id": family, "location": path}
    digest = canonical(fixture["expected"])
    manifest["fixtures"].append({**one, **indexed, "expected_sha256": digest})
    changed = {path: json.dumps(fixture).encode(), "MANIFEST.json": json.dumps(manifest).encode()}
    issues = check_files(renewed({**files, **changed}))
    assert [issue.code for issue in issues] == codes
    assert {issue.path for issue in issues} <= {ONE, twin}


def test_the_report_names_the_place_inside_a_file(package: Path, tmp_path: Path) -> None:
    """Report every reason with its file and, where there is one, the member that is wrong."""
    damage = edited("MANIFEST.json", lambda data: data.update(version="0.3"))
    folder = stored(tmp_path / "damaged", {**damage(read_package(package)), "more.txt": b""})
    code, report = run("check", str(folder))
    assert (code, report["status"]) == (2, "refused")
    assert report["reasons"] == [
        {
            "path": "MANIFEST.json",
            "code": "invalid_value",
            "detail": "manifest.version has an invalid form",
        },
        {"path": "more.txt", "code": "digest_list_differs"},
    ]


def stored(folder: Path, files: Files) -> Path:
    """Write files into a new folder and return it."""
    for name, data in files.items():
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        (folder / name).write_bytes(data)
    return folder


def test_nothing_is_written_beside_other_files(tmp_path: Path) -> None:
    """Refuse a folder that holds anything, so that no delivered package changes."""
    (tmp_path / "kept").write_text("kept")
    code, report = run("write", str(tmp_path), AT)
    assert (code, report["reasons"]) == (2, [{"path": "FOLDER", "code": "folder_not_empty"}])
    assert [path.name for path in tmp_path.iterdir()] == ["kept"]


@pytest.mark.parametrize("at", ["2026-12-27", "2026-02-30T00:00:00Z", "2026-12-27T09:00:00+01:00"])
def test_the_time_has_one_form(tmp_path: Path, at: str) -> None:
    """Refuse another form of time and a day that is none, and write nothing."""
    code, report = run("write", str(tmp_path / "new"), at)
    assert (code, report["reasons"]) == (2, [{"path": "AT", "code": "not_a_utc_time"}])
    assert not (tmp_path / "new").exists()


def test_a_folder_that_cannot_be_made_is_unavailable(tmp_path: Path) -> None:
    """Answer with the code of an unavailable file when the place does not exist."""
    code, report = run("write", str(tmp_path / "absent" / "new"), AT)
    assert (code, report["status"]) == (3, "unavailable")
    assert report["reasons"] == [{"path": "FOLDER", "code": "folder_unavailable"}]


@pytest.mark.parametrize("name", ["MANIFEST.json", "SHA256SUMS", "README.md"])
def test_a_package_needs_its_three_fixed_files(package: Path, tmp_path: Path, name: str) -> None:
    """Name the file that is missing; without it nothing can be checked."""
    files = {path: data for path, data in read_package(package).items() if path != name}
    code, report = run("check", str(stored(tmp_path, files)))
    assert (code, report["reasons"]) == (3, [{"path": name, "code": "file_missing"}])


def test_a_link_and_a_file_that_is_too_long_are_refused(tmp_path: Path) -> None:
    """Read neither another file through a link nor more than the longest file."""
    (tmp_path / "MANIFEST.json").symlink_to(ROOT / "README.md")
    code, report = run("check", str(tmp_path))
    assert (code, report["reasons"]) == (2, [{"path": "MANIFEST.json", "code": "link_refused"}])
    (tmp_path / "MANIFEST.json").unlink()
    with (tmp_path / "long").open("wb") as stream:
        stream.truncate(MAX_FILE_BYTES)
    assert run("check", str(tmp_path))[1]["reasons"][0]["code"] == "file_missing"
    with (tmp_path / "long").open("ab") as stream:
        stream.write(b"1")
    code, report = run("check", str(tmp_path))
    assert (code, report["reasons"]) == (2, [{"path": "long", "code": "file_too_large"}])


def test_a_file_that_cannot_be_read_is_unavailable(package: Path, tmp_path: Path) -> None:
    """Answer with the code of an unavailable file when the reader may not open one."""
    folder = stored(tmp_path, read_package(package))
    (folder / "README.md").chmod(0)
    code, report = run("check", str(folder))
    assert (code, report["reasons"]) == (3, [{"path": "FOLDER", "code": "folder_unavailable"}])


@pytest.mark.parametrize(
    "arguments", [(), ("write",), ("write", "folder"), ("check",), ("check", "folder", "more")]
)
def test_an_invalid_invocation_is_reported(arguments: tuple[str, ...]) -> None:
    """Report arguments that are missing or too many, without repeating them."""
    assert run(*arguments) == (4, {"status": "invalid", "reasons": ["invalid_arguments"]})


def test_a_closed_output_ends_with_the_code_of_an_unavailable_file(package: Path) -> None:
    """Return 3 and no traceback when nobody can read the report."""
    closed = io.StringIO()
    closed.close()
    assert main(["check", str(package)], output=closed) == 3
    full = Path("/dev/full").open("w", encoding="utf-8")
    assert main(["check", str(package)], output=full) == 3
    with pytest.raises(OSError, match="No space left"):
        full.close()


def test_the_command_runs_as_a_process(package: Path) -> None:
    """Run the documented call under coverage, and once with an output that takes nothing."""
    script = [str(ROOT / "tools/conformance_package.py"), "check", str(package)]
    measured = ["-m", "coverage", "run", "--branch", "--parallel-mode", "--source=tools"]
    page = (ROOT / "docs/validation-tooling.md").read_text(encoding="utf-8")
    assert "`PYTHONPATH=src python tools/conformance_package.py check FOLDER`" in page
    environment = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "PYTHONPATH": "src"}
    ended = subprocess.run(
        [sys.executable, *measured, *script],
        cwd=ROOT,
        env=environment,
        capture_output=True,
        timeout=300,
        check=False,
    )
    assert (ended.returncode, ended.stderr) == (0, b"")
    assert json.loads(ended.stdout)["status"] == "passed"
    with Path("/dev/full").open("wb") as full:
        refused = subprocess.run(
            [sys.executable, *script],
            cwd=ROOT,
            env=environment,
            stdout=full,
            timeout=300,
            check=False,
        )
    assert refused.returncode == 3
