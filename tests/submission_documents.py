# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-ADMISSION — accepted and refused submission documents for tests
"""State a sound submission with its files, and the forms that no reader may accept.

The tests of the command and those of the JSON Schema use the same lists, so that the two cannot
drift apart without a test that says so.
"""

from __future__ import annotations

import hashlib
from copy import deepcopy
from pathlib import Path
from typing import Any

from record_documents import digest, domain_record, encode, identity, node

SCORES, APPROVAL = b"target,score\n1,0.5\n", b"Approved for the forecast review.\n"
ENVELOPE, COUNTS = b"A signed envelope.\n", b"enrolled,observed,paired\n13,12,9\n"
TRACE, SCORER = digest("trace"), digest("scorer")
ALPHA, BETA, GAMMA = "role-alpha", "role-beta", "role-gamma"
VOUCHED = {"attested_by": "other_person", "attesting_role_id": BETA, "signed": True}
KEPT = {"attested_by": "other_person", "attesting_role_id": GAMMA, "signed": True}
OF_THE_AUTHOR = {"attested_by": "author", "attesting_role_id": "role-author", "signed": True}


def of_bytes(data: bytes) -> str:
    """Return the digest of the content of a file."""
    return hashlib.sha256(data).hexdigest()


def grant(artifact: str, **changes: Any) -> dict[str, Any]:
    """Return a grant of the use that the sound submission asks for."""
    fields = {
        "artifact_sha256": artifact,
        "derivative_scope": "summary",
        "permitted_use": "evaluation",
        "audience": "internal",
        "purpose": "forecast review",
        "approving_reference": of_bytes(APPROVAL),
    }
    return node("rights_grant", **{**fields, **changes})


def attempt(attempt_id: str, received: str) -> dict[str, Any]:
    """Return the record of an attempt that a domain keeps in bytes of some digest."""
    record = {**domain_record("attempt"), "full_byte_sha256": received}
    return node("attempt_ref", attempt_id=attempt_id, record=record)


def disposition(target: str, kind: str, at: str, role: str = ALPHA, **changes: Any) -> bytes:
    """Return the record of a disposition that takes effect at a time, written in some role."""
    fields: dict[str, Any] = {
        "target_artifact_sha256": target,
        "disposition": kind,
        "effective_utc": at,
        "replacement_artifact_sha256": digest("newer") if kind == "superseded" else None,
    }
    record = node("disposition", **{**fields, **changes})
    record["artifact_identity"] = {**identity(), "author_role_id": role}
    return encode(record)


SOUND: dict[str, Any] = {
    "schema_id": "probantia_admission.submission.v1",
    "attempt_id": "run-7",
    "artifacts": [
        {
            "name": "scores",
            "role": "evidence",
            "sha256": of_bytes(SCORES),
            "file": "scores.csv",
            "attestation": None,
            "attempt_id": "run-7",
            "carries_target_data": False,
            "signed_statement": "none",
        },
        {
            "name": "trace",
            "role": "evidence",
            "sha256": TRACE,
            "file": None,
            "attestation": VOUCHED,
            "attempt_id": "run-7",
            "carries_target_data": False,
            "signed_statement": "verified",
        },
        {
            "name": "approval",
            "role": "approval",
            "sha256": of_bytes(APPROVAL),
            "file": "approval.txt",
            "attestation": None,
            "attempt_id": None,
            "carries_target_data": False,
            "signed_statement": "none",
        },
        {
            "name": "envelope",
            "role": "envelope",
            "sha256": of_bytes(ENVELOPE),
            "file": "envelope.txt",
            "attestation": None,
            "attempt_id": None,
            "carries_target_data": False,
            "signed_statement": "none",
        },
        {
            "name": "counts",
            "role": "counts",
            "sha256": of_bytes(COUNTS),
            "file": "counts.csv",
            "attestation": None,
            "attempt_id": "run-7",
            "carries_target_data": False,
            "signed_statement": "none",
        },
        {
            "name": "scorer",
            "role": "scorer",
            "sha256": SCORER,
            "file": None,
            "attestation": KEPT,
            "attempt_id": None,
            "carries_target_data": False,
            "signed_statement": "none",
        },
    ],
    "subject": "judged.json",
    "envelope": {"state": "verified", "sha256": of_bytes(ENVELOPE), "older_anchor": None},
    "requested_use": {
        "derivative_scope": "summary",
        "permitted_use": "evaluation",
        "audience": "internal",
        "purpose": "forecast review",
    },
    "grants": ["grant-scores.json", "grant-trace.json"],
    "dispositions": [],
    "cohort": {
        "record_sha256": of_bytes(COUNTS),
        "enrolled": 13,
        "observed": 12,
        "missing_acquisition": 1,
        "candidate_abstained": 2,
        "excluded_by_protocol": 1,
        "scored_zero": 3,
        "paired": 9,
        "without_reason": 0,
    },
    "submitted_as": "original",
    "scorer_sha256": SCORER,
    "frozen_scorer_sha256": SCORER,
    "replay": None,
    "procedure": {
        "reference": "physical",
        "openings": {
            "sealed_until_after_registration": 9,
            "opened_before_registration": 0,
            "missing": 0,
        },
        "anchor_tier": "external_independent",
        "chronology_order": "resolved",
        "evaluator": "distinct_vendor",
        "custodian": "distinct_vendor",
    },
    "repairs": None,
}
FILES: dict[str, bytes] = {
    "scores.csv": SCORES,
    "approval.txt": APPROVAL,
    "envelope.txt": ENVELOPE,
    "counts.csv": COUNTS,
    "judged.json": encode(attempt("run-7", TRACE)),
    "grant-scores.json": encode(grant(of_bytes(SCORES))),
    "grant-trace.json": encode(grant(TRACE)),
}


def stated(**changes: Any) -> dict[str, Any]:
    """Return the sound submission with some members changed.

    A name with two underscores leads into a member, for example ``cohort__paired``; a number leads
    into a list.
    """
    document = deepcopy(SOUND)
    for path, value in changes.items():
        *parents, last = path.split("__")
        place: Any = document
        for part in parents:
            place = place[int(part)] if isinstance(place, list) else place[part]
        place[last] = deepcopy(value)
    return document


def artefacts(*others: tuple[str, str], without: tuple[str, ...] = ()) -> list[dict[str, Any]]:
    """Return the artefacts of the sound submission without some roles and beside further ones.

    Each further one is a role and a name. Its digest is that of the name, and somebody vouches.
    """
    kept = [one for one in SOUND["artifacts"] if one["role"] not in without]
    further = [
        {"role": role, "name": name, "sha256": digest(name), "attestation": {**KEPT}}
        for role, name in others
    ]
    return kept + [{**SOUND["artifacts"][5], **one} for one in further]


NO_ENVELOPE: dict[str, Any] = {
    "envelope": {"state": "no_envelope", "sha256": None, "older_anchor": None},
    "artifacts": artefacts(without=("envelope",)),
}
REPLAYED: dict[str, Any] = {
    "replay": {"record_sha256": digest("replay"), "agreed": True},
    "artifacts": artefacts(("replay", "replay")),
}
RESCORED: dict[str, Any] = {
    "scorer_sha256": digest("another scorer"),
    "artifacts": artefacts(("scorer", "another scorer")),
}


def write(folder: Path, document: object, **files: bytes) -> Path:
    """Store a submission with the usual files and the named ones; return its path."""
    for name, data in {**FILES, **files}.items():
        (folder / name.replace("__", ".")).write_bytes(data)
    path = folder / "submission.json"
    path.write_bytes(encode(document))
    return path


#: The files of a repair, by what each shows.
REPAIRS = {"refusal": "refusal.json", "refused": "attempt.json", "refuses": "refuses.json"}
#: Changes that no reader accepts, each with the code of the refusal and the place in its detail.
BROKEN: list[tuple[str, dict[str, Any], str, str]] = [
    ("another schema", {"schema_id": "example.v1"}, "wrong_schema", "submission.schema_id"),
    ("a further member", {"note": "text"}, "unexpected_field", "submission has"),
    ("no artefact", {"artifacts": []}, "empty_set", "submission.artifacts has no member"),
    ("no evidence", {"artifacts": artefacts(without=("evidence",))}, "empty_set", "no evidence"),
    (
        "one artefact twice",
        {"artifacts": [*SOUND["artifacts"], SOUND["artifacts"][0]]},
        "duplicate_member",
        "submission.artifacts",
    ),
    (
        "one digest under two names",
        {"artifacts": [*SOUND["artifacts"], {**SOUND["artifacts"][0], "name": "again"}]},
        "duplicate_occurrence",
        "submission.artifacts",
    ),
    ("one name twice", {"artifacts__1__name": "scores"}, "duplicate_occurrence", "name"),
    ("an unknown role", {"artifacts__0__role": "proof"}, "invalid_value", "role"),
    (
        "a file and somebody who vouches",
        {"artifacts__0__attestation": VOUCHED},
        "field_state_mismatch",
        "submission.artifacts[0].attestation",
    ),
    (
        "no file and nobody who vouches",
        {"artifacts__0__file": None},
        "field_state_mismatch",
        "submission.artifacts[0].attestation",
    ),
    (
        "an unknown attester",
        {"artifacts__1__attestation__attested_by": "nobody"},
        "invalid_value",
        "attestation.attested_by",
    ),
    (
        "an attestation with a name",
        {"artifacts__1__attestation__attesting_role_id": "Anna"},
        "invalid_value",
        "attestation.attesting_role_id",
    ),
    (
        "a signature that is no truth value",
        {"artifacts__1__attestation__signed": 1},
        "wrong_type",
        "attestation.signed",
    ),
    (
        "a further fact of an attestation",
        {"artifacts__1__attestation__at": "x"},
        "unexpected_field",
        "attestation",
    ),
    (
        "an envelope and an attestation without a signature",
        {"artifacts__1__attestation__signed": False},
        "field_state_mismatch",
        "unsigned attestation",
    ),
    ("an unknown check", {"artifacts__0__signed_statement": "fine"}, "invalid_value", "statement"),
    (
        "a check that is a truth value",
        {"artifacts__0__signed_statement": True},
        "wrong_type",
        "submission.artifacts[0].signed_statement",
    ),
    ("a computed digest", {"artifacts__0__computed_sha256": None}, "unexpected_field", "artifacts"),
    ("an unknown envelope", {"envelope__state": "fine"}, "invalid_value", "envelope.state"),
    ("a further fact of an envelope", {"envelope__key": "x"}, "unexpected_field", "envelope"),
    ("a further term of use", {"requested_use__until": "x"}, "unexpected_field", "requested_use"),
    ("a count below zero", {"cohort__paired": -1}, "invalid_value", "cohort.paired"),
    ("a count too large", {"cohort__enrolled": 2**53}, "integer_out_of_range", "integer"),
    ("a further count", {"cohort__lost": 0}, "unexpected_field", "cohort"),
    (
        "a further fact of a replay",
        {**REPLAYED, "replay__by": "x"},
        "unexpected_field",
        "submission.replay",
    ),
    (
        "a truth value for a number of targets",
        {"procedure__openings__missing": True},
        "wrong_type",
        "submission.procedure.openings.missing",
    ),
    (
        "no opening",
        {"procedure__openings__sealed_until_after_registration": 0},
        "empty_set",
        "procedure.openings",
    ),
    (
        "an envelope that the procedure states",
        {"procedure__envelope_issued": True},
        "unexpected_field",
        "submission.procedure",
    ),
    (
        "an attestation that the procedure states",
        {"procedure__scores_attested_by_author_only": False},
        "unexpected_field",
        "submission.procedure",
    ),
    ("a grant twice", {"grants": ["grant-scores.json"] * 2}, "duplicate_member", "grants"),
    (
        "a further fact of a repair",
        {"repairs": {**REPAIRS, "why": "x"}},
        "unexpected_field",
        "submission.repairs",
    ),
    (
        "a disposition with who made it",
        {"dispositions": [{"file": "withdrawal.json", "authority": "alpha"}]},
        "wrong_type",
        "submission.dispositions[0]",
    ),
    (
        "a further opening",
        {"procedure__openings__unknown": 0},
        "unexpected_field",
        "openings",
    ),
]

#: Names that lead elsewhere or mean something else in a report.
#: Submissions whose members and artefacts do not name the same things: what the reader says, and
#: whether the schema, which counts the roles and compares no digests, refuses them too.
UNLISTED: list[tuple[str, dict[str, Any], str, bool]] = [
    (
        "an envelope that is not listed",
        {"artifacts": NO_ENVELOPE["artifacts"]},
        f"does not list envelope {of_bytes(ENVELOPE)}",
        True,
    ),
    (
        "counts that are not listed",
        {"artifacts": artefacts(without=("counts",))},
        f"does not list counts {of_bytes(COUNTS)}",
        True,
    ),
    (
        "no scorer",
        {"artifacts": artefacts(without=("scorer",))},
        f"does not list scorer {SCORER}",
        True,
    ),
    (
        "a replay that is not listed",
        {"replay": REPLAYED["replay"]},
        f"does not list replay {digest('replay')}",
        True,
    ),
    (
        "counts that are listed as evidence",
        {"artifacts__4__role": "evidence"},
        f"does not list counts {of_bytes(COUNTS)}",
        True,
    ),
    (
        "another envelope",
        {"envelope__sha256": digest("another envelope")},
        f"does not list envelope {digest('another envelope')}",
        False,
    ),
    (
        "another record of the counts",
        {"cohort__record_sha256": digest("other counts")},
        f"does not list counts {digest('other counts')}",
        False,
    ),
    (
        "another scorer than the listed one",
        {"scorer_sha256": digest("another scorer")},
        f"does not list scorer {digest('another scorer')}",
        False,
    ),
    (
        "another frozen scorer than the listed one",
        {"frozen_scorer_sha256": digest("the frozen scorer")},
        f"does not list scorer {digest('the frozen scorer')}",
        False,
    ),
    (
        "another replay",
        {**REPLAYED, "replay__record_sha256": digest("another replay")},
        f"does not list replay {digest('another replay')}",
        False,
    ),
    (
        "an envelope that was never issued",
        {"envelope": NO_ENVELOPE["envelope"]},
        f"lists envelope {of_bytes(ENVELOPE)}, which nothing cites",
        True,
    ),
    (
        "a replay that nobody made",
        {"artifacts": REPLAYED["artifacts"]},
        f"lists replay {digest('replay')}, which nothing cites",
        True,
    ),
    (
        "two records of the counts",
        {"artifacts": artefacts(("counts", "other counts"))},
        f"lists counts {digest('other counts')}, which nothing cites",
        True,
    ),
    (
        "a scorer that nobody used",
        {"artifacts": RESCORED["artifacts"]},
        f"lists scorer {digest('another scorer')}, which nothing cites",
        False,
    ),
    (
        "evidence without a grant that is listed as a scorer",
        {"artifacts__0__role": "scorer", "grants": ["grant-trace.json"]},
        f"lists scorer {of_bytes(SCORES)}, which nothing cites",
        False,
    ),
    (
        "one role as the author and as another person",
        {"artifacts__1__attestation": {**KEPT, "attested_by": "author"}},
        "has one role as the author and as another person",
        False,
    ),
]

BAD_NAMES = {
    "above": "../scores.csv",
    "absolute": "/scores.csv",
    "below": "a/scores.csv",
    "hidden": ".scores",
    "an option": "-scores.csv",
    "empty": "",
    "line feed": "scores.csv\n",
    "too long": "a" * 129,
    "the submission in a report": "SUBMISSION",
    "the outcome in a report": "OUTCOME",
    "the verdict in a report": "VERDICT",
    "any argument in a report": "TRUST_POLICY",
    "one capital": "A",
    "an underscore": "_",
}


def at_every_place(name: str) -> list[dict[str, Any]]:
    """Return one change of the sound submission for every place that names a file."""
    return [
        {"artifacts__0__file": name},
        {"subject": name},
        {"grants": [name]},
        {"dispositions": [name]},
        *({"repairs": {**REPAIRS, member: name}} for member in REPAIRS),
    ]
