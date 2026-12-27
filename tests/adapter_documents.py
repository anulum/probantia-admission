# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-ADMISSION — accepted and refused documents of an experiment for tests
"""State a sound declaration and sound answers, and the forms that no reader may accept.

The tests of the reader and those of the JSON Schema use the same lists, so that the two cannot
drift apart without a test that says so.
"""

from __future__ import annotations

from typing import Any

from record_documents import Change, deleting, digest, setting

SCHEMA_ID = "probantia_admission.adapter_protocol.v1"
#: One sound document of every kind, each with members in all their forms.
SOUND: dict[str, dict[str, Any]] = {
    "declaration": {
        "schema_id": SCHEMA_ID,
        "document_kind": "declaration",
        "name": "line counts",
        "freeze_sha256s": [digest("first freeze"), digest("protocol")],
        "units": [{"name": "warm-up", "parent": None}, {"name": "a-1", "parent": "specimen a"}],
        "refusal_grounds": ["no_forecasts", "no_texts"],
        "outcome_words": ["supported", "not_supported"],
        "decided_by": "experiment",
        "scorer_sha256": digest("scorer"),
    },
    "inspection": {
        "schema_id": SCHEMA_ID,
        "document_kind": "inspection",
        "ground": None,
        "units": [
            {"unit": "warm-up", "state": "excluded", "reason": "It warms the counter up."},
            {"unit": "a-1", "state": "scored", "reason": None},
            {"unit": "a-2", "state": "abstained", "reason": "No forecast was given."},
            {"unit": "a-3", "state": "missing", "reason": "There is no text."},
        ],
    },
    "outcome": {
        "schema_id": SCHEMA_ID,
        "document_kind": "outcome",
        "word": "supported",
        "scored_zero": 1,
        "decided_by": "domain",
    },
    "comparison": {
        "schema_id": SCHEMA_ID,
        "document_kind": "comparison",
        "result": "differs",
        "deciding": ["a-1 has another number of lines.", "a-2 has no text."],
        "reported": ["The texts were written on different days."],
    },
}
#: Other forms of sound documents: the members of one kind that take other values together.
OTHERS: list[tuple[str, dict[str, Any]]] = [
    ("declaration", {"freeze_sha256s": [digest("protocol")], "decided_by": "domain"}),
    ("declaration", {"units": [{"name": "b", "parent": "a"}, {"name": "a", "parent": "a"}]}),
    ("inspection", {"ground": "no_forecasts", "units": []}),
    ("outcome", {"scored_zero": 0, "decided_by": "experiment"}),
    ("comparison", {"result": "agrees", "deciding": [], "reported": []}),
    ("comparison", {"result": "undecided", "deciding": ["Another environment."]}),
]
_FREEZE, _UNIT = digest("protocol"), {"name": "a-1", "parent": None}
#: Changes that no reader accepts, each with the code of the refusal and the place in its detail.
BROKEN: list[tuple[str, str, Change, str, str]] = [
    ("another edition", "outcome", setting("schema_id", "a.v2"), "wrong_schema", ".schema_id"),
    ("a blank edition", "outcome", setting("schema_id", " "), "empty_text", ".schema_id"),
    (
        "another kind",
        "outcome",
        setting("document_kind", "comparison"),
        "invalid_value",
        ".document_kind",
    ),
    ("no kind", "outcome", deleting("document_kind"), "missing_field", "outcome"),
    (
        "a digest of the bundle",
        "outcome",
        setting("bundle_sha256", _FREEZE),
        "unexpected_field",
        "outcome",
    ),
    ("a blank name", "declaration", setting("name", "\ufeff"), "empty_text", ".name"),
    ("no freeze", "declaration", setting("freeze_sha256s", []), "empty_set", ".freeze_sha256s"),
    (
        "a freeze with a line feed",
        "declaration",
        setting("freeze_sha256s/1", f"{_FREEZE}\n"),
        "invalid_value",
        ".freeze_sha256s[1]",
    ),
    (
        "one freeze twice",
        "declaration",
        setting("freeze_sha256s", [_FREEZE, _FREEZE]),
        "duplicate_member",
        ".freeze_sha256s",
    ),
    ("no unit", "declaration", setting("units", []), "empty_set", ".units"),
    (
        "one unit twice",
        "declaration",
        setting("units", [_UNIT, _UNIT]),
        "duplicate_member",
        ".units",
    ),
    (
        "one name for two units",
        "declaration",
        setting("units/0/name", "a-1"),
        "duplicate_occurrence",
        ".units",
    ),
    (
        "a planned unit with a state",
        "declaration",
        setting("units/0/state", "scored"),
        "unexpected_field",
        ".units[0]",
    ),
    ("no ground", "declaration", setting("refusal_grounds", []), "empty_set", ".refusal_grounds"),
    (
        "one ground twice",
        "declaration",
        setting("refusal_grounds", ["a", "b", "a"]),
        "duplicate_member",
        ".refusal_grounds",
    ),
    ("no word", "declaration", setting("outcome_words", []), "empty_set", ".outcome_words"),
    (
        "words as text",
        "declaration",
        setting("outcome_words", "yes"),
        "wrong_type",
        ".outcome_words",
    ),
    (
        "an unknown decider",
        "declaration",
        setting("decided_by", "author"),
        "invalid_value",
        ".decided_by",
    ),
    (
        "another digest",
        "declaration",
        setting("scorer_sha256", "abc"),
        "invalid_value",
        ".scorer_sha256",
    ),
    ("nothing said", "inspection", setting("units", []), "field_state_mismatch", ".units"),
    (
        "units of a refused bundle",
        "inspection",
        setting("ground", "no_texts"),
        "field_state_mismatch",
        ".units",
    ),
    (
        "one unit in two states",
        "inspection",
        setting("units/2/unit", "a-1"),
        "duplicate_occurrence",
        ".units",
    ),
    (
        "an unknown state",
        "inspection",
        setting("units/1/state", "zero"),
        "invalid_value",
        ".units[1].state",
    ),
    (
        "a scored unit with a reason",
        "inspection",
        setting("units/1/reason", "It is good."),
        "field_state_mismatch",
        ".units[1].reason",
    ),
    *(
        (
            f"a unit without a reason at {at}",
            "inspection",
            setting(f"units/{at}/reason", None),
            "field_state_mismatch",
            f".units[{at}].reason",
        )
        for at in (0, 2, 3)
    ),
    (
        "a blank reason",
        "inspection",
        setting("units/0/reason", "\t"),
        "empty_text",
        ".units[0].reason",
    ),
    (
        "a unit with a parent",
        "inspection",
        setting("units/0/parent", None),
        "unexpected_field",
        ".units[0]",
    ),
    ("a count below zero", "outcome", setting("scored_zero", -1), "invalid_value", ".scored_zero"),
    ("a flag as count", "outcome", setting("scored_zero", True), "wrong_type", ".scored_zero"),
    (
        "a difference in agreement",
        "comparison",
        setting("result", "agrees"),
        "field_state_mismatch",
        ".deciding",
    ),
    (
        "a difference without one",
        "comparison",
        setting("deciding", []),
        "field_state_mismatch",
        ".deciding",
    ),
    ("an unknown result", "comparison", setting("result", "similar"), "invalid_value", ".result"),
    (
        "one report twice",
        "comparison",
        setting("reported", ["a", "a"]),
        "duplicate_member",
        ".reported",
    ),
]
