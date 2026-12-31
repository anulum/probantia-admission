# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-ADMISSION — submissions as documents
"""Read a submission with the files it names and decide on it.

A submission document lies in one folder with the files that it names. Its artefacts, which are the
evidence, the approvals, the envelope, the counts, the scorers and a replay, are files of any kind,
of which only the digest matters. The attempt or evaluation that it asks about, its grants, its
dispositions and an earlier refusal are records (:mod:`probantia_admission.record`). The document
cites the digest of each artefact, and the program computes it again from the file, when there is
one. What a grant permits and whether a listed disposition withdraws something at the time of the
decision are read from the records only.
What the document leaves out stays unknown: a withdrawal that is not listed is not seen. The report
therefore names every grant and every disposition that was read.

The command decides on a document and writes nothing but its report:

.. code-block:: text

    probantia-admission submission decide SUBMISSION AT [SET ...]

``AT`` is the time of the decision, such as ``2026-12-27T09:00:00Z``. It is an argument and never
read from the clock, so the same files give the same report on every day. Each ``SET`` is the sealed
set of a planted challenge. Its files were made to find out what a check notices; none of them is a
result, and a submission that rests on one is refused. The sets come from the party that decides,
because a submission would not say that it holds such a file.
"""

from __future__ import annotations

import hashlib
import sys
from collections.abc import Sequence
from dataclasses import dataclass, replace
from operator import attrgetter
from pathlib import Path
from typing import TextIO

from probantia_admission._command_report import (
    FileFault,
    emit,
    fault,
    invalid_invocation,
    named_file,
    report,
)
from probantia_admission._named_files import any_node_at, edge_at, node_at
from probantia_admission._planted_set import PlantedSet, planted_set
from probantia_admission._record_files import file_sha256, parse_document, read_record_file
from probantia_admission._record_form import document, once, utc_second
from probantia_admission._strict_json import JsonValue
from probantia_admission._submission_form import (
    ListedArtifact,
    Repair,
    SubmissionDocument,
    document_sha256,
    submission_document,
)
from probantia_admission.ceiling import Procedure, claim_ceiling
from probantia_admission.gates import (
    ArtifactState,
    CitedArtifact,
    JudgedRecord,
    Refusal,
    Submission,
    planted_artifacts,
    refusals,
)
from probantia_admission.payload import (
    AdmissionReceipt,
    AttemptRef,
    Attestation,
    Disposition,
    DispositionKind,
    EvaluationRef,
    RecordError,
    RightsGrant,
)
from probantia_admission.record import Node, record_sha256, verify_edge

__all__ = [
    "AuthoredDisposition",
    "LoadedSubmission",
    "ReadRecord",
    "RepairedRefusal",
    "current_state",
    "load_submission",
    "main",
]


@dataclass(frozen=True, slots=True)
class ReadRecord:
    """A grant or disposition by its identity, and whether it is in effect at the decision."""

    sha256: str
    in_effect: bool


@dataclass(frozen=True, slots=True)
class RepairedRefusal:
    """The refusal that a submission says it repairs, and what that refusal was about."""

    refusal_sha256: str
    refused_sha256: str


@dataclass(frozen=True, slots=True)
class LoadedSubmission:
    """A submission with everything that identifies what was read.

    Attributes
    ----------
    submission_sha256 : str
        The digest of the document's canonical form, with its sets in canonical order.
    full_byte_sha256 : str
        The digest of the bytes of the document.
    subject_sha256 : str
        The identity of the judged attempt or evaluation.
    repairs : RepairedRefusal | None
        The earlier refusal, when the submission names one.
    grants : tuple[ReadRecord, ...]
        Every listed grant, in ascending order of its identity.
    dispositions : tuple[ReadRecord, ...]
        Every listed disposition, in ascending order of its identity.
    attestations : tuple[Attestation, ...]
        The digests that were not computed here, each with the role that vouches for it, in
        ascending order of the digest.
    names : dict[str, str]
        The name of each artefact by its cited digest.
    submission : Submission
        The facts on which the gates decide.
    planted_sets : tuple[PlantedSet, ...]
        The sealed sets that the submission was held against, in ascending order of the digest,
        each with its ``sha256`` and the digests of its files, ``cases``.
    """

    submission_sha256: str
    full_byte_sha256: str
    subject_sha256: str
    repairs: RepairedRefusal | None
    grants: tuple[ReadRecord, ...]
    dispositions: tuple[ReadRecord, ...]
    attestations: tuple[Attestation, ...]
    names: dict[str, str]
    submission: Submission
    planted_sets: tuple[PlantedSet, ...] = ()


@dataclass(frozen=True, slots=True)
class AuthoredDisposition:
    """A disposition and the role in which its record was written.

    The disposition refers to one decision of an authority, not to the authority, so that two
    dispositions of one authority have two references. The role says who disposes.
    """

    disposition: Disposition
    author_role_id: str


def _state_after(history: Sequence[AuthoredDisposition]) -> ArtifactState:
    """Return the state of one artefact after its dispositions, which are given in their order."""
    withdrawn_by: set[str] = set()
    seen: set[DispositionKind] = set()
    for one in history:
        kind = one.disposition.disposition
        if kind == "withdrawn":
            withdrawn_by.add(one.author_role_id)
        elif kind == "restored":
            withdrawn_by.discard(one.author_role_id)
        seen.add(kind)
    if withdrawn_by:
        return "withdrawn"
    if "superseded" in seen:
        return "superseded"
    return "restored" if "withdrawn" in seen else "active"


def current_state(
    target_sha256: str, dispositions: Sequence[AuthoredDisposition], at_utc: str
) -> ArtifactState:
    """Return what the dispositions of an artefact amount to at a time.

    Dispositions that take effect later do not count yet. A withdrawal ends only with a later
    restoration in the role that withdrew. A superseded artefact stays superseded, also after a
    restoration, because its replacement has taken its place.

    Parameters
    ----------
    target_sha256 : str
        The digest of the artefact.
    dispositions : Sequence[AuthoredDisposition]
        Dispositions of any artefacts, in any order.
    at_utc : str
        The time of the decision, in the form of ``Disposition.effective_utc``.

    Returns
    -------
    ArtifactState
        ``active`` when no disposition of the artefact is in effect.

    Raises
    ------
    RecordError
        ``invalid_value`` for a time of another form, and ``duplicate_occurrence`` for a withdrawal
        and a restoration that take effect in the same second when the state depends on their
        order.
    """
    at = utc_second(at_utc, "at_utc")
    own = [
        one
        for one in dispositions
        if one.disposition.target_artifact_sha256 == target_sha256
        and one.disposition.effective_utc <= at
    ]
    own.sort(key=lambda one: (one.disposition.effective_utc, one.disposition.disposition))
    state = _state_after(own)
    own.sort(key=lambda one: one.disposition.disposition, reverse=True)
    own.sort(key=lambda one: one.disposition.effective_utc)
    if _state_after(own) != state:
        raise RecordError(
            "duplicate_occurrence",
            f"a withdrawal and a restoration of {target_sha256} have one time",
        )
    return state


def _repaired(folder: Path, repair: Repair, at: str) -> RepairedRefusal:
    """Hold the refusal that a submission repairs against what it refused and against the time."""
    refusal, receipt = node_at(repair.refusal, folder / repair.refusal, AdmissionReceipt)
    with named_file(repair.refusal):
        if receipt.decided_utc > at:
            raise RecordError(
                "field_state_mismatch", "the refusal was decided after the time of this decision"
            )
    refused = any_node_at(repair.refused, folder / repair.refused)
    refuses = edge_at(repair.refuses, folder / repair.refuses, "refuses")
    with named_file(repair.refuses):
        verify_edge(refuses, refusal, refused)
    return RepairedRefusal(record_sha256(refusal), record_sha256(refused))


def _cited_artifact(folder: Path, listed: ListedArtifact, state: ArtifactState) -> CitedArtifact:
    """Compute the digest of a listed artefact from its file, when it has one."""
    computed = None
    if listed.file is not None:
        with named_file(listed.file):
            computed = file_sha256(folder / listed.file)
    return CitedArtifact(
        role=listed.role,
        cited_sha256=listed.sha256,
        computed_sha256=computed,
        attested_by=None if listed.attestation is None else listed.attestation.attested_by,
        attempt_id=listed.attempt_id,
        disposition=state,
        carries_target_data=listed.carries_target_data,
        signed_statement=listed.signed_statement,
    )


def _judged(record: Node, state: ArtifactState) -> tuple[JudgedRecord, str]:
    """Return the record with the attempt or the scorer that it names, and what it is about."""
    sha256, judged = record_sha256(record), record.payload
    if isinstance(judged, AttemptRef):
        received = judged.record.full_byte_sha256
        return JudgedRecord(sha256, state, judged.attempt_id, None), received
    if isinstance(judged, EvaluationRef):
        return JudgedRecord(sha256, state, None, judged.scorer_sha256), judged.result_sha256
    raise RecordError(
        "endpoint_kind_mismatch", "the record is no attempt_ref and no evaluation_ref"
    )


def _require_evidence(stated: SubmissionDocument, received: str) -> None:
    """Refuse a judged record about something that is no evidence of this submission."""
    with named_file(stated.subject):
        if received not in {one.sha256 for one in stated.artifacts if one.role == "evidence"}:
            raise RecordError("field_state_mismatch", "what the record is about is not listed here")


def _procedure(stated: SubmissionDocument, judged: JudgedRecord) -> Procedure:
    """Let a reanalysis count as one with a changed scorer when the judged record says so."""
    unchanged = (None, stated.frozen_scorer_sha256)
    if stated.submitted_as != "reanalysis" or judged.scorer_sha256 in unchanged:
        return stated.procedure
    return replace(stated.procedure, reanalysis_with_changed_scorer=True)


def _grants(folder: Path, stated: SubmissionDocument) -> dict[str, RightsGrant]:
    """Return the listed grants by their identities."""
    read = [node_at(name, folder / name, RightsGrant) for name in stated.grants]
    identities = [record_sha256(record) for record, _ in read]
    once(identities, "submission.grants")
    return {identity: grant for identity, (_, grant) in zip(identities, read, strict=True)}


def _dispositions(
    folder: Path, stated: SubmissionDocument, known: set[str]
) -> dict[str, AuthoredDisposition]:
    """Return the listed dispositions by their identities; each is about something listed."""
    identities: list[str] = []
    read: list[AuthoredDisposition] = []
    for name in stated.dispositions:
        record, disposition = node_at(name, folder / name, Disposition)
        with named_file(name):
            if disposition.target_artifact_sha256 not in known:
                raise RecordError(
                    "field_state_mismatch",
                    "the target is no artefact, grant or judged record listed here",
                )
        identities.append(record_sha256(record))
        read.append(AuthoredDisposition(disposition, record.artifact_identity.author_role_id))
    once(identities, "submission.dispositions")
    return dict(zip(identities, read, strict=True))


def _planted_sets(paths: Sequence[Path]) -> tuple[PlantedSet, ...]:
    """Read the sealed sets of planted challenges, each of them once."""
    found: dict[str, PlantedSet] = {}
    for place, path in enumerate(paths, 1):
        with named_file(f"SET {place}"):
            planted = planted_set(parse_document(read_record_file(path)))
            if found.setdefault(planted.sha256, planted) is not planted:
                raise RecordError("duplicate_occurrence", "the set is given twice")
    return tuple(found[sha256] for sha256 in sorted(found))


def read_submission(path: Path, at_utc: str, planted: Sequence[Path] = ()) -> LoadedSubmission:
    """Read a submission and its files; a :class:`FileFault` names the file that stops it."""
    at = utc_second(at_utc, "at_utc")
    folder = path.parent
    sets = _planted_sets(planted)
    # A fault of one named file keeps its name; everything else is about the document.
    with named_file("SUBMISSION"):
        data = read_record_file(path)
        value = parse_document(data)
        stated = submission_document(value)
        grants = _grants(folder, stated)
        record = any_node_at(stated.subject, folder / stated.subject)
        subject_sha256 = record_sha256(record)
        artefacts = {one.sha256 for one in stated.artifacts}
        dispositions = _dispositions(folder, stated, {subject_sha256, *artefacts, *grants})
        disposed = tuple(dispositions.values())
        in_force = {
            identity: current_state(identity, disposed, at) in ("active", "restored")
            for identity in sorted(grants)
        }
        state = current_state(subject_sha256, disposed, at)
        with named_file(stated.subject):
            judged, received = _judged(record, state)
        submission = Submission(
            attempt_id=stated.attempt_id,
            judged=judged,
            artifacts=tuple(
                _cited_artifact(folder, one, current_state(one.sha256, disposed, at))
                for one in stated.artifacts
            ),
            envelope=stated.envelope,
            requested_use=stated.requested_use,
            grants=tuple(grants[identity] for identity, holds in in_force.items() if holds),
            cohort=stated.cohort,
            submitted_as=stated.submitted_as,
            scorer_sha256=stated.scorer_sha256,
            frozen_scorer_sha256=stated.frozen_scorer_sha256,
            replay=stated.replay,
            procedure=_procedure(stated, judged),
            planted_sha256s=frozenset(case for one in sets for case in one.cases),
        )
        _require_evidence(stated, received)
        repairs = None if stated.repair is None else _repaired(folder, stated.repair, at)
    return LoadedSubmission(
        submission_sha256=document_sha256(value),
        full_byte_sha256=hashlib.sha256(data).hexdigest(),
        subject_sha256=subject_sha256,
        repairs=repairs,
        grants=tuple(ReadRecord(identity, holds) for identity, holds in in_force.items()),
        dispositions=tuple(
            ReadRecord(identity, dispositions[identity].disposition.effective_utc <= at)
            for identity in sorted(dispositions)
        ),
        attestations=tuple(
            Attestation(one.sha256, one.attestation.attesting_role_id, one.attestation.signed)
            for one in sorted(stated.artifacts, key=attrgetter("sha256"))
            if one.attestation is not None
        ),
        names={one.sha256: one.name for one in stated.artifacts},
        submission=submission,
        planted_sets=sets,
    )


def load_submission(path: Path, at_utc: str, planted: Sequence[Path] = ()) -> LoadedSubmission:
    """Read a submission document with every file it names.

    Parameters
    ----------
    path : Path
        The document. The files it names lie in its folder.
    at_utc : str
        The time of the decision, by which the dispositions are read. A time of another form
        raises ``RecordError`` with ``invalid_value``.
    planted : Sequence[Path]
        The sealed sets of the planted challenges that the party that decides knows of.

    Returns
    -------
    LoadedSubmission
        The submission on which :func:`probantia_admission.gates.decide` decides.

    Notes
    -----
    A document or a file it names that breaks a rule raises ``RecordError``. The detail begins with
    the name of the file, with ``SUBMISSION`` for the document itself, and with ``SET 1`` for the
    first of the sets. A file that cannot be opened or read raises ``OSError``.
    """
    try:
        return read_submission(path, at_utc, planted)
    except FileFault as stopped:
        stopped.reraise()


def _refusal(refusal: Refusal, names: dict[str, str]) -> dict[str, JsonValue]:
    """Describe one gate that refuses, with the listed name of each artefact that has one."""
    affected: list[JsonValue] = [
        {"name": names.get(sha256), "sha256": sha256} for sha256 in refusal.affected_sha256s
    ]
    return {"ground": refusal.ground, "affected": affected}


def _decision(loaded: LoadedSubmission, at_utc: str) -> tuple[dict[str, JsonValue], int]:
    """Decide on a submission; return the report and the exit code."""
    submission = loaded.submission
    refused = refusals(submission)
    cited = sorted(submission.artifacts, key=attrgetter("cited_sha256"))
    content: dict[str, JsonValue] = {
        "status": "decided",
        "admission_status": "refused" if refused else "admitted",
        "at_utc": at_utc,
        "submission_sha256": loaded.submission_sha256,
        "full_byte_sha256": loaded.full_byte_sha256,
        "subject_sha256": loaded.subject_sha256,
        "repairs": document(loaded.repairs),
        "grants": [document(one) for one in loaded.grants],
        "dispositions": [document(one) for one in loaded.dispositions],
        "verified_sha256s": [
            one.cited_sha256 for one in cited if one.computed_sha256 == one.cited_sha256
        ],
        "attested": [document(one) for one in loaded.attestations],
        "without_attempt_sha256s": [one.cited_sha256 for one in cited if one.attempt_id is None],
        "unchecked_statement_sha256s": [
            one.cited_sha256 for one in cited if one.signed_statement == "unchecked"
        ],
        "planted_sets": [
            {"sha256": one.sha256, "cases": len(one.cases)} for one in loaded.planted_sets
        ],
        "planted_sha256s": [*sorted(planted_artifacts(submission))],
        "refusals": [_refusal(one, loaded.names) for one in refused],
        "eligibility": None,
    }
    if refused:
        return content, 5
    eligibility = claim_ceiling(submission.procedure)
    content["eligibility"] = document(eligibility)
    return content, 0


_USAGE = (
    "usage: probantia-admission submission decide SUBMISSION AT [SET ...]\n"
    "AT is the time of the decision, such as 2026-12-27T09:00:00Z. SET is the sealed set of a\n"
    "planted challenge, whose files are no evidence.\n"
    "Exit 0 admitted, 5 refused by a gate, 2 no valid submission, 3 unavailable file,\n"
    "4 invalid invocation.\n"
)


def main(argv: Sequence[str] | None = None, *, output: TextIO | None = None) -> int:
    """Run the submission command and print one JSON report.

    Parameters
    ----------
    argv : Sequence[str] | None
        ``decide SUBMISSION AT``, and after them the sealed sets of planted challenges; the process
        arguments when omitted. ``--help``, alone or after ``decide``, prints usage.
    output : TextIO | None
        Report destination, defaulting to standard output.

    Returns
    -------
    int
        Zero when admitted and 5 when a gate refuses; both reports have the status ``decided``.
        2 when the document or a file it names breaks a rule, so that there is nothing to decide
        on, 3 for a file that cannot be read, and 4 for an invalid invocation, which a time of
        another form is too. A report that cannot be written turns a lower code into 3. Help exits
        zero.

    Examples
    --------
    >>> main(["decide"])
    {"code": "invalid_arguments", "status": "invalid_invocation"}
    4
    """
    stream = sys.stdout if output is None else output
    arguments = list(sys.argv[1:] if argv is None else argv)
    if arguments in (["--help"], ["-h"], ["decide", "--help"], ["decide", "-h"]):
        return emit(stream, _USAGE, 0)
    if len(arguments) < 3 or arguments[0] != "decide":
        return invalid_invocation(stream)
    _, submission, time, *sets = arguments
    try:
        at = utc_second(time, "AT")
    except RecordError:
        return invalid_invocation(stream)
    try:
        loaded = read_submission(Path(submission), at, [*map(Path, sets)])
        content, code = _decision(loaded, at)
    except FileFault as error:
        return fault(stream, error.cause, file=error.file)
    return report(stream, content, code)
