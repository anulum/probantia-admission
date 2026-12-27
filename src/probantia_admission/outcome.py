# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-ADMISSION — the invariants of a loop outcome
"""Check that a loop outcome leaves to a domain what belongs to the domain.

After a submission has been decided, a loop outcome tells the domain what became of it. Three
things must hold, whatever the decision was. The verdict of the domain is carried unchanged. Only
the owner of a model accepts or rejects an update of it; everybody else can propose one. A refusal
states one of the ten grounds and no free text.

An outcome that breaks one of these is malformed. That is another thing than a refusal, which is a
well-formed answer about a submission.

The command compares an outcome document with the record of the domain's own verdict:

.. code-block:: text

    probantia-admission outcome check OUTCOME VERDICT

The document names the proposal that it speaks about and the file of the owner's decision, if there
is one. Whether the owner answered is read from that record: it must be written in the role that it
names as owner, be about this proposal and give the answer that the outcome reports. Whether that
role owns the model is not known here, so the report names it.

Examples
--------
>>> from probantia_admission.payload import DomainRecord
>>> verdict = VerdictRef(
...     record=DomainRecord("example-domain", "example.result.v1", "a" * 64, "b" * 64),
...     pointer="/verdict",
...     verdict="FAIL",
...     scope="one device",
...     authority="example-domain",
... )
>>> outcome = LoopOutcome(
...     domain_verdict=verdict,
...     loop_status="refused",
...     ground="use_not_covered_by_rights",
...     owner_update="none",
...     proposal_sha256=None,
...     stated_by_owner=False,
...     owner_decision_sha256=None,
... )
>>> diagnostics(outcome, original=verdict)
()

A failed result that comes back as a passed one, with a ground in free text:

>>> from dataclasses import replace
>>> altered = replace(
...     outcome, domain_verdict=replace(verdict, verdict="PASS"), ground="rights missing"
... )
>>> [found.code for found in diagnostics(altered, original=verdict)]
['domain_verdict_altered', 'refusal_ground_not_closed']
"""

from __future__ import annotations

import hashlib
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, TextIO, cast

from probantia_admission._command_report import (
    FileFault,
    emit,
    fault,
    invalid_invocation,
    named_file,
    report,
)
from probantia_admission._named_files import file_member, node_at
from probantia_admission._record_files import parse_document, read_record_file
from probantia_admission._record_form import PENDING_REASONS, Members, applies, read_payload
from probantia_admission._strict_json import JsonValue
from probantia_admission.payload import (
    ADMISSION_STATUSES,
    GROUNDS,
    AdmissionStatus,
    Decision,
    ModelAnswer,
    RecordError,
    VerdictRef,
)
from probantia_admission.record import record_sha256

__all__ = ["Diagnostic", "LoopOutcome", "diagnostics", "main"]

SCHEMA_ID = "probantia_admission.loop_outcome.v1"

type DiagnosticCode = Literal[
    "domain_verdict_altered", "domain_update_authority", "refusal_ground_not_closed"
]

#: What only the owner of a model can say about a proposed update, each with the decision to cite.
_OWNER_ANSWERS: dict[str, ModelAnswer] = {
    "accepted_by_owner": "accepted",
    "rejected_by_owner": "rejected",
}
#: What anybody can say without a decision to cite, each with whether there is a proposal.
_OPEN_STATES = {"none": False, "proposal_pending_owner_decision": True}


@dataclass(frozen=True, slots=True)
class LoopOutcome:
    """What a loop reports to a domain about one submission.

    Ground and update are kept as they were received, because an unknown word in them is a finding.

    Attributes
    ----------
    domain_verdict : VerdictRef
        The verdict of the domain, as the outcome carries it.
    loop_status : AdmissionStatus
        What the loop decided: ``admitted``, ``refused``, ``pending`` or ``not_submitted``.
    ground : str | None
        The ground of a refusal; ``None`` for every other status.
    owner_update : str
        What became of an update of the domain's model: ``none``,
        ``proposal_pending_owner_decision``, ``accepted_by_owner`` or ``rejected_by_owner``.
    proposal_sha256 : str | None
        The digest of the proposed update; ``None`` when there is none.
    stated_by_owner : bool
        Whether the owner of the model gives this answer about this proposal.
    owner_decision_sha256 : str | None
        The digest of the owner's decision; ``None`` as long as there is none.

    Raises
    ------
    RecordError
        ``invalid_value`` for a status that no loop can give.
    """

    domain_verdict: VerdictRef
    loop_status: AdmissionStatus
    ground: str | None
    owner_update: str
    proposal_sha256: str | None
    stated_by_owner: bool
    owner_decision_sha256: str | None

    def __post_init__(self) -> None:
        """Refuse a status that no loop can give."""
        if self.loop_status not in ADMISSION_STATUSES:
            raise RecordError("invalid_value", "outcome.loop_status has an unknown value")


@dataclass(frozen=True, slots=True)
class Diagnostic:
    """One broken invariant and the field of the outcome that breaks it."""

    code: DiagnosticCode
    field: Literal["domain_verdict", "owner_update", "ground"]


def _update_has_authority(outcome: LoopOutcome) -> bool:
    """Say whether the update was stated by somebody who can state it, with what it needs."""
    decided = outcome.owner_decision_sha256 is not None
    proposed = outcome.proposal_sha256 is not None
    if outcome.owner_update in _OWNER_ANSWERS:
        return outcome.stated_by_owner and decided and proposed
    return _OPEN_STATES.get(outcome.owner_update) == proposed and not decided


def _ground_is_closed(outcome: LoopOutcome) -> bool:
    """Say whether a refusal states one of the ten grounds and nothing else states any."""
    return outcome.ground in GROUNDS if outcome.loop_status == "refused" else outcome.ground is None


def diagnostics(outcome: LoopOutcome, original: VerdictRef) -> tuple[Diagnostic, ...]:
    """Return every broken invariant of an outcome, in the agreed order.

    The order is fixed and does not depend on the order of the fields or of the checks. Whoever
    must report a single code reports the first.

    Parameters
    ----------
    outcome : LoopOutcome
        The outcome as it was received.
    original : VerdictRef
        The verdict as the domain's own record states it.

    Returns
    -------
    tuple[Diagnostic, ...]
        ``domain_verdict_altered``, ``domain_update_authority`` and ``refusal_ground_not_closed``,
        as far as they apply; empty for a sound outcome.
    """
    found: list[Diagnostic] = []
    if outcome.domain_verdict != original:
        found.append(Diagnostic("domain_verdict_altered", "domain_verdict"))
    if not _update_has_authority(outcome):
        found.append(Diagnostic("domain_update_authority", "owner_update"))
    if not _ground_is_closed(outcome):
        found.append(Diagnostic("refusal_ground_not_closed", "ground"))
    return tuple(found)


@dataclass(frozen=True, slots=True)
class _Stated:
    """An outcome document whose decision has not been read."""

    submission_sha256: str | None
    domain_verdict: VerdictRef
    loop_status: AdmissionStatus
    ground: str | None
    owner_update: str
    proposal_sha256: str | None
    owner_decision: str | None


def _stated(value: JsonValue) -> _Stated:
    """Read every member of an outcome document and refuse any other."""
    entry = Members(value, "outcome")
    if entry.text("schema_id") != SCHEMA_ID:
        raise RecordError("wrong_schema", f"outcome.schema_id is not {SCHEMA_ID}")
    status: AdmissionStatus = entry.choice("loop_status", ADMISSION_STATUSES)
    stated = _Stated(
        submission_sha256=entry.maybe("submission_sha256", entry.digest),
        domain_verdict=cast("VerdictRef", entry.part("domain_verdict", _verdict)),
        loop_status=status,
        ground=entry.maybe("ground", entry.text),
        owner_update=entry.text("owner_update"),
        proposal_sha256=entry.maybe("proposal_sha256", entry.digest),
        owner_decision=entry.maybe("owner_decision", lambda name: file_member(entry, name)),
    )
    reason = entry.maybe_choice("pending_reason", PENDING_REASONS)
    entry.close()
    applies(stated.submission_sha256, status != "not_submitted", "outcome.submission_sha256")
    applies(reason, status == "pending", "outcome.pending_reason")
    return stated


def _verdict(value: JsonValue, where: str) -> object:
    return read_payload("verdict_ref", value, where)


def _load(path: Path) -> tuple[str, LoopOutcome, dict[str, JsonValue] | None]:
    """Read an outcome with the decision it names.

    The digest of its bytes stands beside it, and what a report says about the decision.
    """
    with named_file("OUTCOME"):
        data = read_record_file(path)
        stated = _stated(parse_document(data))
    answered, decision_sha256 = False, None
    described: dict[str, JsonValue] | None = None
    if stated.owner_decision is not None:
        record, decision = node_at(
            stated.owner_decision, path.parent / stated.owner_decision, Decision
        )
        decision_sha256 = record_sha256(record)
        author = record.artifact_identity.author_role_id
        answered = (
            author == decision.owner_role_id
            and decision.proposal_sha256 == stated.proposal_sha256
            and decision.decision == _OWNER_ANSWERS.get(stated.owner_update)
        )
        described = {
            "record_sha256": decision_sha256,
            "author_role_id": author,
            "owner_role_id": decision.owner_role_id,
            "proposal_sha256": decision.proposal_sha256,
        }
    outcome = LoopOutcome(
        domain_verdict=stated.domain_verdict,
        loop_status=stated.loop_status,
        ground=stated.ground,
        owner_update=stated.owner_update,
        proposal_sha256=stated.proposal_sha256,
        stated_by_owner=answered,
        owner_decision_sha256=decision_sha256,
    )
    return hashlib.sha256(data).hexdigest(), outcome, described


_USAGE = (
    "usage: probantia-admission outcome check OUTCOME VERDICT\n"
    "VERDICT is the record of the domain's own verdict.\n"
    "Exit 0 sound, 5 malformed, 2 no valid outcome, 3 unavailable file, 4 invalid invocation.\n"
)


def main(argv: Sequence[str] | None = None, *, output: TextIO | None = None) -> int:
    """Run the outcome command and print one JSON report.

    Parameters
    ----------
    argv : Sequence[str] | None
        ``check OUTCOME VERDICT``; the process arguments when omitted. ``--help``, alone or after
        ``check``, prints usage.
    output : TextIO | None
        Report destination, defaulting to standard output.

    Returns
    -------
    int
        Zero for a sound outcome and 5 for a malformed one, whose report has every diagnostic in
        the agreed order. 2 when a document breaks a rule of its form, 3 for a file that cannot be
        read and 4 for an invalid invocation. A report that cannot be written turns a lower code
        into 3. Help exits zero.

    Examples
    --------
    >>> main(["check", "outcome.json"])
    {"code": "invalid_arguments", "status": "invalid_invocation"}
    4
    """
    stream = sys.stdout if output is None else output
    arguments = list(sys.argv[1:] if argv is None else argv)
    if arguments in (["--help"], ["-h"], ["check", "--help"], ["check", "-h"]):
        return emit(stream, _USAGE, 0)
    if len(arguments) != 3 or arguments[0] != "check":
        return invalid_invocation(stream)
    try:
        full_byte_sha256, outcome, decision = _load(Path(arguments[1]))
        record, original = node_at("VERDICT", Path(arguments[2]), VerdictRef)
    except FileFault as error:
        return fault(stream, error.cause, file=error.file)
    found = diagnostics(outcome, original)
    content: dict[str, JsonValue] = {
        "status": "malformed" if found else "sound",
        "full_byte_sha256": full_byte_sha256,
        "verdict_sha256": record_sha256(record),
        "verdict_author_role_id": record.artifact_identity.author_role_id,
        "owner_decision": decision,
        "diagnostics": [{"code": one.code, "field": one.field} for one in found],
    }
    return report(stream, content, 5 if found else 0)
