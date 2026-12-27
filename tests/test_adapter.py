# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-ADMISSION — tests of the interface to an experiment
"""Run a small real experiment and its faulty variants, and read and write their documents."""

from __future__ import annotations

import io
import json
import shutil
from collections.abc import Callable
from dataclasses import asdict, replace
from pathlib import Path
from typing import Any

import pytest
from typeguard import suppress_type_checks

import line_counts
from adapter_documents import BROKEN, OTHERS, SOUND
from line_counts import DECLARATION, LineCounts, written
from probantia_admission import submission
from probantia_admission.adapter import (
    Adapter,
    AdapterFault,
    Bundle,
    Comparison,
    Declaration,
    Examination,
    Inspection,
    Outcome,
    PlannedUnit,
    UnitState,
    answer_bytes,
    bundle_at,
    check_adapter,
    cohort,
    examine_adapter,
    parse_answer,
)
from probantia_admission.payload import RecordError
from record_documents import Change, changed, digest, encode
from submission_documents import FILES, of_bytes, stated

CLASSES: dict[str, Any] = {
    "declaration": Declaration,
    "inspection": Inspection,
    "outcome": Outcome,
    "comparison": Comparison,
}
MAX_BYTES = 16 * 1024 * 1024


def full(place: Path) -> Path:
    """Write a bundle with a warm-up, two scored texts and one that is missing."""
    return written(place, forecasts="a-1,3\na-2,5\n", warm_up=1, a_1=3, a_2=4)


def unforecast(place: Path) -> Path:
    """Write a bundle that is refused, whose first text is longer than the other bundle's."""
    return written(place, forecasts=None, warm_up=3, a_1=3)


def places(faults: tuple[AdapterFault, ...]) -> set[tuple[str, str]]:
    """Return what is wrong where."""
    return {(fault.code, fault.where) for fault in faults}


# The documents.


def test_a_declaration_says_what_its_document_says() -> None:
    """Read every member into the field of its name, in the order received."""
    assert parse_answer(encode(SOUND["declaration"]), Declaration) == Declaration(
        name="line counts",
        freeze_sha256s=(digest("first freeze"), digest("protocol")),
        units=(PlannedUnit("warm-up", None), PlannedUnit("a-1", "specimen a")),
        refusal_grounds=("no_forecasts", "no_texts"),
        outcome_words=("supported", "not_supported"),
        decided_by="experiment",
        scorer_sha256=digest("scorer"),
        schema_id="probantia_admission.adapter_protocol.v1",
    )


def test_an_answer_says_what_its_document_says() -> None:
    """Read the inspection, the outcome and the comparison."""
    assert parse_answer(encode(SOUND["inspection"]), Inspection) == Inspection(
        ground=None,
        units=(
            UnitState("warm-up", "excluded", "It warms the counter up."),
            UnitState("a-1", "scored", None),
            UnitState("a-2", "abstained", "No forecast was given."),
            UnitState("a-3", "missing", "There is no text."),
        ),
    )
    assert parse_answer(encode(SOUND["outcome"]), Outcome) == Outcome("supported", 1, "domain")
    assert parse_answer(encode(SOUND["comparison"]), Comparison) == Comparison(
        result="differs",
        deciding=("a-1 has another number of lines.", "a-2 has no text."),
        reported=("The texts were written on different days.",),
    )


@pytest.mark.parametrize(("kind", "changes"), [*((kind, {}) for kind in SOUND), *OTHERS])
def test_a_sound_document_is_written_again_as_it_was(kind: str, changes: dict[str, Any]) -> None:
    """Read a document in any layout and write its canonical bytes."""
    document = {**SOUND[kind], **changes}
    answer = parse_answer(json.dumps(document, indent=1).encode("utf-8"), CLASSES[kind])
    assert answer_bytes(answer) == encode(document)


@pytest.mark.parametrize(
    ("kind", "change", "code", "where"),
    [row[1:] for row in BROKEN],
    ids=[row[0] for row in BROKEN],
)
def test_a_broken_document_is_refused_at_its_place(
    kind: str, change: Change, code: str, where: str
) -> None:
    """Name the rule and the place."""
    with pytest.raises(RecordError) as error:
        parse_answer(encode(changed(SOUND[kind], change)), CLASSES[kind])
    place = error.value.detail.split(" ")[0]
    assert (error.value.code, place) == (code, kind + where if where != kind else kind)


@pytest.mark.parametrize("kind", SOUND)
def test_a_document_of_another_kind_is_refused(kind: str) -> None:
    """Refuse every other kind, so that no answer is taken for another."""
    for other in SOUND.keys() - {kind}:
        with pytest.raises(RecordError, match=f"^invalid_value: {other}.document_kind"):
            parse_answer(encode(SOUND[kind]), CLASSES[other])


def test_the_reader_keeps_the_bounds_of_strict_json() -> None:
    """Take 16 MiB and not one byte more, one occurrence of a member, 64 levels and no float."""
    data = encode(SOUND["outcome"])
    longest = data + b" " * (MAX_BYTES - len(data))
    assert parse_answer(longest, Outcome) == parse_answer(data, Outcome)
    nested = b'{"schema_id":' + b"[" * 64 + b"]" * 64 + b"}"
    for refused, code in (
        (longest + b" ", "document_too_large"),
        (data[:-1] + b',"word":"supported"}', "duplicate_key"),
        (nested, "nesting_too_deep"),
        (data.replace(b":1,", b":1.0,"), "float_not_allowed"),
        (b"\xef\xbb\xbf" + data, "byte_order_mark"),
    ):
        with pytest.raises(RecordError) as error:
            parse_answer(refused, Outcome)
        assert error.value.code == code


def test_an_instance_made_by_hand_is_checked_when_it_is_written() -> None:
    """Refuse to write what no reader accepts."""
    listed: Any = ["supported"]
    sound = parse_answer(encode(SOUND["inspection"]), Inspection)
    for answer, code in (
        (replace(DECLARATION, schema_id="example.v1"), "wrong_schema"),
        (replace(DECLARATION, outcome_words=listed), "wrong_type"),
        (
            replace(DECLARATION, units=(PlannedUnit("a", None), PlannedUnit("a", "b"))),
            "duplicate_occurrence",
        ),
        (replace(sound, units=()), "field_state_mismatch"),
        (Outcome("\ud800", 0, "domain"), "invalid_unicode"),
        (Outcome("supported", 2**53, "domain"), "integer_out_of_range"),
        (Outcome("w" * MAX_BYTES, 0, "domain"), "document_too_large"),
    ):
        with pytest.raises(RecordError) as error, suppress_type_checks():
            answer_bytes(answer)
        assert error.value.code == code


# The counts.


def roster(*scored: str) -> Inspection:
    """Return the inspection of twelve units: a warm-up and eleven of which some are scored."""
    named = [f"unit-{at}" for at in range(1, 12)]
    states = [
        UnitState(name, "scored", None)
        if name in scored
        else UnitState(name, "excluded", "The protocol leaves it out.")
        for name in named
    ]
    warm_up = UnitState("warm-up", "excluded", "It warms the instrument up.")
    return Inspection(ground=None, units=(warm_up, *states))


def decided(folder: Path, inspection: Inspection, *, openings: int) -> dict[str, Any]:
    """Submit the counts of an inspection, whose document is their record, and return the report."""
    record = answer_bytes(inspection)
    counts = cohort(inspection, scored_zero=1, record_sha256=of_bytes(record))
    document = stated(
        artifacts__4__sha256=counts.record_sha256,
        cohort=asdict(counts),
        procedure__openings__sealed_until_after_registration=openings,
    )
    files = {**FILES, "counts.csv": record, "submission.json": encode(document)}
    for name, data in files.items():
        (folder / name).write_bytes(data)
    printed = io.StringIO()
    path = str(folder / "submission.json")
    submission.main(["decide", path, "2026-12-27T09:00:00Z"], output=printed)
    report: dict[str, Any] = json.loads(printed.getvalue())
    return report


def test_the_counts_of_a_roster_pass_the_gate(tmp_path: Path) -> None:
    """Admit twelve units of which the protocol leaves nine out, the warm-up among them."""
    inspection = roster("unit-2", "unit-5", "unit-9")
    counts = cohort(inspection, scored_zero=1, record_sha256=digest("counts"))
    assert asdict(counts) == {
        "record_sha256": digest("counts"),
        "enrolled": 12,
        "observed": 12,
        "missing_acquisition": 0,
        "candidate_abstained": 0,
        "excluded_by_protocol": 9,
        "scored_zero": 1,
        "paired": 3,
        "without_reason": 0,
    }
    report = decided(tmp_path, inspection, openings=3)
    assert (report["admission_status"], report["refusals"]) == ("admitted", [])


def test_an_excluded_unit_that_is_called_scored_does_not_pass(tmp_path: Path) -> None:
    """Refuse the same roster when it calls a unit scored whose outcome was not opened for that."""
    inspection = roster("unit-2", "unit-5", "unit-9", "unit-10")
    report = decided(tmp_path, inspection, openings=3)
    assert report["admission_status"] == "refused"
    assert [one["ground"] for one in report["refusals"]] == ["cohort_accounting_mismatch"]


def test_every_state_has_its_own_count() -> None:
    """Count a missing unit as not observed and the other states as observed."""
    inspection = parse_answer(encode(SOUND["inspection"]), Inspection)
    more = replace(
        inspection,
        units=(
            *inspection.units,
            *(UnitState(f"s-{at}", "scored", None) for at in range(4)),
            *(UnitState(f"m-{at}", "missing", "It is lost.") for at in range(2)),
            UnitState("abstained", "abstained", "No forecast was given."),
        ),
    )
    counts = cohort(more, scored_zero=0, record_sha256=digest("counts"))
    assert (counts.enrolled, counts.observed, counts.missing_acquisition) == (11, 8, 3)
    assert (counts.candidate_abstained, counts.excluded_by_protocol, counts.paired) == (2, 1, 5)


def test_nothing_is_counted_that_was_not_inspected() -> None:
    """Refuse a refused bundle, an inspection without its form and a negative number of zeros."""
    sound = roster("unit-1")
    refused = Inspection("no_forecasts", ())
    nameless = Inspection(None, (UnitState("a", "missing", None),))
    for inspection, zeros, code in (
        (refused, 0, "field_state_mismatch"),
        (nameless, 0, "field_state_mismatch"),
        (sound, -1, "invalid_value"),
    ):
        with pytest.raises(RecordError) as error:
            cohort(inspection, scored_zero=zeros, record_sha256=digest("counts"))
        assert error.value.code == code
    with pytest.raises(RecordError, match="a refused bundle has nothing to count"):
        cohort(refused, scored_zero=0, record_sha256=digest("counts"))


# The bundles.


def test_a_bundle_is_the_list_of_its_files(tmp_path: Path) -> None:
    """Name the files in every folder in one order, and no folder."""
    place = written(tmp_path / "bundle", forecasts="", b=1, a=1)
    (place / "empty").mkdir()
    (place / "texts-of-another-day").write_bytes(b"")
    files = ("forecasts.csv", "texts-of-another-day", "texts/a.txt", "texts/b.txt")
    assert bundle_at(place) == Bundle(folder=place, files=files)


def test_a_bundle_holds_only_files(tmp_path: Path) -> None:
    """Refuse links to files, to folders and to nothing, and take no missing folder for an empty one."""
    place = full(tmp_path / "bundle")
    for target in (place / "forecasts.csv", place / "texts", place / "nothing"):
        link = place / "texts" / "link"
        link.symlink_to(target)
        for ask in (bundle_at, lambda folder: check_adapter(LineCounts, [folder])):
            with pytest.raises(RecordError, match="^not_regular_file: the bundle holds more"):
                ask(place)
        link.unlink()
    for path in (tmp_path / "nothing", place / "forecasts.csv"):
        with pytest.raises(OSError):
            bundle_at(path)


# The check.


@pytest.mark.parametrize("adapter", [LineCounts, line_counts.InItsOwnProcess])
def test_an_adapter_without_a_fault_has_none(
    tmp_path: Path, adapter: Callable[[], Adapter]
) -> None:
    """Ask about an accepted and a refused bundle, in this process and in others."""
    folders = [full(tmp_path / "full"), unforecast(tmp_path / "unforecast")]
    assert check_adapter(adapter, folders) == ()


def test_a_process_of_its_own_gives_the_same_documents(tmp_path: Path) -> None:
    """Compare what the other process says with the documents that this one writes."""
    place, refused = full(tmp_path / "full"), unforecast(tmp_path / "unforecast")
    here, there = LineCounts(), line_counts.InItsOwnProcess()
    bundle = bundle_at(place)
    assert parse_answer(line_counts.answered("declaration"), Declaration) == there.declaration
    assert there.outcome(bundle) == here.outcome(bundle)
    assert line_counts.answered("inspect", str(place)) == answer_bytes(there.inspect(bundle))
    assert line_counts.answered("outcome", str(refused)) == b""


def test_the_experiment_answers_what_its_files_hold(tmp_path: Path) -> None:
    """Show that the sound adapter has something to say, so that its silence would be a fault."""
    first, second = (bundle_at(full(tmp_path / name)) for name in ("one", "two"))
    experiment = LineCounts()
    states = [(one.unit, one.state) for one in experiment.inspect(first).units]
    assert states == [
        ("warm-up", "excluded"),
        ("a-1", "scored"),
        ("a-2", "scored"),
        ("b-1", "missing"),
    ]
    assert experiment.outcome(first) == Outcome("supported", 1, "experiment")
    assert experiment.compare(first, second).result == "agrees"
    (second.folder / "texts" / "a-1.txt").write_text("line\n" * 9, encoding="utf-8")
    assert experiment.outcome(second) == Outcome("not_supported", 0, "experiment")
    assert experiment.compare(first, second) == Comparison("differs", ("a-1 differs.",), ())
    (second.folder / "texts" / "b-1.txt").write_text("line\n", encoding="utf-8")
    (*_, last) = experiment.inspect(bundle_at(second.folder)).units
    assert last == UnitState("b-1", "abstained", "There is no forecast.")


#: Every fault by the variant that has it: the bundles, and everything that the check must find.
ALONE, BOTH = (full,), (full, unforecast)
FAULTS: list[tuple[str, tuple[Callable[[Path], Path], ...], set[tuple[str, str]]]] = [
    ("NamesItsFolder", ALONE, {("answer_changed", "inspect(0)")}),
    ("KeepsNotes", ALONE, {("bundle_changed", "folder(0)")}),
    (
        "KeepsNotes",
        (unforecast, full),
        {("bundle_changed", "folder(0)"), ("bundle_changed", "folder(1)")},
    ),
    ("RewritesForecasts", ALONE, {("bundle_changed", "folder(0)")}),
    ("LeavesAFolder", ALONE, {("bundle_changed", "folder(0)")}),
    ("LocksTheForecasts", ALONE, {("bundle_changed", "folder(0)")}),
    ("SkipsMissing", BOTH, {("units_differ", "inspect(0)")}),
    ("SortsByState", ALONE, {("units_differ", "inspect(0)")}),
    ("CountsTheWarmUpTwice", ALONE, {("malformed_answer", "inspect(0)")}),
    ("InventsAGround", BOTH, {("undeclared_word", "inspect(1)")}),
    ("InventsAWord", BOTH, {("undeclared_word", "outcome(0)")}),
    ("NamesAnotherDecider", BOTH, {("undeclared_word", "outcome(0)")}),
    ("AlwaysDecides", BOTH, {("outcome_state_mismatch", "outcome(1)")}),
    ("NeverDecides", BOTH, {("outcome_state_mismatch", "outcome(0)")}),
    ("ComparesPlaces", ALONE, {("same_bundle_differs", "compare(0, 0)")}),
    (
        "ComparesPlaces",
        BOTH,
        {("same_bundle_differs", "compare(0, 0)"), ("same_bundle_differs", "compare(1, 1)")},
    ),
    ("NeedsForecasts", ALONE, set()),
    ("NeedsForecasts", BOTH, {("raised", "inspect(1)")}),
    ("EndsTheProgram", BOTH, {("raised", "outcome(0)"), ("raised", "outcome(1)")}),
    ("SaysAccepted", ALONE, {("malformed_answer", "inspect(0)")}),
    ("HandsOverAnotherDocument", ALONE, {("malformed_answer", "inspect(0)")}),
    ("SaysNothing", ALONE, {("malformed_answer", "compare(0, 0)")}),
    ("DeclaresNoGround", ALONE, {("malformed_answer", "declaration")}),
    (
        "NeverStarts",
        ALONE,
        {("raised", at) for at in ("declaration", "inspect(0)", "outcome(0)", "compare(0, 0)")},
    ),
]


@pytest.mark.parametrize(
    ("variant", "bundles", "expected"),
    FAULTS,
    ids=[f"{variant}-{len(bundles)}" for variant, bundles, _ in FAULTS],
)
def test_every_fault_is_found_alone(
    tmp_path: Path,
    variant: str,
    bundles: tuple[Callable[[Path], Path], ...],
    expected: set[tuple[str, str]],
) -> None:
    """Find the one fault of each variant and no other, and name each only once."""
    folders = [write(tmp_path / str(at)) for at, write in enumerate(bundles)]
    faults = check_adapter(getattr(line_counts, variant), folders)
    assert places(faults) == expected
    assert len(faults) == len(expected)


def test_an_answer_that_depends_on_the_order_shows_with_two_bundles(tmp_path: Path) -> None:
    """Find a calibration by the first text of all, which one bundle alone cannot show."""
    folders = [
        full(tmp_path / "one"),
        written(tmp_path / "two", forecasts="a-1,3\n", warm_up=3, a_1=3),
    ]
    assert check_adapter(line_counts.Calibrates, folders[:1]) == ()
    found = places(check_adapter(line_counts.Calibrates, folders))
    assert found == {("answer_changed", "outcome(0)"), ("answer_changed", "outcome(1)")}


def test_a_state_that_outlives_one_round_shows(tmp_path: Path) -> None:
    """Ask one adapter in both rounds, when whoever checks it makes no new one."""
    folders = [full(tmp_path / "full")]
    once, renamed = line_counts.DeclaresOnce(), line_counts.RenamesItself()
    assert places(check_adapter(lambda: once, folders)) == {("raised", "declaration")}
    assert places(check_adapter(lambda: renamed, folders)) == {("answer_changed", "declaration")}


def test_more_zero_scores_than_scored_units_are_a_fault(tmp_path: Path) -> None:
    """Take as many zeros as scored units, here three of four, and not one more."""
    said = "a-1,3\na-2,4\nb-1,5\n"
    perfect = written(tmp_path / "perfect", forecasts=said, warm_up=1, a_1=3, a_2=4, b_1=5)
    assert check_adapter(LineCounts, [perfect]) == ()
    found = check_adapter(line_counts.CountsEveryZero, [full(tmp_path / "full"), perfect])
    assert places(found) == {("scored_zero_mismatch", "outcome(1)")}


def test_a_fault_names_the_rule_or_the_exception(tmp_path: Path) -> None:
    """Tell the reader of the report what to repair, without repeating what an exception says."""
    folders = [full(tmp_path / "full"), unforecast(tmp_path / "unforecast")]
    (raised,) = check_adapter(line_counts.NeedsForecasts, folders)
    assert raised == AdapterFault("raised", "inspect(1)", "FileNotFoundError")
    (first, _) = check_adapter(line_counts.EndsTheProgram, folders)
    assert first == AdapterFault("raised", "outcome(0)", "SystemExit")
    (malformed,) = check_adapter(line_counts.SaysAccepted, folders[:1])
    assert malformed.detail == "wrong_type: the answer is no Inspection"
    (mixed,) = check_adapter(line_counts.HandsOverAnotherDocument, folders[:1])
    assert mixed.detail == "invalid_value: inspection.document_kind is none of: inspection"
    (repeated,) = check_adapter(line_counts.CountsTheWarmUpTwice, folders[:1])
    assert repeated.detail.startswith("duplicate_member: inspection.units ")


def test_the_check_leaves_the_bundles_and_nothing_else(tmp_path: Path) -> None:
    """Give an adapter that writes only copies, and remove them."""
    place = full(tmp_path / "bundle")
    untouched = shutil.copytree(place, tmp_path / "untouched")
    adapter = line_counts.KeepsNotes()
    assert check_adapter(lambda: adapter, [place])
    assert len({*adapter.seen}) == 2
    assert not [folder for folder in adapter.seen if folder == place or folder.exists()]
    for name in bundle_at(untouched).files:
        assert (place / name).read_bytes() == (untouched / name).read_bytes()
    assert bundle_at(place).files == bundle_at(untouched).files


def test_a_check_without_a_bundle_checks_nothing() -> None:
    """Refuse to call an adapter sound that was asked nothing."""
    with pytest.raises(RecordError, match="^empty_set"):
        check_adapter(LineCounts, [])


# The answers that were checked.


def test_an_examination_holds_every_answer_with_the_files_that_it_is_about(tmp_path: Path) -> None:
    """Give the answers about each bundle and each pair, and the digest of every file that was read."""
    folders = [full(tmp_path / "full"), unforecast(tmp_path / "unforecast")]
    (folders[0] / "empty").mkdir()
    found = examine_adapter(line_counts.MeasuresTheDifference, folders)
    assert isinstance(found, Examination)
    experiment, bundles = line_counts.MeasuresTheDifference(), [*map(bundle_at, folders)]
    assert found.declaration == DECLARATION
    for bundle, examined in zip(bundles, found.bundles, strict=True):
        assert [(one.name, one.sha256) for one in examined.files] == [
            (name, of_bytes((bundle.folder / name).read_bytes())) for name in bundle.files
        ]
        assert examined.inspection == experiment.inspect(bundle)
        assert examined.outcome == experiment.outcome(bundle)
    assert found.comparisons == tuple(
        tuple(experiment.compare(first, second) for second in bundles) for first in bundles
    )
    assert found.comparisons[0][1].reported == ("The second has -2 more lines.",)


def test_there_is_no_answer_beside_a_fault(tmp_path: Path) -> None:
    """Return the faults alone, also when only the answer about another bundle has one."""
    folders = [full(tmp_path / "full"), unforecast(tmp_path / "unforecast")]
    found = examine_adapter(line_counts.NeedsForecasts, folders)
    assert found == (AdapterFault("raised", "inspect(1)", "FileNotFoundError"),)
