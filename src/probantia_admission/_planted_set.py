# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-ADMISSION — the sealed set of a planted challenge
"""Read which files a planted challenge has handed over.

A planted challenge gives files to a check, and in some of them somebody has planted a defect. None
of them is a result of any study. The set that is sealed before the check answers names every file
by its digest and does not say which ones have a defect, so it can be given to anybody, also to the
program that decides on an admission.

The form is that of the JSON Schema ``probantia_experiments.planted_challenge_set.v1``. Two of its
members are read here, ``schema_id`` and ``cases``. The others are left to the package that seals
the set, which is not needed here. The digest of the set is that of its canonical form, as in the
score of the challenge.
"""

from __future__ import annotations

from dataclasses import dataclass

from probantia_admission._record_form import Members, digest
from probantia_admission._strict_json import JsonValue, canonical_sha256
from probantia_admission.payload import RecordError

SCHEMA_ID = "probantia_experiments.planted_challenge_set.v1"


@dataclass(frozen=True, slots=True)
class PlantedSet:
    """The files of one planted challenge.

    Attributes
    ----------
    sha256 : str
        The digest of the canonical form of the set.
    cases : tuple[str, ...]
        The digest of every file that was handed over, in ascending order.
    """

    sha256: str
    cases: tuple[str, ...]


def planted_set(value: JsonValue) -> PlantedSet:
    """Return the set that a document states, and refuse one without a file."""
    entry = Members(value, "set")
    if entry.text("schema_id") != SCHEMA_ID:
        raise RecordError("wrong_schema", f"set.schema_id is not {SCHEMA_ID}")
    return PlantedSet(canonical_sha256(value), entry.members("cases", digest, minimum=1))
