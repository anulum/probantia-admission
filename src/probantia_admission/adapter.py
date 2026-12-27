# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-ADMISSION — the interface between a loop and an experiment
"""Ask any experiment the same questions, so that neither side imports the other.

An experiment states once, in its :class:`Declaration`, which frozen protocol it serves, which
units it has planned and which words it can answer with. After that it is asked about bundles. A
bundle is a folder with the list of its files; it is always asked about as a whole, because what is
said about one unit may depend on the units before it. There are three questions:

- ``inspect``: is the bundle accepted, or on which ground is it refused, and what became of every
  planned unit;
- ``outcome``: which of the declared words is the result;
- ``compare``: does a second bundle agree with the first.

:class:`Adapter` is the form of an object that answers them. :func:`check_adapter` runs one and
returns its faults, and :func:`examine_adapter` returns the answers when there are none. Every answer also has a document (:func:`answer_bytes`,
:func:`parse_answer`), so that an experiment can run in a process or an environment of its own. An
answer never says which bytes it is about: whoever asks computes the digest of the bundle.

An instance made by hand is checked when it becomes a document; its fields must have the types that
the class states.

Examples
--------
Three units were planned. The first only warms the instrument up, so the protocol leaves it out:

>>> inspection = Inspection(
...     ground=None,
...     units=(
...         UnitState("run-1", "excluded", "The first run warms the instrument up."),
...         UnitState("run-2", "scored", None),
...         UnitState("run-3", "missing", "The instrument was off."),
...     ),
... )
>>> parse_answer(answer_bytes(inspection), Inspection) == inspection
True
>>> counts = cohort(inspection, scored_zero=0, record_sha256="c" * 64)
>>> counts.enrolled, counts.observed, counts.excluded_by_protocol, counts.paired
(3, 2, 1, 1)
"""

from __future__ import annotations

import shutil
from collections import Counter
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass
from itertools import product
from operator import attrgetter, methodcaller
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import ClassVar, Literal, Protocol, cast

from probantia_admission._adapter_form import SCHEMA_ID, listed, opened, written
from probantia_admission._record_files import file_sha256
from probantia_admission._record_form import Members, applies, digest, once, text
from probantia_admission._strict_json import JsonValue
from probantia_admission.gates import Cohort
from probantia_admission.payload import RecordError

__all__ = [
    "Adapter",
    "AdapterFault",
    "Bundle",
    "BundleFile",
    "Comparison",
    "Declaration",
    "Examination",
    "ExaminedBundle",
    "Inspection",
    "Outcome",
    "PlannedUnit",
    "UnitState",
    "answer_bytes",
    "bundle_at",
    "check_adapter",
    "cohort",
    "examine_adapter",
    "parse_answer",
]

type Decider = Literal["experiment", "domain"]
type State = Literal["scored", "abstained", "excluded", "missing"]
type Agreement = Literal["agrees", "differs", "undecided"]
type FaultCode = Literal[
    "raised",
    "malformed_answer",
    "answer_changed",
    "bundle_changed",
    "units_differ",
    "undeclared_word",
    "outcome_state_mismatch",
    "scored_zero_mismatch",
    "same_bundle_differs",
]

_DECIDERS: tuple[Decider, ...] = ("experiment", "domain")
_STATES: tuple[State, ...] = ("scored", "abstained", "excluded", "missing")
_AGREEMENTS: tuple[Agreement, ...] = ("agrees", "differs", "undecided")


@dataclass(frozen=True, slots=True)
class PlannedUnit:
    """One unit that the frozen protocol plans, by a name that means nothing here.

    ``parent`` names what the unit is a part of, such as the specimen of a repeated measurement,
    and is ``None`` for a unit that stands alone. It is carried as stated and never counted.
    """

    name: str
    parent: str | None


@dataclass(frozen=True, slots=True)
class Declaration:
    """What an experiment says about itself once, before it is asked about any bundle.

    Attributes
    ----------
    kind : ClassVar[str]
        The word by which a document names what it is.
    name : str
        The name of the experiment, which means nothing here.
    freeze_sha256s : tuple[str, ...]
        The digests of its freezes in their order. The last one is that of the frozen protocol which
        the experiment serves.
    units : tuple[PlannedUnit, ...]
        Every planned unit in the order of the protocol, also one that only warms something up.
    refusal_grounds : tuple[str, ...]
        Every ground on which the experiment can refuse a bundle.
    outcome_words : tuple[str, ...]
        Every word that its outcome can have.
    decided_by : Decider
        Whether the ``experiment`` computes the outcome or the ``domain`` returns it.
    scorer_sha256 : str
        The digest of the scorer.
    schema_id : str
        The edition of the interface that the experiment was written for.
    """

    kind: ClassVar[str] = "declaration"
    name: str
    freeze_sha256s: tuple[str, ...]
    units: tuple[PlannedUnit, ...]
    refusal_grounds: tuple[str, ...]
    outcome_words: tuple[str, ...]
    decided_by: Decider
    scorer_sha256: str
    schema_id: str = SCHEMA_ID


@dataclass(frozen=True, slots=True)
class UnitState:
    """What became of one planned unit.

    Attributes
    ----------
    unit : str
        The name of the unit in the declaration.
    state : State
        ``scored``; ``abstained`` when it was observed and the candidate gave no forecast;
        ``excluded`` when it was observed and the frozen protocol leaves it out of the scoring, as
        it does with a unit that only warms something up; ``missing`` when it was not observed.
    reason : str | None
        Why it was not scored; ``None`` exactly for a scored unit.
    """

    unit: str
    state: State
    reason: str | None


@dataclass(frozen=True, slots=True)
class Inspection:
    """Whether a bundle is accepted, and what became of every planned unit.

    Attributes
    ----------
    kind : ClassVar[str]
        The word by which a document names what it is.
    ground : str | None
        The declared ground on which the bundle is refused; ``None`` when it is accepted.
    units : tuple[UnitState, ...]
        For an accepted bundle every planned unit once, in the order of the declaration. Empty for
        a refused one, because nothing can be said about units in a bundle that does not hold.
    """

    kind: ClassVar[str] = "inspection"
    ground: str | None
    units: tuple[UnitState, ...]


@dataclass(frozen=True, slots=True)
class Outcome:
    """The result of an accepted bundle.

    Attributes
    ----------
    kind : ClassVar[str]
        The word by which a document names what it is.
    word : str
        One of the declared words.
    scored_zero : int
        The number of scored units whose score is exactly zero.
    decided_by : Decider
        Who found the word, as declared.
    """

    kind: ClassVar[str] = "outcome"
    word: str
    scored_zero: int
    decided_by: Decider


@dataclass(frozen=True, slots=True)
class Comparison:
    """Whether two bundles agree.

    Attributes
    ----------
    kind : ClassVar[str]
        The word by which a document names what it is.
    result : Agreement
        ``agrees``, ``differs``, or ``undecided`` when the experiment cannot tell, for example
        because one bundle comes from another environment.
    deciding : tuple[str, ...]
        What the result rests on: every difference that makes the bundles differ, or whatever stands
        in the way of a decision. Empty exactly when they agree.
    reported : tuple[str, ...]
        Differences that change nothing in the result.
    """

    kind: ClassVar[str] = "comparison"
    result: Agreement
    deciding: tuple[str, ...]
    reported: tuple[str, ...]


type Answer = Declaration | Inspection | Outcome | Comparison


@dataclass(frozen=True, slots=True)
class Bundle:
    """A folder and the names of all its files, relative to it and in ascending order."""

    folder: Path
    files: tuple[str, ...]


class Adapter(Protocol):
    """An object that answers for one experiment. It leaves every bundle as it is."""

    @property
    def declaration(self) -> Declaration:
        """Return what the experiment says about itself, always the same."""
        ...

    def inspect(self, bundle: Bundle) -> Inspection:
        """Say whether the bundle is accepted and what became of every planned unit."""
        ...

    def outcome(self, bundle: Bundle) -> Outcome | None:
        """Return the result of a bundle, or ``None`` for one that ``inspect`` refuses."""
        ...

    def compare(self, first: Bundle, second: Bundle) -> Comparison:
        """Say whether the second bundle agrees with the first."""
        ...


@dataclass(frozen=True, slots=True)
class AdapterFault:
    """One fault of an adapter, which says nothing about the bundle.

    Attributes
    ----------
    code : FaultCode
        What is wrong.
    where : str
        The question, such as ``inspect(0)`` for the first folder, or the folder, such as
        ``folder(0)``.
    detail : str
        The rule that does not hold, or the type of the exception.
    """

    code: FaultCode
    where: str
    detail: str


@dataclass(frozen=True, slots=True)
class BundleFile:
    """A file of a bundle by its name in the bundle and the digest of its bytes."""

    name: str
    sha256: str


@dataclass(frozen=True, slots=True)
class ExaminedBundle:
    """What an adapter without a fault said about one bundle.

    Attributes
    ----------
    files : tuple[BundleFile, ...]
        Every file that the adapter was given, in the order of ``Bundle.files``. The digests are
        those of the copies that it read.
    inspection : Inspection
        Whether the bundle is accepted, and what became of every planned unit.
    outcome : Outcome | None
        The result; ``None`` exactly for a refused bundle.
    """

    files: tuple[BundleFile, ...]
    inspection: Inspection
    outcome: Outcome | None


@dataclass(frozen=True, slots=True)
class Examination:
    """Every answer of an adapter in which no fault showed.

    Attributes
    ----------
    declaration : Declaration
        What the experiment says about itself.
    bundles : tuple[ExaminedBundle, ...]
        The answers about each bundle, in the order of the folders.
    comparisons : tuple[tuple[Comparison, ...], ...]
        ``comparisons[one][two]`` says whether bundle ``two`` agrees with bundle ``one``.
    """

    declaration: Declaration
    bundles: tuple[ExaminedBundle, ...]
    comparisons: tuple[tuple[Comparison, ...], ...]


def _planned_unit(value: JsonValue, where: str) -> PlannedUnit:
    entry = Members(value, where)
    unit = PlannedUnit(name=entry.text("name"), parent=entry.maybe("parent", entry.text))
    entry.close()
    return unit


def _unit_state(value: JsonValue, where: str) -> UnitState:
    entry = Members(value, where)
    found = UnitState(
        unit=entry.text("unit"),
        state=entry.choice("state", _STATES),
        reason=entry.maybe("reason", entry.text),
    )
    entry.close()
    applies(found.reason, found.state != "scored", f"{where}.reason")
    return found


def _declaration(entry: Members) -> Declaration:
    units = listed(entry, "units", _planned_unit, minimum=1)
    once((unit.name for unit in units), "declaration.units")
    return Declaration(
        name=entry.text("name"),
        freeze_sha256s=listed(entry, "freeze_sha256s", digest, minimum=1),
        units=units,
        refusal_grounds=listed(entry, "refusal_grounds", text, minimum=1),
        outcome_words=listed(entry, "outcome_words", text, minimum=1),
        decided_by=entry.choice("decided_by", _DECIDERS),
        scorer_sha256=entry.digest("scorer_sha256"),
    )


def _inspection(entry: Members) -> Inspection:
    ground = entry.maybe("ground", entry.text)
    units = listed(entry, "units", _unit_state)
    once((one.unit for one in units), "inspection.units")
    applies(units or None, ground is None, "inspection.units")
    return Inspection(ground=ground, units=units)


def _outcome(entry: Members) -> Outcome:
    return Outcome(
        word=entry.text("word"),
        scored_zero=entry.count("scored_zero", 0),
        decided_by=entry.choice("decided_by", _DECIDERS),
    )


def _comparison(entry: Members) -> Comparison:
    result: Agreement = entry.choice("result", _AGREEMENTS)
    deciding = listed(entry, "deciding", text)
    applies(deciding or None, result != "agrees", "comparison.deciding")
    return Comparison(result=result, deciding=deciding, reported=listed(entry, "reported", text))


_READERS: dict[str, Callable[[Members], Answer]] = {
    Declaration.kind: _declaration,
    Inspection.kind: _inspection,
    Outcome.kind: _outcome,
    Comparison.kind: _comparison,
}


def parse_answer[A: Answer](data: bytes, expected: type[A]) -> A:
    """Read the document of a declaration or of an answer.

    A document of another edition or kind is refused with :class:`RecordError`, and so is a member
    that is missing, unknown or of another form, with its place.

    Parameters
    ----------
    data : bytes
        One strict JSON document in any layout, at most 16 MiB.
    expected : type[A]
        The class that was asked for: :class:`Declaration`, :class:`Inspection`, :class:`Outcome` or
        :class:`Comparison`.

    Returns
    -------
    A
        What the document says.

    Examples
    --------
    >>> parse_answer(b'{"schema_id": "example.v1"}', Outcome)
    Traceback (most recent call last):
    ...
    probantia_admission.payload.RecordError: wrong_schema: outcome.schema_id is not probantia_admission.adapter_protocol.v1
    """
    entry = opened(data, expected.kind)
    answer = _READERS[expected.kind](entry)
    entry.close()
    return cast(A, answer)


def answer_bytes(answer: Answer) -> bytes:
    """Return the document of a declaration or of an answer, after checking it like a received one.

    An instance that no document could give is refused with :class:`RecordError`, and so is one
    whose document is too long.

    Parameters
    ----------
    answer : Answer
        A declaration or an answer.

    Returns
    -------
    bytes
        Its canonical JSON (RFC 8785), which :func:`parse_answer` reads.

    Examples
    --------
    >>> answer_bytes(Outcome(word="supported", scored_zero=-1, decided_by="experiment"))
    Traceback (most recent call last):
    ...
    probantia_admission.payload.RecordError: invalid_value: outcome.scored_zero is below 0
    """
    data = written(answer.kind, answer)
    parse_answer(data, type(answer))
    return data


def cohort(inspection: Inspection, *, scored_zero: int, record_sha256: str) -> Cohort:
    """Count the units of an accepted bundle for the gate that looks at the counts.

    Parameters
    ----------
    inspection : Inspection
        The inspection of an accepted bundle.
    scored_zero : int
        How many scores are exactly zero, as the outcome says.
    record_sha256 : str
        The digest of the record that states these counts, for example of the document of the
        inspection. The caller computes it.

    Returns
    -------
    Cohort
        The counts of a submission. Whether they agree with its procedure is for the gate to say.

    Raises
    ------
    RecordError
        ``field_state_mismatch`` for a refused bundle, of which there is nothing to count, and
        every refusal of :func:`answer_bytes` and of ``Cohort``.
    """
    answer_bytes(inspection)
    if inspection.ground is not None:
        raise RecordError("field_state_mismatch", "a refused bundle has nothing to count")
    found = Counter(one.state for one in inspection.units)
    return Cohort(
        record_sha256=record_sha256,
        enrolled=len(inspection.units),
        observed=found["scored"] + found["abstained"] + found["excluded"],
        missing_acquisition=found["missing"],
        candidate_abstained=found["abstained"],
        excluded_by_protocol=found["excluded"],
        scored_zero=scored_zero,
        paired=found["scored"],
        without_reason=0,  # an inspection without a reason for each of them has no document
    )


def _stop(error: OSError) -> None:
    raise error


def bundle_at(folder: Path) -> Bundle:
    """List the files of a folder, also those in the folders inside it.

    When the folder or one inside it cannot be read, the ``OSError`` reaches the caller.

    Parameters
    ----------
    folder : Path
        The folder that somebody asks about.

    Returns
    -------
    Bundle
        The folder with the names of its files.

    Raises
    ------
    RecordError
        ``not_regular_file`` when anything in it is neither a regular file nor a folder.
    """
    names: list[str] = []
    for place, _, files in folder.walk(on_error=_stop):
        for path in (place / name for name in files):
            if path.is_symlink() or not path.is_file():
                raise RecordError("not_regular_file", "the bundle holds more than regular files")
            names.append(path.relative_to(folder).as_posix())
    return Bundle(folder=folder, files=tuple(sorted(names)))


def _copied(folder: Path, place: Path) -> Bundle:
    """Copy a bundle to a new place, after making sure that a copy says the same."""
    bundle_at(folder)
    shutil.copytree(folder, place)
    return bundle_at(place)


def _contents(folder: Path) -> dict[str, str | None]:
    """Return the digest of every file below a folder, and ``None`` for everything else there."""
    contents: dict[str, str | None] = {}
    for path in folder.rglob("*"):
        try:
            contents[path.relative_to(folder).as_posix()] = file_sha256(path)
        except (OSError, RecordError):
            contents[path.relative_to(folder).as_posix()] = None
    return contents


#: The name of a question, how an adapter is asked it, and the class of the answer.
type _Question = tuple[str, Callable[[Adapter], object], type[Answer]]


def _questions(own: Sequence[Bundle], other: Sequence[Bundle]) -> list[_Question]:
    """Return every question about the bundles; a comparison goes from the own to the other ones."""
    asked: list[_Question] = [("declaration", attrgetter("declaration"), Declaration)]
    for at, bundle in enumerate(own):
        asked.append((f"inspect({at})", methodcaller("inspect", bundle), Inspection))
        asked.append((f"outcome({at})", methodcaller("outcome", bundle), Outcome))
    for (one, first), (two, second) in product(enumerate(own), enumerate(other)):
        asked.append((f"compare({one}, {two})", methodcaller("compare", first, second), Comparison))
    return asked


def _asked(
    make: Callable[[], Adapter], questions: Sequence[_Question]
) -> tuple[dict[str, Answer | None], list[AdapterFault]]:
    """Ask one new adapter the questions in their order and return the answers that have a form."""
    adapter: Adapter | None = None
    answers: dict[str, Answer | None] = {}
    faults: list[AdapterFault] = []
    for where, ask, expected in questions:
        try:
            if adapter is None:
                adapter = make()
            answer = ask(adapter)
            if answer is None and expected is Outcome:
                answers[where] = None
            elif isinstance(answer, expected):
                answer_bytes(answer)
                answers[where] = answer
            else:
                raise RecordError("wrong_type", f"the answer is no {expected.__name__}")
        except RecordError as error:  # also of an adapter that reads the document of a process
            faults.append(AdapterFault("malformed_answer", where, str(error)))
        except (Exception, SystemExit) as error:  # a scorer that ends its program ends no check
            faults.append(AdapterFault("raised", where, type(error).__name__))
    return answers, faults


def _contradictions(
    declared: Declaration, inspection: Inspection, outcome: Outcome | None, at: int
) -> Iterator[AdapterFault]:
    """Hold what was said about one bundle against the declaration."""
    asked, told = f"inspect({at})", f"outcome({at})"
    accepted = inspection.ground is None
    if accepted and [one.unit for one in inspection.units] != [one.name for one in declared.units]:
        yield AdapterFault("units_differ", asked, "the units are not the planned ones in order")
    if not accepted and inspection.ground not in declared.refusal_grounds:
        yield AdapterFault("undeclared_word", asked, "the ground is not declared")
    if accepted != (outcome is not None):
        yield AdapterFault(
            "outcome_state_mismatch", told, "an accepted bundle has an outcome, a refused one none"
        )
    if outcome is None:
        return
    if outcome.word not in declared.outcome_words:
        yield AdapterFault("undeclared_word", told, "the word is not declared")
    if outcome.decided_by != declared.decided_by:
        yield AdapterFault("undeclared_word", told, "somebody else decided than declared")
    if outcome.scored_zero > sum(one.state == "scored" for one in inspection.units):
        yield AdapterFault("scored_zero_mismatch", told, "more scores are zero than units scored")


def _disagreements(answers: dict[str, Answer | None], bundles: int) -> Iterator[AdapterFault]:
    """Hold the answers of one round against each other, as far as they were given."""
    for at in range(bundles):
        needed = ("declaration", f"inspect({at})", f"outcome({at})")
        if all(name in answers for name in needed):
            declared, inspection, outcome = (answers[name] for name in needed)
            yield from _contradictions(
                cast(Declaration, declared),
                cast(Inspection, inspection),
                cast("Outcome | None", outcome),
                at,
            )
        same = answers.get(f"compare({at}, {at})")
        if isinstance(same, Comparison) and same.result == "differs":
            yield AdapterFault(
                "same_bundle_differs", f"compare({at}, {at})", "a bundle differs from its own copy"
            )


def _examination(
    answers: dict[str, Answer | None], contents: Sequence[dict[str, str | None]]
) -> Examination:
    """Put the answers of a round without a fault together with the files that they are about."""
    numbers = range(len(contents))
    return Examination(
        declaration=cast(Declaration, answers["declaration"]),
        bundles=tuple(
            ExaminedBundle(
                files=tuple(
                    BundleFile(name, sha256)
                    for name, sha256 in sorted(contents[at].items())
                    if sha256 is not None  # a folder
                ),
                inspection=cast(Inspection, answers[f"inspect({at})"]),
                outcome=cast("Outcome | None", answers[f"outcome({at})"]),
            )
            for at in numbers
        ),
        comparisons=tuple(
            tuple(cast(Comparison, answers[f"compare({one}, {two})"]) for two in numbers)
            for one in numbers
        ),
    )


def examine_adapter(
    make: Callable[[], Adapter], folders: Sequence[Path]
) -> Examination | tuple[AdapterFault, ...]:
    """Run an adapter twice over bundles and return its answers, or its faults when any shows.

    Every bundle is copied twice, and the adapter sees only the copies. It is asked every question
    about the first copies. Then a new one is asked every question about the second copies in the
    opposite order. A sound adapter gives the same answers, leaves the files as they are, keeps to
    its declaration and does not find that a bundle differs from its own copy.

    Parameters
    ----------
    make : Callable[[], Adapter]
        What makes a new adapter, for example its class. The adapter runs in this process and with
        its rights.
    folders : Sequence[Path]
        The bundles to ask about, at least one. Every pair of them is compared.

    Returns
    -------
    Examination | tuple[AdapterFault, ...]
        The answers of the first round when no fault showed. Otherwise every fault once and no
        answer, because an answer of an adapter with a fault says nothing about a bundle.

    Raises
    ------
    RecordError
        ``empty_set`` without any bundle, and every refusal of :func:`bundle_at`.
    """
    if not folders:
        raise RecordError("empty_set", "the check needs a bundle to ask about")
    with TemporaryDirectory(prefix="adapter-check-") as temporary:
        place = Path(temporary)
        first = [_copied(one, place / f"first-{at}") for at, one in enumerate(folders)]
        second = [_copied(one, place / f"second-{at}") for at, one in enumerate(folders)]
        copies = [*enumerate(first), *enumerate(second)]
        before = [_contents(bundle.folder) for _, bundle in copies]
        answers, faults = _asked(make, _questions(first, second))
        again, later = _asked(make, _questions(second, first)[::-1])
        after = [_contents(bundle.folder) for _, bundle in copies]
    faults += later
    faults += [
        AdapterFault("answer_changed", where, "asked again, the adapter answers differently")
        for where, answer in answers.items()
        if again.get(where, answer) != answer
    ]
    faults += [
        AdapterFault("bundle_changed", f"folder({at})", "the files are not as they were")
        for (at, _), held, left in zip(copies, before, after, strict=True)
        if held != left
    ]
    faults += _disagreements(answers, len(folders))
    if faults:
        return tuple(dict.fromkeys(faults))
    return _examination(answers, before[: len(folders)])


def check_adapter(make: Callable[[], Adapter], folders: Sequence[Path]) -> tuple[AdapterFault, ...]:
    """Run an adapter over bundles as :func:`examine_adapter` does and return only its faults.

    Whoever writes an adapter checks it with this. A bundle that the experiment refuses belongs
    among the folders, since only that shows how the adapter refuses.

    Parameters
    ----------
    make : Callable[[], Adapter]
        What makes a new adapter, for example its class.
    folders : Sequence[Path]
        The bundles to ask about, at least one.

    Returns
    -------
    tuple[AdapterFault, ...]
        Every fault once; empty when none showed. A fault speaks about the adapter and never about
        a bundle.
    """
    found = examine_adapter(make, folders)
    return () if isinstance(found, Examination) else found
