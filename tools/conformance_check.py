# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-ADMISSION — what a receiver checks in a conformance package
"""Check a package of the form ``conformance_package.v1`` as a receiver of it does.

The check names a wrong form, a name that breaks the naming rule, bytes that a digest does not match, an input or an
expected result with another digest than the index says, equal inputs with different results, and a fixture that is
private, missing or not indexed. It decides nothing about the results themselves. A package whose JSON holds a number
with a fraction is refused, because the reader of this repository knows none.
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Literal

from probantia_admission._record_form import Members, matching, once, utc_second
from probantia_admission._strict_json import (
    JsonValue,
    StrictJsonError,
    canonical_sha256,
    parse_strict,
)
from probantia_admission.payload import RecordError

SCHEMA = "conformance_package.v1"
#: The evidence-admission contract v1.0, whose section 3.3 states the gates, the base table and the caps.
CONTRACT_SHA256 = "a010c9be9f39ae74500da1467db7aa58107c861a160753f94c362f3cc8dcaf23"
MANIFEST, DIGESTS, README = "MANIFEST.json", "SHA256SUMS", "README.md"
MAX_FILE_BYTES = 8_388_608
MAX_NAME = 96

type Kind = Literal["json-document", "exit-code-and-json"]
type Publication = Literal["public", "private"]
_KINDS: tuple[Kind, ...] = ("json-document", "exit-code-and-json")
_PUBLICATIONS: tuple[Publication, ...] = ("public", "private")
_PACKAGE = re.compile(r"[a-z0-9-]{1,48}")
_FAMILY = re.compile(r"[a-z0-9-]+\.[a-z0-9-]+")
_FIXTURE = re.compile(r"[a-z0-9-]+\.[a-z0-9-]+\.[a-z0-9-]+")
_VERSION = re.compile(r"(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*)){2}")
_RUNTIME = re.compile(r"python|typescript|rust|domain-native:[a-z0-9-]+")
_WORD = re.compile(r"[a-z0-9][a-z0-9_.-]{0,63}")
_DIGEST_LINE = re.compile(r"([0-9a-f]{64})  (\S+)")


@dataclass(frozen=True, slots=True, order=True)
class Issue:
    """One thing that a receiver of the package refuses.

    Attributes
    ----------
    path : str
        The file of the package, or the identifier of the fixture.
    code : str
        The identifier of the reason.
    detail : str
        The place inside the file, when the reason belongs to one.
    """

    path: str
    code: str
    detail: str = ""


@dataclass(frozen=True, slots=True)
class _Indexed:
    """What the manifest says about one fixture."""

    fixture_id: str
    family_id: str
    publication: Publication
    location: str
    input_sha256: str
    expected_sha256: str
    kind: Kind


@dataclass(frozen=True, slots=True)
class _Manifest:
    """What the manifest says, as far as other files must agree with it."""

    package_id: str
    profiles: dict[str, str]
    fixtures: tuple[_Indexed, ...]
    files: dict[str, tuple[str, int]]


def _source(value: JsonValue, where: str) -> None:
    entry = Members(value, where)
    entry.text("path")
    entry.digest("sha256")
    entry.text("title")
    entry.close()


def _family(value: JsonValue, where: str) -> tuple[str, str]:
    entry = Members(value, where)
    family = entry.matching("family_id", _FAMILY), entry.text("input_profile")
    entry.text("title")
    entry.text("output_profile")
    entry.members("runtimes", lambda one, place: matching(one, place, _RUNTIME), minimum=1)
    entry.close()
    return family


def _indexed(value: JsonValue, where: str) -> _Indexed:
    entry = Members(value, where)
    indexed = _Indexed(
        fixture_id=entry.text("fixture_id"),
        family_id=entry.text("family_id"),
        publication=entry.choice("publication_class", _PUBLICATIONS),
        location=entry.text("location"),
        input_sha256=entry.digest("input_sha256"),
        expected_sha256=entry.digest("expected_sha256"),
        kind=entry.choice("expected_kind", _KINDS),
    )
    entry.close()
    return indexed


def _file(value: JsonValue, where: str) -> tuple[str, tuple[str, int]]:
    entry = Members(value, where)
    listed = entry.text("path"), (entry.digest("sha256"), entry.count("bytes", 0))
    entry.close()
    return listed


def _manifest(data: bytes) -> _Manifest:
    entry = Members(parse_strict(data, max_bytes=MAX_FILE_BYTES), "manifest")
    entry.choice("schema", (SCHEMA,))
    entry.matching("version", _VERSION)
    entry.text("owner_group")
    entry.choice("contract_sha256", (CONTRACT_SHA256,))
    entry.members("normative_sources", _source)
    entry.text("licence")
    entry.part("created_utc", utc_second)
    families = entry.members("families", _family, minimum=1)
    once((name for name, _ in families), "manifest.families.family_id")
    fixtures = entry.members("fixtures", _indexed, minimum=1)
    once((one.fixture_id for one in fixtures), "manifest.fixtures.fixture_id")
    files = entry.members("files", _file)
    once((path for path, _ in files), "manifest.files.path")
    manifest = _Manifest(
        entry.matching("package_id", _PACKAGE), dict(families), fixtures, dict(files)
    )
    entry.close()
    return manifest


def _digest_list(files: dict[str, bytes]) -> Iterator[Issue]:
    """Compare ``SHA256SUMS`` with the bytes of every other file."""
    stated: dict[str, str] = {}
    for number, line in enumerate(files[DIGESTS].decode("utf-8", "replace").splitlines(), 1):
        found = _DIGEST_LINE.fullmatch(line)
        if found is None or found[2] in stated:
            yield Issue(DIGESTS, "not_a_digest_of_a_new_file", f"line {number}")
        else:
            stated[found[2]] = found[1]
    for path in sorted({*stated, *files} - {DIGESTS}):
        if path not in files or stated.get(path) != hashlib.sha256(files[path]).hexdigest():
            yield Issue(path, "digest_list_differs")


def _file_list(manifest: _Manifest, files: dict[str, bytes]) -> Iterator[Issue]:
    """Compare the list of the manifest with the bytes of every file that it must name."""
    for path in sorted({*manifest.files, *files} - {MANIFEST, DIGESTS}):
        data = files.get(path)
        actual = None if data is None else (hashlib.sha256(data).hexdigest(), len(data))
        if manifest.files.get(path) != actual:
            yield Issue(path, "manifest_differs")


def _objects(files: dict[str, bytes]) -> Iterator[tuple[str, JsonValue] | Issue]:
    """Return every fixture of the package with its location."""
    for path, data in files.items():
        folder, _, name = path.partition("/")
        if folder not in ("fixtures", "tables") or not name.endswith(".json"):
            continue
        try:
            value = parse_strict(data, max_bytes=MAX_FILE_BYTES)
            if folder == "fixtures":
                yield path, value
                continue
            table = Members(value, "table")
            table.choice("table_id", (name.removesuffix(".json"),))
            rows = table.members("rows", lambda row, where: (_named(row, where), row), minimum=1)
            table.close()
        except (RecordError, StrictJsonError) as error:
            yield Issue(path, error.code, error.detail)
        else:
            yield from ((f"{path}#{fixture_id}", row) for fixture_id, row in rows)


def _named(value: JsonValue, where: str) -> str:
    return Members(value, where).text("fixture_id")


def _result(value: JsonValue, where: str, kind: Kind) -> None:
    """Read an expected result; one with an exit code carries a class of error and no free text."""
    entry = Members(value, where)
    entry.choice("kind", (kind,))
    entry.take("document")
    if kind == "exit-code-and-json":
        entry.count("exit_code", 0)
        entry.maybe("stderr_class", lambda name: entry.matching(name, _WORD))
    entry.close()


def _fixture(indexed: _Indexed, value: JsonValue) -> Iterator[Issue]:
    """Compare one fixture with what the index says about it."""
    entry = Members(value, "fixture")
    entry.choice("fixture_id", (indexed.fixture_id,))
    entry.choice("family_id", (indexed.family_id,))
    entry.choice("publication_class", (indexed.publication,))
    entry.text("input_profile")
    for name, sha256 in (("input", indexed.input_sha256), ("expected", indexed.expected_sha256)):
        part, where = entry.take(name)
        if canonical_sha256(part) != sha256:
            yield Issue(indexed.fixture_id, f"{name}_digest_differs")
        if name == "expected":
            _result(part, where, indexed.kind)
    if isinstance(value, dict) and "description" in value:
        entry.text("description")
    entry.close()


def _names(manifest: _Manifest, indexed: _Indexed) -> Iterator[Issue]:
    """Hold the name of a fixture against the naming rule and its family."""
    name, family = indexed.fixture_id, indexed.family_id
    if _FIXTURE.fullmatch(name) is None or len(name) > MAX_NAME:
        yield Issue(name, "name_breaks_the_rule")
    if not (name.startswith(f"{family}.") and family.startswith(f"{manifest.package_id}.")):
        yield Issue(name, "name_of_another_family")
    if indexed.publication == "private":
        yield Issue(name, "fixture_private")


def _fixtures(manifest: _Manifest, files: dict[str, bytes]) -> Iterator[Issue]:
    located: dict[str, JsonValue] = {}
    for found in _objects(files):
        if isinstance(found, Issue):
            yield found
        elif found[0] in located:
            yield Issue(found[0], "fixture_stated_twice")
        else:
            located[found[0]] = found[1]
    results: dict[tuple[str, str], str] = {}
    for indexed in manifest.fixtures:
        yield from _names(manifest, indexed)
        profile = manifest.profiles.get(indexed.family_id)
        if profile is None:
            yield Issue(indexed.fixture_id, "family_not_declared")
        elif indexed.location not in located:
            yield Issue(indexed.fixture_id, "location_not_found")
        else:
            try:
                yield from _fixture(indexed, located[indexed.location])
            except RecordError as error:
                yield Issue(indexed.fixture_id, error.code, error.detail)
            known = results.setdefault((profile, indexed.input_sha256), indexed.expected_sha256)
            if known != indexed.expected_sha256:
                yield Issue(indexed.fixture_id, "equal_input_with_another_result")
    for location in sorted({*located} - {one.location for one in manifest.fixtures}):
        yield Issue(location, "fixture_not_indexed")


def check_files(files: dict[str, bytes]) -> tuple[Issue, ...]:
    """Return everything that a receiver of the package refuses.

    Parameters
    ----------
    files : dict
        The bytes of every file by its path; ``MANIFEST.json`` and ``SHA256SUMS`` are among them.

    Returns
    -------
    tuple of Issue
        The reasons, in ascending order; empty for a package that a receiver can take.
    """
    issues = [*_digest_list(files)]
    try:
        manifest = _manifest(files[MANIFEST])
    except (RecordError, StrictJsonError) as error:
        issues.append(Issue(MANIFEST, error.code, error.detail))
    else:
        issues += [*_file_list(manifest, files), *_fixtures(manifest, files)]
    return tuple(sorted(issues))
