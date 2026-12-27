# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-ADMISSION — journeys of a reader, a peer system, an author, a submitter, a reviewer, a visitor and a contributor
"""Follow seven people from their first step to their last, with real commands, files, processes and HTTP.

A journey takes its commands from the page the person reads, so the page and the behaviour cannot drift apart. Every step
uses what the step before it left behind. Nothing comes from the network: files that the locked environment and the
checkout already hold take the place of the package index and of the tool downloads.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tomllib
from collections.abc import Iterator
from html.parser import HTMLParser
from pathlib import Path
from typing import Any
from urllib.parse import urljoin
from urllib.request import urlopen

import pytest

from project_environment import environment_executable
from record_documents import edge, encode, node
from submission_documents import FILES, REPAIRS, SOUND, grant, of_bytes, stated, write

ROOT = Path(__file__).resolve().parents[1]
ENVIRONMENT = ROOT / environment_executable("python").parents[1]
PROJECT = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
IDENTITY = {
    "GIT_AUTHOR_NAME": "Journey",
    "GIT_AUTHOR_EMAIL": "journey@example.invalid",
    "GIT_COMMITTER_NAME": "Journey",
    "GIT_COMMITTER_EMAIL": "journey@example.invalid",
    "GIT_CONFIG_GLOBAL": "/dev/null",
    "GIT_CONFIG_NOSYSTEM": "1",
}
#: What a second system runs: it knows the two documents and nothing of the package.
PEER = """
import json, sys
report, design = (json.load(open(name, encoding="utf-8")) for name in sys.argv[1:])
design["capabilities"] = [entry["capability_id"] for entry in design["capabilities"]]
pairs = {"repository": "repository_name", "public_remote": "public_remote", "lifecycle": "lifecycle",
         "evidence_maturity": "evidence_maturity", "capabilities": "capabilities", "claims": "claims",
         "qualified_owned_schema_ids": "qualified_owned_schema_ids",
         "planned_owned_schema_ids": "planned_owned_schema_ids"}
differing = sorted(name for name, source in pairs.items() if report[name] != design[source])
print(json.dumps(differing))
raise SystemExit(1 if differing else 0)
"""


def _run(
    command: list[str], cwd: Path, environment: dict[str, str], *, expected: int = 0
) -> subprocess.CompletedProcess[str]:
    """Run one step to its end and hold it to the exit code the person would see."""
    completed = subprocess.run(
        command, cwd=cwd, env=environment, capture_output=True, text=True, check=False, timeout=900
    )
    assert completed.returncode == expected, completed.stdout + completed.stderr
    return completed


def _checkout(directory: Path) -> Path:
    """Return a checkout of this version with a history of its own."""
    _run(
        ["/usr/bin/git", "checkout-index", "--all", f"--prefix={directory}/"],
        ROOT,
        dict(os.environ),
    )
    environment = {"PATH": "/usr/bin:/bin", "HOME": str(directory.parent), **IDENTITY}
    for arguments in (["init", "--quiet", "--initial-branch=main"], ["add", "--all"]):
        _run(["/usr/bin/git", *arguments], directory, environment)
    _run(
        ["/usr/bin/git", "commit", "--quiet", "--message", "chore: this version"],
        directory,
        environment,
    )
    return directory


def _printed_commands(page: str, heading: str) -> list[str]:
    """Return the lines of the first code block under one heading of a page."""
    section = (ROOT / page).read_text(encoding="utf-8").partition(f"\n## {heading}\n")[2]
    block = re.search(r"^```\w+\n(.*?)^```$", section, re.S | re.M)
    assert block is not None
    return block[1].splitlines()


@pytest.fixture(scope="module")
def installed(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, dict[str, str], str]:
    """Follow the installation of the tutorial; return the checkout, the user's variables and the printed report."""
    base = tmp_path_factory.mktemp("reader")
    checkout = _checkout(base / "checkout")
    own = base / "environment"
    _run(
        [str(ENVIRONMENT / "bin/python"), "-m", "venv", str(own)],
        base,
        {"PATH": "/usr/bin:/bin", "HOME": str(base)},
    )
    # The index would serve the build backend that pyproject.toml names; the locked environment holds the same files.
    packages = next((own / "lib").glob("python3.*/site-packages"))
    locked = next((ENVIRONMENT / "lib").glob("python3.*/site-packages"))
    shutil.copytree(locked / "poetry/core", packages / "poetry/core")
    for metadata in locked.glob("poetry_core-*.dist-info"):
        shutil.copytree(metadata, packages / metadata.name)
    variables = {
        "PATH": f"{own / 'bin'}:/usr/bin:/bin",
        "HOME": str(base),
        "TMPDIR": str(base),
        "PIP_NO_INDEX": "1",
        # pip reads this variable the other way round: 0 is what the option --no-build-isolation does.
        "PIP_NO_BUILD_ISOLATION": "0",
        "PIP_DISABLE_PIP_VERSION_CHECK": "1",
    }
    printed = ""
    for line in _printed_commands("docs/tutorials/first-report.md", "Install the package"):
        printed = _run(["/bin/bash", "-c", line], checkout, variables).stdout
    return checkout, variables, printed


def test_a_reader_installs_the_package_as_the_tutorial_says(
    installed: tuple[Path, dict[str, str], str],
) -> None:
    """Get this version's report from the printed commands, from an installation outside the checkout."""
    checkout, variables, printed = installed
    report = json.loads(printed)
    assert (report["status"], report["distribution"], report["version"]) == (
        "described",
        PROJECT["name"],
        PROJECT["version"],
    )
    command = shutil.which(PROJECT["name"], path=variables["PATH"])
    assert command is not None and not Path(command).is_relative_to(checkout)


def test_a_peer_system_checks_the_report_it_is_handed(
    installed: tuple[Path, dict[str, str], str], tmp_path: Path
) -> None:
    """Hand the report over as a file; the other side agrees, and it names the field that was changed on the way."""
    checkout, variables, _ = installed
    sender, receiver = tmp_path / "sender", tmp_path / "receiver"
    sender.mkdir()
    receiver.mkdir()
    _run(["/bin/bash", "-c", f"{PROJECT['name']} describe > report.json"], sender, variables)
    shutil.copyfile(sender / "report.json", receiver / "report.json")
    design = _run(
        ["/usr/bin/git", "show", "HEAD:repository-domain.json"], checkout, variables
    ).stdout
    (receiver / "design.json").write_text(design, encoding="utf-8")
    peer = [sys.executable, "-I", "-c", PEER, "report.json", "design.json"]
    assert json.loads(_run(peer, receiver, {}).stdout) == []
    report = json.loads((receiver / "report.json").read_bytes())
    report["planned_owned_schema_ids"].append("one.more/1")
    (receiver / "report.json").write_text(json.dumps(report), encoding="utf-8")
    assert json.loads(_run(peer, receiver, {}, expected=1).stdout) == ["planned_owned_schema_ids"]


def test_an_author_stores_a_record_that_a_peer_checks_by_its_digest(
    installed: tuple[Path, dict[str, str], str], tmp_path: Path
) -> None:
    """Write a hypothesis by hand, store its one form, join it to a frame, and notice a change on the way."""
    _, variables, _ = installed

    def record(*arguments: str, expected: int = 0) -> dict[str, Any]:
        line = [str(shutil.which(PROJECT["name"], path=variables["PATH"])), "record", *arguments]
        report: dict[str, Any] = json.loads(
            _run(line, tmp_path, variables, expected=expected).stdout
        )
        return report

    drafts = {"hypothesis": node("hypothesis"), "frame": node("protocol_frame")}
    identities = {}
    for name, draft in drafts.items():
        (tmp_path / f"{name}.draft").write_text(json.dumps(draft, indent=2), encoding="utf-8")
        assert record("verify", f"{name}.draft", expected=2)["code"] == "record_not_canonical"
        identities[name] = record("project", f"{name}.draft", f"{name}.json")["record_sha256"]
        stored = (tmp_path / f"{name}.json").read_bytes()
        assert identities[name] == hashlib.sha256(stored).hexdigest()
    joined = edge("frames", identities["hypothesis"], identities["frame"])
    (tmp_path / "edge.draft").write_text(json.dumps(joined), encoding="utf-8")
    record("project", "edge.draft", "edge.json")
    files = ("edge.json", "hypothesis.json", "frame.json")
    assert record("verify-edge", *files)["status"] == "verified"
    path = tmp_path / "hypothesis.json"
    path.write_bytes(path.read_bytes().replace(b"damped", b"driven"))
    assert record("verify", "hypothesis.json")["record_sha256"] != identities["hypothesis"]
    assert record("verify-edge", *files, expected=2)["code"] == "endpoint_digest_mismatch"


def test_a_submitter_is_refused_repairs_the_submission_and_is_admitted(
    installed: tuple[Path, dict[str, str], str], tmp_path: Path
) -> None:
    """Decide with the line of the README on real files: a grant is missing, then a result has changed."""
    _, variables, _ = installed
    [line] = _printed_commands("README.md", "Admission gates")
    for name, data in FILES.items():
        (tmp_path / name).write_bytes(data)

    def decided(expected: int, **changes: Any) -> dict[str, Any]:
        document = json.dumps({**SOUND, **changes}, indent=2)
        (tmp_path / "submission.json").write_text(document, encoding="utf-8")
        report: dict[str, Any] = json.loads(
            _run(["/bin/bash", "-c", line], tmp_path, variables, expected=expected).stdout
        )
        return report

    [refusal] = decided(5, grants=SOUND["grants"][:1])["refusals"]
    assert refusal["ground"] == "use_not_covered_by_rights"
    assert [one["name"] for one in refusal["affected"]] == ["trace"]
    admitted = decided(0)
    assert admitted["eligibility"]["ceiling"]["strength"] == "prospective_confirmed"
    scores = tmp_path / "scores.csv"
    scores.write_bytes(scores.read_bytes().replace(b"0.5", b"0.9"))
    assert decided(5)["refusals"][0]["ground"] == "custody_digest_mismatch"
    assert decided(5)["submission_sha256"] == admitted["submission_sha256"]


def test_a_submitter_keeps_the_refusal_and_its_repair(
    installed: tuple[Path, dict[str, str], str], tmp_path: Path
) -> None:
    """Refuse, repair, admit and deliver the refused submission again, each in a program of its own."""
    _, variables, _ = installed
    variables = {**variables, "COMMIT": "a" * 40}
    [line] = _printed_commands("README.md", "Receipts")
    verdict = b'{"verdict":"supported"}'
    artefact = {**SOUND["artifacts"][0], "name": "verdict", "sha256": of_bytes(verdict)}
    whole: dict[str, Any] = {
        "artifacts": [*SOUND["artifacts"], {**artefact, "file": "verdict.json"}],
        "grants": [*SOUND["grants"], "grant-verdict.json"],
    }
    files = {
        "verdict__json": verdict,
        "grant-verdict__json": encode(grant(of_bytes(verdict))),
        "policy__txt": b"The project owner approves each use.\n",
    }
    store = tmp_path / "store"
    store.mkdir()

    def delivered(expected: int, **changes: Any) -> tuple[dict[str, Any], dict[str, Any]]:
        write(tmp_path, stated(**{**whole, **changes}), **files)
        report = json.loads(
            _run(["/bin/bash", "-c", line], tmp_path, variables, expected=expected).stdout
        )
        receipt = store / f"{report['context_sha256']}.receipt.json"
        assert of_bytes(receipt.read_bytes()) == report["receipt_sha256"]
        return report, json.loads(receipt.read_bytes())["payload"]

    refused, refusal = delivered(5, grants=SOUND["grants"])
    before = store / refused["context_sha256"]
    shutil.copy(f"{before}.receipt.json", tmp_path / REPAIRS["refusal"])
    shutil.copy(f"{before}.judges.json", tmp_path / REPAIRS["refuses"])
    shutil.copy(tmp_path / "judged.json", tmp_path / REPAIRS["refused"])
    admitted, admission = delivered(0, repairs=REPAIRS)
    assert admitted["receipt_sha256"] != refused["receipt_sha256"]
    for receipt in (refusal, admission):
        assert of_bytes(verdict) in receipt["verified_digests"]
    kept = {path.name: path.read_bytes() for path in store.iterdir()}
    again, _ = delivered(5, grants=SOUND["grants"])
    assert again == {**refused, "status": "found"}
    assert {path.name: path.read_bytes() for path in store.iterdir()} == kept
    assert len([*store.glob("*.receipt.json")]) == 2
    [edge] = store.glob("*.repairs.json")
    ends = [f"store/{one['context_sha256']}.receipt.json" for one in (admitted, refused)]
    command = ["probantia-admission", "record", "verify-edge", f"store/{edge.name}", *ends]
    _run(["/usr/bin/env", *command], tmp_path, variables)
    for sidecar in store.glob("*.sha256"):
        _run(["/usr/bin/sha256sum", "--check", sidecar.name], store, variables)


def test_a_reviewer_gets_the_ceiling_that_the_readme_prints(
    installed: tuple[Path, dict[str, str], str], tmp_path: Path
) -> None:
    """Run the example of the README outside the checkout; its output is the line the page states."""
    _, variables, _ = installed
    program = _printed_commands("README.md", "Claim ceilings")
    (tmp_path / "example.py").write_text("\n".join(program), encoding="utf-8")
    python = str(shutil.which("python", path=variables["PATH"]))
    printed = _run([python, "example.py"], tmp_path, variables).stdout.splitlines()
    assert [f"# {line}" for line in printed] == [line for line in program if line.startswith("#")]
    assert printed


class _Page(HTMLParser):
    """The links of one page by the text a visitor reads, and where the page sends them on its own."""

    def __init__(self, text: str) -> None:
        super().__init__()
        self.links: dict[str, str] = {}
        self.forward: str | None = None
        self.words: list[str] = []
        self._open: str | None = None
        self.feed(text)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        """Remember an open link and a refresh of the page."""
        values = dict(attrs)
        if tag == "a" and values.get("href"):
            self._open = values["href"]
        if tag == "meta" and values.get("http-equiv") == "refresh":
            self.forward = str(values.get("content")).partition("url=")[2]

    def handle_endtag(self, tag: str) -> None:
        """Close the open link."""
        if tag == "a":
            self._open = None

    def handle_data(self, data: str) -> None:
        """Take the words of the page and the text of the open link."""
        words = " ".join(data.split())
        if words:
            self.words.append(words)
            if self._open is not None:
                self.links.setdefault(words, self._open)


@pytest.fixture
def public_address(tmp_path: Path) -> Iterator[str]:
    """Publish this version into a branch as the site workflow does, and serve the branch under its public path."""
    remote = tmp_path / "remote.git"
    checkout = _checkout(tmp_path / "checkout")
    git = {"PATH": "/usr/bin:/bin", "HOME": str(tmp_path), **IDENTITY}
    _run(["/usr/bin/git", "init", "--quiet", "--bare", str(remote)], tmp_path, git)
    _run(["/usr/bin/git", "remote", "add", "origin", str(remote)], checkout, git)
    _run(
        ["/usr/bin/make", "site", f"PROJECT_ENVIRONMENT={ENVIRONMENT}"],
        checkout,
        {**git, "LANG": "C.UTF-8"},
    )
    bundle = checkout / ".tool-cache/site-bundle/site.bundle"
    served = tmp_path / "host" / PROJECT["name"]
    _run(
        ["/usr/bin/git", "clone", "--quiet", "--branch", "gh-pages", str(bundle), str(served)],
        tmp_path,
        git,
    )
    server = subprocess.Popen(
        [
            sys.executable,
            "-I",
            "-u",
            "-m",
            "http.server",
            "--bind",
            "127.0.0.1",
            "--directory",
            str(served.parent),
            "0",
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        text=True,
    )
    try:
        assert server.stdout is not None
        port = re.search(r"port (\d+)", server.stdout.readline())
        assert port is not None
        yield f"http://127.0.0.1:{port[1]}/{PROJECT['name']}/"
    finally:
        server.terminate()
        server.communicate(timeout=300)


def test_a_visitor_reaches_every_page_from_the_public_address(public_address: str) -> None:
    """Open the public address, be sent to the newest version, and follow the navigation to the tutorial's reference."""

    def visit(address: str) -> tuple[str, _Page]:
        with urlopen(address, timeout=300) as answer:
            assert answer.status == 200
            return answer.url, _Page(answer.read().decode("utf-8"))

    address, page = visit(public_address)
    assert page.forward is not None
    address, page = visit(urljoin(address, page.forward))
    newest = address
    assert newest == public_address + "latest/"
    navigation = dict(page.links)
    for label in ("Tutorial", "describe reference"):
        address, page = visit(urljoin(address, page.links[label]))
    assert "DescriptorError" in " ".join(page.words)
    assert "store_record" in " ".join(
        visit(urljoin(newest, navigation["Record reference"]))[1].words
    )
    assert {"Architecture", "Contributing", "Reporting a concern"} <= set(navigation)
    for label, target in navigation.items():
        if "://" not in target:
            assert visit(urljoin(newest, target))[1].words, label
    with urlopen(public_address + "versions.json", timeout=300) as answer:
        versions: list[dict[str, Any]] = json.load(answer)
    assert [entry["version"] for entry in versions] == [PROJECT["version"].rpartition(".")[0]]


def test_a_contributor_is_stopped_by_two_faults_and_then_commits(tmp_path: Path) -> None:
    """Prepare a checkout as the guide says, commit a spelling and a subject fault, and commit once both are gone."""
    checkout = _checkout(tmp_path / "checkout")
    guide = " ".join((ROOT / "CONTRIBUTING.md").read_text(encoding="utf-8").split())
    install = re.search(r"commit-message hooks with \.venv/bin/(pre-commit install)\.", guide)
    assert install is not None and "Run make native-tools before hooks" in guide
    # The guide's own setting for one environment that serves several checkouts.
    assert "set PROJECT_ENVIRONMENT to that environment's path" in guide
    variables = {
        "PATH": f"{ENVIRONMENT / 'bin'}:/usr/bin:/bin",
        "HOME": str(tmp_path),
        "TMPDIR": str(tmp_path),
        "LANG": "C.UTF-8",
        "PROJECT_ENVIRONMENT": str(ENVIRONMENT),
        "PRE_COMMIT_HOME": str(tmp_path / "pre-commit"),
        **IDENTITY,
    }
    # The downloads the guide's command would fetch; it checks every one of them again.
    shutil.copytree(
        ROOT / ".tool-cache/native-downloads", checkout / ".tool-cache/native-downloads"
    )
    _run(["/usr/bin/make", "native-tools"], checkout, variables)
    _run([str(ENVIRONMENT / "bin" / install[1].split()[0]), "install"], checkout, variables)
    page = checkout / "docs/tutorials/first-report.md"
    text = page.read_text(encoding="utf-8")

    def commit(sentence: str, subject: str, expected: int) -> tuple[list[str], str]:
        """Record one change and return the names of the checks that refused it and everything printed."""
        page.write_text(f"{text}\n{sentence}\n", encoding="utf-8")
        _run(["/usr/bin/git", "add", "docs/tutorials/first-report.md"], checkout, variables)
        done = _run(
            ["/usr/bin/git", "commit", "--message", subject], checkout, variables, expected=expected
        )
        printed = done.stdout + done.stderr
        return re.findall(r"^(.+?)\.+Failed$", printed, re.MULTILINE), printed

    head = ["/usr/bin/git", "rev-list", "--count", "HEAD"]
    refused, printed = commit(
        "The color of the report does not matter.", "docs: name the format", 1
    )
    assert refused == ["Prose style"], printed
    assert "'colour', not 'color'" in printed
    refused, printed = commit("The report is one line of JSON.", "name the format", 1)
    assert refused == ["Conventional commit subject"], printed
    assert _run(head, checkout, variables).stdout == "1\n"
    refused, printed = commit("The report is one line of JSON.", "docs: name the format", 0)
    assert refused == [], printed
    assert _run(head, checkout, variables).stdout == "2\n"
