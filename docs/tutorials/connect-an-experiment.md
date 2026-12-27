<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA-ADMISSION — adapter tutorial
-->

# Connect an experiment

This page takes a few minutes. It writes an adapter for a small experiment, lets the package check it, sees a fault, and turns the answers into the counts of a submission. The checks run every example on this page and compare its output.

## Put a bundle into a folder

The experiment forecasts how many lines a text has. A bundle holds one text for each planned unit and a file with the forecasts. This one lacks the last text.

```pycon
>>> import tempfile
>>> from pathlib import Path
>>> folder = tempfile.TemporaryDirectory()
>>> def put(bundle, **files):
...     place = Path(folder.name) / bundle
...     place.mkdir()
...     for name, text in files.items():
...         _ = (place / f"{name}.txt").write_text(text, encoding="utf-8")
...     return place
>>> spring = put("spring", first="a\n", second="a\nb\nc\n", forecasts="second 3\nthird 5\n")

```

A second bundle has no forecasts at all. The experiment will refuse it.

```pycon
>>> summer = put("summer", first="a\n", second="a\nb\n", third="a\n")

```

## Declare the experiment

The declaration names the frozen protocol and the scorer by digest, every planned unit, and every word with which the experiment can answer. The first text only shows that counting works, and the protocol leaves it out of the scoring. It is a planned unit all the same.

```pycon
>>> import hashlib
>>> from probantia_admission.adapter import Declaration, PlannedUnit
>>> declared = Declaration(
...     name="line counts",
...     freeze_sha256s=(hashlib.sha256(b"The frozen protocol.\n").hexdigest(),),
...     units=tuple(PlannedUnit(name, parent=None) for name in ("first", "second", "third")),
...     refusal_grounds=("no_forecasts",),
...     outcome_words=("supported", "not_supported"),
...     decided_by="experiment",
...     scorer_sha256=hashlib.sha256(b"The number of lines by which it misses.\n").hexdigest(),
... )

```

## Write the adapter

An adapter is any object with the declaration and three methods. It needs no base class.

```pycon
>>> from probantia_admission.adapter import Comparison, Inspection, Outcome, UnitState
>>> def lines(bundle, name):
...     return (bundle.folder / name).read_text(encoding="utf-8").splitlines()
>>> class LineCounts:
...     declaration = declared
...
...     def state(self, unit, bundle):
...         if f"{unit}.txt" not in bundle.files:
...             return UnitState(unit, "missing", "There is no text.")
...         if unit == "first":
...             return UnitState(unit, "excluded", "It only shows that counting works.")
...         return UnitState(unit, "scored", None)
...
...     def inspect(self, bundle):
...         if "forecasts.txt" not in bundle.files:
...             return Inspection("no_forecasts", ())
...         return Inspection(None, tuple(self.state(one.name, bundle) for one in declared.units))
...
...     def outcome(self, bundle):
...         inspection = self.inspect(bundle)
...         if inspection.ground is not None:
...             return None
...         forecasts = dict(row.split() for row in lines(bundle, "forecasts.txt"))
...         errors = [
...             abs(int(forecasts[one.unit]) - len(lines(bundle, f"{one.unit}.txt")))
...             for one in inspection.units
...             if one.state == "scored"
...         ]
...         word = "supported" if sum(errors) <= len(errors) else "not_supported"
...         return Outcome(word, scored_zero=errors.count(0), decided_by="experiment")
...
...     def compare(self, first, second):
...         names = sorted({*first.files, *second.files})
...         common = {*first.files} & {*second.files}
...         differing = tuple(
...             name
...             for name in names
...             if name not in common or lines(first, name) != lines(second, name)
...         )
...         return Comparison("differs" if differing else "agrees", differing, reported=())

```

## Ask it

`bundle_at` lists the files of a folder. The bundle without forecasts is refused on the declared ground and has no outcome.

```pycon
>>> from probantia_admission.adapter import bundle_at
>>> experiment = LineCounts()
>>> experiment.inspect(bundle_at(summer)).ground
'no_forecasts'
>>> experiment.outcome(bundle_at(spring))
Outcome(word='supported', scored_zero=1, decided_by='experiment')
>>> experiment.compare(bundle_at(spring), bundle_at(summer)).deciding
('forecasts.txt', 'second.txt', 'third.txt')

```

## Check it

`check_adapter` runs the adapter twice over copies of the bundles, the second time in the opposite order, and returns every fault that shows.

```pycon
>>> from probantia_admission.adapter import check_adapter
>>> check_adapter(LineCounts, [spring, summer])
()

```

A common fault is to say nothing about a unit that is not there. Such an experiment looks complete, and nobody sees that a text is missing.

```pycon
>>> class SkipsMissing(LineCounts):
...     def inspect(self, bundle):
...         found = super().inspect(bundle)
...         kept = tuple(one for one in found.units if one.state != "missing")
...         return Inspection(found.ground, kept)
>>> for fault in check_adapter(SkipsMissing, [spring, summer]):
...     print(fault.code, fault.where, fault.detail, sep=" | ")
units_differ | inspect(0) | the units are not the planned ones in order

```

An experiment that breaks is reported in the same way. It has refused nothing.

```pycon
>>> class NeedsForecasts(LineCounts):
...     def outcome(self, bundle):
...         return Outcome("supported", len(lines(bundle, "forecasts.txt")) - 1, "experiment")
>>> for fault in check_adapter(NeedsForecasts, [spring, summer]):
...     print(fault.code, fault.where, fault.detail, sep=" | ")
raised | outcome(1) | FileNotFoundError

```

## Take the answers

`examine_adapter` runs the same check and returns the answers that passed it, with the digest of every file that they are about. When a fault shows, it returns the faults and no answer.

```pycon
>>> from probantia_admission.adapter import examine_adapter
>>> found = examine_adapter(LineCounts, [spring, summer])
>>> [one.outcome.word if one.outcome else one.inspection.ground for one in found.bundles]
['supported', 'no_forecasts']
>>> found.comparisons[0][1].result
'differs'
>>> for file in found.bundles[0].files:
...     print(file.sha256[:12], file.name)
87428fc52280 first.txt
cbb241c00582 forecasts.txt
880553fca8fc second.txt
>>> examine_adapter(NeedsForecasts, [spring, summer])
(AdapterFault(code='raised', where='outcome(1)', detail='FileNotFoundError'),)

```

## Keep the answer as a document

Every answer has a JSON document. With it an experiment can answer from a process of its own, and the document of an inspection can be the record of the counts.

```pycon
>>> from probantia_admission.adapter import answer_bytes, parse_answer
>>> inspection = experiment.inspect(bundle_at(spring))
>>> document = answer_bytes(inspection)
>>> parse_answer(document, Inspection) == inspection
True

```

## Count the units

A submission states how many units were planned, observed and scored. `cohort` counts them from the inspection. The caller computes the digest of the record that states them.

```pycon
>>> from probantia_admission.adapter import cohort
>>> zeros = experiment.outcome(bundle_at(spring)).scored_zero
>>> counts = cohort(inspection, scored_zero=zeros, record_sha256=hashlib.sha256(document).hexdigest())
>>> counts.enrolled, counts.missing_acquisition, counts.excluded_by_protocol, counts.paired
(3, 1, 1, 1)
>>> folder.cleanup()

```

The [submission tutorial](decide-on-a-submission.md) goes on with such counts. The [adapter reference](../api/adapter.md) lists every member, every fault and what no check can find.
