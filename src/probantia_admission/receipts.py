# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-ADMISSION — receipts of admission decisions
"""Decide on a submission once and keep the decision as a receipt.

A store is a folder. Each decision has one receipt in it, a record of the kind
``admission_receipt`` (:mod:`probantia_admission.record`), under the digest of its decision
context. The context is everything on which the decision rests: the submission, the trust policy,
the judged record, the digests that were computed from the files, the grants and dispositions with
whether they were in effect, the repaired refusal, the sealed sets of planted challenges that it
was held against, and the edition of the rules. The time is no part of it. A withdrawal that takes
effect gives another context; an hour that passes does not.

The same submission in the same context, delivered again or by several programs at once, therefore
finds the receipt that is there. It is read back, the decision is made again as of the time that
the receipt states, and the original is returned when both agree. Nothing is ever replaced.

Four files stand beside a receipt and follow from it: its digest in the form that ``sha256sum``
reads, the edge to the judged record, for a repair the edge to the earlier refusal, and a page for
people. A delivery that was interrupted before all of them were written is completed by the next.

.. code-block:: text

    probantia-admission receipt write SUBMISSION AT TRUST_POLICY STORE ROLE COMMIT [SET ...]
    probantia-admission receipt verify RECEIPT SUBMISSION TRUST_POLICY [SET ...]
"""

from __future__ import annotations

import os
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import TextIO

from probantia_admission import __version__
from probantia_admission._command_report import (
    FileFault,
    emit,
    fault,
    invalid_invocation,
    named_file,
    report,
)
from probantia_admission._named_files import node_at
from probantia_admission._record_files import file_sha256, read_record_file, write_record_file
from probantia_admission._record_form import document, utc_second
from probantia_admission._strict_json import JsonValue, canonical_bytes, canonical_sha256
from probantia_admission.ceiling import claim_ceiling
from probantia_admission.gates import refusals
from probantia_admission.payload import AdmissionReceipt, Attestation, RecordError
from probantia_admission.record import (
    ArtifactIdentity,
    Edge,
    Node,
    checked_identity,
    record_bytes,
    record_sha256,
)
from probantia_admission.submission import LoadedSubmission, read_submission

__all__ = ["StoredReceipt", "admit", "main", "verify_receipt"]

#: The edition of the rules by which this version decides. Other rules are another context.
RULES = "evidence-admission-contract.v1.0"

_ENDING = ".receipt.json"


@dataclass(frozen=True, slots=True)
class StoredReceipt:
    """A receipt as it stands in its store.

    Attributes
    ----------
    context_sha256 : str
        The digest of the decision context, which is also the name of the receipt.
    receipt_sha256 : str
        The identity of the receipt.
    created : bool
        Whether this call stored the receipt. It is false when the decision was there already.
    record : Node
        The receipt as a record, with the program and the role that wrote it first.
    receipt : AdmissionReceipt
        What the record says.
    """

    context_sha256: str
    receipt_sha256: str
    created: bool
    record: Node
    receipt: AdmissionReceipt


@dataclass(frozen=True, slots=True)
class _Decision:
    """What a receipt says, and what its edges join."""

    context_sha256: str
    receipt: AdmissionReceipt
    subject_sha256: str
    refusal_sha256: str | None


def _context(loaded: LoadedSubmission, trust_policy_sha256: str) -> str:
    """Return the digest of everything on which the decision rests."""
    computed = sorted(
        (one.cited_sha256, one.computed_sha256) for one in loaded.submission.artifacts
    )
    planted: list[JsonValue] = [one.sha256 for one in loaded.planted_sets]
    return canonical_sha256(
        {
            # A decision that was held against no set has the context that it had before there were any.
            **({"planted_sets": planted} if planted else {}),
            "rules": RULES,
            "submission_sha256": loaded.submission_sha256,
            "trust_policy_sha256": trust_policy_sha256,
            "subject_sha256": loaded.subject_sha256,
            "artifacts": document(tuple(computed)),
            "grants": document(loaded.grants),
            "dispositions": document(loaded.dispositions),
            "repairs": document(loaded.repairs),
        }
    )


def _computed_digests(loaded: LoadedSubmission) -> tuple[str, ...]:
    """Return every digest that was computed here from a file and is the one that is cited."""
    cited = [one for one in loaded.submission.artifacts if one.computed_sha256 == one.cited_sha256]
    found = {one.cited_sha256 for one in cited}
    found |= {one.sha256 for one in (*loaded.grants, *loaded.dispositions)}
    found |= {one.sha256 for one in loaded.planted_sets}
    found |= {loaded.subject_sha256}
    if loaded.repairs is not None:
        found |= {loaded.repairs.refusal_sha256, loaded.repairs.refused_sha256}
    return tuple(sorted(found))


def _attested(loaded: LoadedSubmission, verified: tuple[str, ...]) -> tuple[Attestation, ...]:
    """Return who vouches for what was not computed here, in the order that a record gives them."""
    others = [one for one in loaded.attestations if one.sha256 not in verified]
    return tuple(sorted(others, key=lambda one: canonical_bytes(document(one))))


def _decide(
    submission: Path, at_utc: str, trust_policy_sha256: str, planted: Sequence[Path]
) -> _Decision:
    """Read the submission and decide on it; the first gate that refuses gives the ground."""
    loaded = read_submission(submission, at_utc, planted)
    first = next(iter(refusals(loaded.submission)), None)
    eligibility = claim_ceiling(loaded.submission.procedure)
    verified = _computed_digests(loaded)
    receipt = AdmissionReceipt(
        submission_sha256=loaded.submission_sha256,
        decided_utc=at_utc,
        admission_status="admitted" if first is None else "refused",
        pending_reason=None,
        ground=None if first is None else first.ground,
        affected_sha256s=None if first is None else first.affected_sha256s,
        ceiling=eligibility.ceiling if first is None else None,
        verified_digests=verified,
        attested_digests=_attested(loaded, verified),
        outward_verifiable=eligibility.outward_verifiable,
        trust_policy_sha256=trust_policy_sha256,
    )
    repaired = None if loaded.repairs is None else loaded.repairs.refusal_sha256
    return _Decision(
        _context(loaded, trust_policy_sha256), receipt, loaded.subject_sha256, repaired
    )


def _hold(stored: Node, name: str, decision: _Decision) -> None:
    """Refuse a stored receipt that is not the one that the files give as of its own time."""
    expected = f"{decision.context_sha256}{_ENDING}"
    if name != expected:
        raise RecordError("receipt_mismatch", f"the files give the decision {expected}")
    made = Node(stored.artifact_identity, decision.receipt)
    if record_bytes(made) != record_bytes(stored):
        raise RecordError("receipt_mismatch", "the receipt says something else than the files give")


def _view(receipt_sha256: str, record: Node, receipt: AdmissionReceipt) -> str:
    """Return the page for people. It holds only digests, roles, times and words of closed lists."""
    identity = record.artifact_identity
    ceiling = receipt.ceiling
    rows = [
        ("Decision", receipt.admission_status),
        ("Ground", "none" if receipt.ground is None else f"`{receipt.ground}`"),
        ("Ceiling", "none" if ceiling is None else f"{ceiling.strength} ({ceiling.reference})"),
        ("As of", receipt.decided_utc),
        ("Submission", f"`{receipt.submission_sha256}`"),
        ("Trust policy", f"`{receipt.trust_policy_sha256}`"),
        ("Verifiable from outside", "yes" if receipt.outward_verifiable else "no"),
        ("Role", identity.author_role_id),
        ("Program", f"{identity.producer_distribution} {identity.producer_version}"),
        ("Commit", f"`{identity.producer_commit_sha}`"),
    ]
    attested = [
        f"`{one.sha256}` by {one.attesting_role_id}, {'signed' if one.signed else 'not signed'}"
        for one in receipt.attested_digests
    ]
    lists = [
        ("Affected", [f"`{one}`" for one in receipt.affected_sha256s or ()]),
        ("Computed here", [f"`{one}`" for one in receipt.verified_digests]),
        ("Attested by others", attested),
    ]
    parts = [
        "# Admission receipt",
        f"This page repeats the record `{receipt_sha256}` for people. The record is the receipt.",
        "\n".join(["| Member | Value |", "| --- | --- |", *(f"| {a} | {b} |" for a, b in rows)]),
    ]
    for title, items in lists:
        parts += [f"## {title}", "\n".join(f"- {one}" for one in items) or "None."]
    return "\n\n".join(parts) + "\n"


def _companions(record: Node, decision: _Decision) -> dict[str, bytes]:
    """Return the files that follow from a receipt, by their names in the store."""
    sha256, context = record_sha256(record), decision.context_sha256
    judges = "admits" if decision.receipt.admission_status == "admitted" else "refuses"
    ends = [("judges", judges, decision.subject_sha256)]
    if decision.refusal_sha256 is not None:
        ends.append(("repairs", "repairs", decision.refusal_sha256))
    edges = {
        f"{context}.{name}.json": record_bytes(
            Edge(record.artifact_identity, kind, sha256, end, None)
        )
        for name, kind, end in ends
    }
    return {
        f"{context}{_ENDING}.sha256": f"{sha256}  {context}{_ENDING}\n".encode("ascii"),
        f"{context}.receipt.md": _view(sha256, record, decision.receipt).encode("utf-8"),
        **edges,
    }


def _created(path: Path, data: bytes) -> bool:
    """Store a file under a new name; say no when the name is taken, whoever took it."""
    try:
        write_record_file(path, data)
    except RecordError:
        return False
    return True


def _hold_companion(path: Path, data: bytes) -> None:
    """Refuse a file beside a receipt that does not follow from it."""
    if read_record_file(path) != data:
        raise RecordError("companion_mismatch", "the file does not follow from its receipt")


def _stored(record: Node, decision: _Decision, *, created: bool) -> StoredReceipt:
    return StoredReceipt(
        context_sha256=decision.context_sha256,
        receipt_sha256=record_sha256(record),
        created=created,
        record=record,
        receipt=decision.receipt,
    )


def _admit(
    submission: Path,
    at_utc: str,
    trust_policy: Path,
    store: Path,
    admitter: ArtifactIdentity,
    planted: Sequence[Path],
) -> StoredReceipt:
    """Decide, or find the decision; a :class:`FileFault` names the file that stops it."""
    with named_file("TRUST_POLICY"):
        policy = file_sha256(trust_policy)
    with named_file("STORE"):
        os.close(os.open(store, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC))
    decision = _decide(submission, at_utc, policy, planted)
    record = Node(admitter, decision.receipt)
    name = f"{decision.context_sha256}{_ENDING}"
    with named_file(name):
        created = _created(store / name, record_bytes(record))
    if not created:
        record, original = node_at(name, store / name, AdmissionReceipt)
        decision = _decide(submission, original.decided_utc, policy, planted)
        with named_file(name):
            _hold(record, name, decision)
    for companion, data in _companions(record, decision).items():
        with named_file(companion):
            if not _created(store / companion, data):
                _hold_companion(store / companion, data)
    return _stored(record, decision, created=created)


def admit(
    submission: Path,
    at_utc: str,
    trust_policy: Path,
    store: Path,
    admitter: ArtifactIdentity,
    planted: Sequence[Path] = (),
) -> StoredReceipt:
    """Decide on a submission and store the receipt, or return the one that is there.

    Parameters
    ----------
    submission : Path
        The submission document. The files it names lie in its folder.
    at_utc : str
        The time of the decision, such as ``2026-12-27T09:00:00Z``.
    trust_policy : Path
        The trust policy that applies. Only its digest is recorded.
    store : Path
        An existing folder on a file system that can hold a file without a name.
    admitter : ArtifactIdentity
        The program and the role that decide. A receipt that is there already keeps its own.
    planted : Sequence[Path]
        The sealed sets of the planted challenges that the party that decides knows of. Their
        digests stand among the verified ones of the receipt.

    Returns
    -------
    StoredReceipt
        The receipt of this decision, whether it was stored now or before.

    Notes
    -----
    Beside the refusals of :func:`probantia_admission.submission.load_submission`, ``RecordError``
    is raised with ``receipt_mismatch`` when the store holds another receipt for this context, and
    with ``companion_mismatch`` when a file beside the receipt does not follow from it. The detail
    begins with the name of the file. A file or folder that cannot be used raises ``OSError``.
    Whatever is raised, no stored file was changed.
    """
    try:
        return _admit(submission, at_utc, trust_policy, store, checked_identity(admitter), planted)
    except FileFault as stopped:
        stopped.reraise()


def _verify(
    receipt: Path, submission: Path, trust_policy: Path, planted: Sequence[Path]
) -> StoredReceipt:
    """Hold a stored receipt and its companions against the files they were made from."""
    with named_file("TRUST_POLICY"):
        policy = file_sha256(trust_policy)
    record, stated = node_at("RECEIPT", receipt, AdmissionReceipt)
    decision = _decide(submission, stated.decided_utc, policy, planted)
    with named_file("RECEIPT"):
        _hold(record, receipt.name, decision)
    for companion, data in _companions(record, decision).items():
        with named_file(companion):
            _hold_companion(receipt.parent / companion, data)
    return _stored(record, decision, created=False)


def verify_receipt(
    receipt: Path, submission: Path, trust_policy: Path, planted: Sequence[Path] = ()
) -> StoredReceipt:
    """Decide again as of the time of a stored receipt and compare everything.

    Parameters
    ----------
    receipt : Path
        The receipt in its store, under the name it was given.
    submission : Path
        The submission document with its files beside it.
    trust_policy : Path
        The trust policy that applied.
    planted : Sequence[Path]
        The sealed sets that the submission was held against.

    Returns
    -------
    StoredReceipt
        The receipt, when it and every file beside it are those that the submission gives.

    Notes
    -----
    The refusals are those of :func:`admit`. A missing file beside the receipt raises ``OSError``.
    Nothing is written.
    """
    try:
        return _verify(receipt, submission, trust_policy, planted)
    except FileFault as stopped:
        stopped.reraise()


_USAGE = (
    "usage: probantia-admission receipt write SUBMISSION AT TRUST_POLICY STORE ROLE COMMIT [SET ...]\n"
    "       probantia-admission receipt verify RECEIPT SUBMISSION TRUST_POLICY [SET ...]\n"
    "AT is the time of the decision, such as 2026-12-27T09:00:00Z. ROLE is the role that decides,\n"
    "such as role-ad1, and COMMIT the commit of this program. SET is the sealed set of a planted\n"
    "challenge, whose files are no evidence.\n"
    "Exit 0 admitted or verified, 5 refused by a gate and stored, 2 no valid submission or another\n"
    "receipt than the files give, 3 unavailable file, 4 invalid invocation.\n"
)
#: How many arguments each command needs; the sets come after them.
_ARGUMENTS = {"write": 6, "verify": 3}


def _write(arguments: Sequence[str]) -> tuple[dict[str, JsonValue], int]:
    """Run ``receipt write``; its time, role and commit have been checked."""
    submission, at, policy, store, role, commit, *sets = arguments
    admitter = ArtifactIdentity("probantia-admission", __version__, commit, role)
    planted = [*map(Path, sets)]
    stored = _admit(Path(submission), at, Path(policy), Path(store), admitter, planted)
    said = _described(stored, "stored" if stored.created else "found")
    return said, 0 if stored.receipt.admission_status == "admitted" else 5


def _described(stored: StoredReceipt, status: str) -> dict[str, JsonValue]:
    """Return what the report says about a receipt in its store."""
    return {
        "status": status,
        "admission_status": stored.receipt.admission_status,
        "ground": stored.receipt.ground,
        "decided_utc": stored.receipt.decided_utc,
        "context_sha256": stored.context_sha256,
        "receipt_sha256": stored.receipt_sha256,
    }


def main(argv: Sequence[str] | None = None, *, output: TextIO | None = None) -> int:
    """Run the receipt command and print one JSON report.

    Parameters
    ----------
    argv : Sequence[str] | None
        ``write SUBMISSION AT TRUST_POLICY STORE ROLE COMMIT`` or
        ``verify RECEIPT SUBMISSION TRUST_POLICY``, and after either the sealed sets of planted
        challenges; the process arguments when omitted. ``--help``, alone or after one of the two,
        prints usage.
    output : TextIO | None
        Report destination, defaulting to standard output.

    Returns
    -------
    int
        Zero for an admitted submission and for a verified receipt, 5 for a submission that a gate
        refuses and whose refusal is stored. The status of the report is ``stored`` for a new
        receipt and ``found`` for one that was there. 2 when there is nothing to decide on or the
        store holds something else than the files give, 3 for a file or folder that cannot be used,
        and 4 for an invalid invocation. A report that cannot be written turns a lower code into 3;
        the receipt is stored then. Help exits zero.

    Examples
    --------
    >>> main(["write"])
    {"code": "invalid_arguments", "status": "invalid_invocation"}
    4
    """
    stream = sys.stdout if output is None else output
    arguments = list(sys.argv[1:] if argv is None else argv)
    if arguments in (["--help"], ["-h"]) or (
        len(arguments) == 2 and arguments[0] in _ARGUMENTS and arguments[1] in ("--help", "-h")
    ):
        return emit(stream, _USAGE, 0)
    if not arguments or len(arguments) - 1 < _ARGUMENTS.get(arguments[0], len(arguments)):
        return invalid_invocation(stream)
    command, *rest = arguments
    if command == "write":
        try:
            utc_second(rest[1], "AT")
            checked_identity(ArtifactIdentity("probantia-admission", __version__, rest[5], rest[4]))
        except RecordError:
            return invalid_invocation(stream)
    try:
        if command == "write":
            content, code = _write(rest)
        else:
            receipt, submission, policy, *sets = map(Path, rest)
            content, code = _described(_verify(receipt, submission, policy, sets), "verified"), 0
    except FileFault as error:
        return fault(stream, error.cause, file=error.file)
    return report(stream, content, code)
