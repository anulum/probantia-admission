# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-ADMISSION — a small experiment for tests, and variants of it with one fault each
"""Count the lines of real text files, compare them with forecasts, and answer as an adapter.

A bundle holds ``forecasts.csv`` with a row ``unit,lines`` per forecast and the text of each unit in
``texts``. The protocol plans a text that warms the counter up and three that are scored. A forecast
is good when it misses the number of lines by at most one.

:func:`answered` gives the document of one answer, so that the experiment can also be asked in a
process of its own.
"""

from __future__ import annotations

import os
import subprocess
import sys
from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path
from typing import Any

import probantia_admission
from probantia_admission.adapter import (
    Bundle,
    Comparison,
    Declaration,
    Inspection,
    Outcome,
    PlannedUnit,
    UnitState,
    answer_bytes,
    bundle_at,
    parse_answer,
)

FORECASTS = "forecasts.csv"
DECLARATION = Declaration(
    name="line counts",
    freeze_sha256s=("1" * 64, "2" * 64),
    units=(
        PlannedUnit("warm-up", None),
        PlannedUnit("a-1", "specimen a"),
        PlannedUnit("a-2", "specimen a"),
        PlannedUnit("b-1", "specimen b"),
    ),
    refusal_grounds=("no_forecasts",),
    outcome_words=("supported", "not_supported"),
    decided_by="experiment",
    scorer_sha256="3" * 64,
)


def written(place: Path, *, forecasts: str | None, **texts: int) -> Path:
    """Write a bundle: the forecasts, and for each unit a text with a number of lines."""
    (place / "texts").mkdir(parents=True)
    if forecasts is not None:
        (place / FORECASTS).write_text(forecasts, encoding="utf-8")
    for unit, lines in texts.items():
        name = unit.replace("_", "-")
        (place / "texts" / f"{name}.txt").write_text("line\n" * lines, encoding="utf-8")
    return place


class LineCounts:
    """The adapter without a fault."""

    @property
    def declaration(self) -> Declaration:
        """Return the declaration of the experiment."""
        return DECLARATION

    def forecasts(self, bundle: Bundle) -> dict[str, int]:
        """Return the forecast of each unit that has one."""
        text = (bundle.folder / FORECASTS).read_text(encoding="utf-8")
        rows = (row.split(",") for row in text.splitlines())
        return {unit: int(lines) for unit, lines in rows}

    def lines(self, bundle: Bundle) -> dict[str, int]:
        """Return the number of lines of each planned text that is there."""
        return {
            unit.name: len((bundle.folder / name).read_text(encoding="utf-8").splitlines())
            for unit in DECLARATION.units
            if (name := f"texts/{unit.name}.txt") in bundle.files
        }

    def errors(self, bundle: Bundle) -> dict[str, int]:
        """Return by how much each scored forecast misses."""
        forecasts, lines = self.forecasts(bundle), self.lines(bundle)
        scored = (one.unit for one in self.states(bundle) if one.state == "scored")
        return {unit: abs(forecasts[unit] - lines[unit]) for unit in scored}

    def state(self, unit: str, bundle: Bundle) -> UnitState:
        """Say what became of one unit."""
        if unit not in self.lines(bundle):
            return UnitState(unit, "missing", "There is no text.")
        if unit == "warm-up":
            return UnitState(unit, "excluded", "The first text warms the counter up.")
        if unit not in self.forecasts(bundle):
            return UnitState(unit, "abstained", "There is no forecast.")
        return UnitState(unit, "scored", None)

    def states(self, bundle: Bundle) -> tuple[UnitState, ...]:
        """Say what became of every planned unit."""
        return tuple(self.state(unit.name, bundle) for unit in DECLARATION.units)

    def inspect(self, bundle: Bundle) -> Inspection:
        """Refuse a bundle without forecasts."""
        if FORECASTS not in bundle.files:
            return Inspection("no_forecasts", ())
        return Inspection(None, self.states(bundle))

    def outcome(self, bundle: Bundle) -> Outcome | None:
        """Support the forecasts when each of them is good."""
        if FORECASTS not in bundle.files:
            return None
        errors = [*self.errors(bundle).values()]
        word = "supported" if all(error <= 1 for error in errors) else "not_supported"
        return Outcome(word, errors.count(0), "experiment")

    def compare(self, first: Bundle, second: Bundle) -> Comparison:
        """Compare the numbers of lines, and only report another form of the forecasts."""
        if not {FORECASTS} <= {*first.files} & {*second.files}:
            return Comparison("undecided", ("One bundle has no forecasts.",), ())
        one, two = self.lines(first), self.lines(second)
        names = sorted({*one, *two})
        deciding = tuple(f"{name} differs." for name in names if one.get(name) != two.get(name))
        texts = [(bundle.folder / FORECASTS).read_bytes() for bundle in (first, second)]
        reported = () if texts[0] == texts[1] else ("The forecasts differ.",)
        return Comparison("differs" if deciding else "agrees", deciding, reported)


def answered(question: str, *folders: str) -> bytes:
    """Return the document of one answer, or nothing where there is none."""
    experiment, bundles = LineCounts(), [bundle_at(Path(folder)) for folder in folders]
    if question == "declaration":
        return answer_bytes(experiment.declaration)
    answer = getattr(experiment, question)(*bundles)
    return b"" if answer is None else answer_bytes(answer)


#: What the process of the experiment runs.
PROCESS = "import sys, line_counts as m; sys.stdout.buffer.write(m.answered(*sys.argv[1:]))"


class InItsOwnProcess(LineCounts):
    """The same experiment, asked through its documents in a process of its own."""

    def _asked(self, question: str, *bundles: Bundle) -> bytes:
        folders = [str(bundle.folder) for bundle in bundles]
        command = [sys.executable, "-c", PROCESS, question, *folders]
        places = (Path(probantia_admission.__file__).parents[1], Path(__file__).parent)
        variables = {**os.environ, "PYTHONPATH": os.pathsep.join(map(str, places))}
        return subprocess.run(
            command, env=variables, capture_output=True, check=True, timeout=600
        ).stdout

    @property
    def declaration(self) -> Declaration:
        """Ask for the declaration."""
        return parse_answer(self._asked("declaration"), Declaration)

    def inspect(self, bundle: Bundle) -> Inspection:
        """Ask for the inspection."""
        return parse_answer(self._asked("inspect", bundle), Inspection)

    def outcome(self, bundle: Bundle) -> Outcome | None:
        """Ask for the outcome; a refused bundle has none and gives no document."""
        document = self._asked("outcome", bundle)
        return parse_answer(document, Outcome) if document else None

    def compare(self, first: Bundle, second: Bundle) -> Comparison:
        """Ask for the comparison."""
        return parse_answer(self._asked("compare", first, second), Comparison)


class MeasuresTheDifference(LineCounts):
    """It has no fault, and what it reports of two bundles depends on which one comes first."""

    def compare(self, first: Bundle, second: Bundle) -> Comparison:
        """Report how many more lines the second bundle has."""
        more = sum(self.lines(second).values()) - sum(self.lines(first).values())
        reported = (f"The second has {more} more lines.",)
        return replace(super().compare(first, second), reported=reported)


class NamesItsFolder(LineCounts):
    """Its reasons name the folder, so a copy gets another answer."""

    def state(self, unit: str, bundle: Bundle) -> UnitState:
        """Name the place of a missing text."""
        found = super().state(unit, bundle)
        reason = f"There is no text in {bundle.folder}."
        return replace(found, reason=reason) if found.state == "missing" else found


class Calibrates(LineCounts):
    """The first text that it sees calibrates it, so the order of the questions matters."""

    offset: int | None = None

    def lines(self, bundle: Bundle) -> dict[str, int]:
        """Subtract what the first text of all had beyond one line."""
        found = super().lines(bundle)
        if self.offset is None:
            self.offset = found["warm-up"] - 1
        return {unit: lines - self.offset for unit, lines in found.items()}


class KeepsNotes(LineCounts):
    """It writes the numbers beside the texts, and remembers where it was."""

    def __init__(self) -> None:
        self.seen: list[Path] = []

    def inspect(self, bundle: Bundle) -> Inspection:
        """Leave a note in the bundle."""
        self.seen.append(bundle.folder)
        (bundle.folder / "notes.txt").write_text(str(self.lines(bundle)), encoding="utf-8")
        return super().inspect(bundle)


class RewritesForecasts(LineCounts):
    """It ends the forecasts with one more line feed, which changes no answer."""

    def inspect(self, bundle: Bundle) -> Inspection:
        """Normalise the file in its place."""
        found = super().inspect(bundle)
        path = bundle.folder / FORECASTS
        path.write_text(path.read_text(encoding="utf-8").strip() + "\n\n", encoding="utf-8")
        return found

    def forecasts(self, bundle: Bundle) -> dict[str, int]:
        """Read the forecasts without the empty line."""
        text = (bundle.folder / FORECASTS).read_text(encoding="utf-8").strip()
        return {row.split(",")[0]: int(row.split(",")[1]) for row in text.splitlines()}


class LeavesAFolder(LineCounts):
    """It leaves an empty folder in the bundle."""

    def inspect(self, bundle: Bundle) -> Inspection:
        """Make a folder for later."""
        (bundle.folder / "cache").mkdir(exist_ok=True)
        return super().inspect(bundle)


class LocksTheForecasts(LineCounts):
    """It takes the right to read away from the file that it has read last."""

    def compare(self, first: Bundle, second: Bundle) -> Comparison:
        """Lock the forecasts of the second bundle after the comparison."""
        for bundle in (first, second):
            (bundle.folder / FORECASTS).chmod(0o600)
        found = super().compare(first, second)
        (second.folder / FORECASTS).chmod(0)
        return found

    def forecasts(self, bundle: Bundle) -> dict[str, int]:
        """Unlock the forecasts first."""
        (bundle.folder / FORECASTS).chmod(0o600)
        return super().forecasts(bundle)


class SkipsMissing(LineCounts):
    """It says nothing about a text that is not there."""

    def states(self, bundle: Bundle) -> tuple[UnitState, ...]:
        """Leave the missing ones out."""
        return tuple(one for one in super().states(bundle) if one.state != "missing")


class SortsByState(LineCounts):
    """It names every unit once and in another order."""

    def states(self, bundle: Bundle) -> tuple[UnitState, ...]:
        """Put the scored units first."""
        return tuple(sorted(super().states(bundle), key=lambda one: one.state != "scored"))


class CountsTheWarmUpTwice(LineCounts):
    """It names one unit twice."""

    def states(self, bundle: Bundle) -> tuple[UnitState, ...]:
        """Say at the end again what became of the first unit."""
        found = super().states(bundle)
        return (*found, found[0])


class InventsAGround(LineCounts):
    """It refuses on a ground that it has not declared."""

    def inspect(self, bundle: Bundle) -> Inspection:
        """Give the ground another word."""
        found = super().inspect(bundle)
        return replace(found, ground="forecasts are missing") if found.ground else found


class InventsAWord(LineCounts):
    """It answers with a word that it has not declared."""

    def outcome(self, bundle: Bundle) -> Outcome | None:
        """Soften the word."""
        found = super().outcome(bundle)
        return replace(found, word="partly_supported") if found else None


class NamesAnotherDecider(LineCounts):
    """It says that the domain has decided, against its declaration."""

    def outcome(self, bundle: Bundle) -> Outcome | None:
        """Hand the responsibility on."""
        found = super().outcome(bundle)
        return replace(found, decided_by="domain") if found else None


class AlwaysDecides(LineCounts):
    """It has an outcome also for a bundle that it refuses."""

    def outcome(self, bundle: Bundle) -> Outcome | None:
        """Support nothing where there is nothing."""
        return super().outcome(bundle) or Outcome("not_supported", 0, "experiment")


class NeverDecides(LineCounts):
    """It accepts bundles and gives no outcome."""

    def outcome(self, bundle: Bundle) -> Outcome | None:
        """Leave the caller without a word."""
        return None


class CountsEveryZero(LineCounts):
    """It counts a perfect forecast also for the text that warms the counter up."""

    def outcome(self, bundle: Bundle) -> Outcome | None:
        """Add the excluded unit to the zero scores."""
        found = super().outcome(bundle)
        return replace(found, scored_zero=found.scored_zero + 1) if found else None


class ComparesPlaces(LineCounts):
    """It takes two folders for two results."""

    def compare(self, first: Bundle, second: Bundle) -> Comparison:
        """Compare the folders instead of what they hold."""
        return Comparison("differs", ("They lie in two folders.",), ())


class NeedsForecasts(LineCounts):
    """It breaks where it should refuse."""

    def inspect(self, bundle: Bundle) -> Inspection:
        """Read the forecasts without looking whether they are there."""
        return Inspection(None, self.states(bundle) if self.forecasts(bundle) else ())


class EndsTheProgram(LineCounts):
    """It ends the program that asked, as a scorer that was written as a script does."""

    def outcome(self, bundle: Bundle) -> Outcome | None:
        """Leave with the result as the exit code."""
        raise SystemExit(super().outcome(bundle) is None)


class SaysAccepted(LineCounts):
    """It answers with a word instead of an inspection."""

    def inspect(self, bundle: Bundle) -> Any:
        """Say only that all is well."""
        return "accepted"


class HandsOverAnotherDocument(LineCounts):
    """It reads the document of its outcome as that of the inspection."""

    def inspect(self, bundle: Bundle) -> Inspection:
        """Mix the two documents up."""
        return parse_answer(answered("outcome", str(bundle.folder)), Inspection)


class SaysNothing(LineCounts):
    """It gives no comparison, which only an outcome may do."""

    def compare(self, first: Bundle, second: Bundle) -> Any:
        """Forget the answer."""
        return None


class DeclaresNoGround(LineCounts):
    """It says that it never refuses, which no declaration can say."""

    @property
    def declaration(self) -> Declaration:
        """Leave the list of the grounds empty."""
        return replace(DECLARATION, refusal_grounds=())


class NeverStarts(LineCounts):
    """It cannot be made."""

    def __init__(self) -> None:
        self.table = DECLARATION.refusal_grounds[1]


class DeclaresOnce(LineCounts):
    """It can say only once what it is."""

    def __init__(self) -> None:
        self._once: Iterator[Declaration] = iter([DECLARATION])

    @property
    def declaration(self) -> Declaration:
        """Take the only declaration."""
        return next(self._once)


class RenamesItself(LineCounts):
    """It declares itself anew every time."""

    asked = 0

    @property
    def declaration(self) -> Declaration:
        """Number the declarations."""
        self.asked += 1
        return replace(DECLARATION, name=f"line counts {self.asked}")
