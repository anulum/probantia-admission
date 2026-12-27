# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-ADMISSION — which nodes an edge may join
"""The closed table of edges: for each kind the two node kinds it joins and what must agree.

Each row holds for one pair of payload classes. Its rule compares what the source says with the
digest of the target, and with the target's payload where the kind asks for more.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Literal

from probantia_admission.payload import (
    AdmissionReceipt,
    AttemptRef,
    Basis,
    CostRecord,
    Decision,
    Disposition,
    DomainDecision,
    EvaluationRef,
    Forecast,
    FrameReview,
    FreezeRecord,
    FreezeRef,
    Hypothesis,
    HypothesisRef,
    ModelUpdateProposal,
    NodePayload,
    OpeningRecord,
    OutcomeRef,
    ProtocolFrame,
    ReplicationBundle,
    Request,
    RightsGrant,
    VerdictRef,
)

__all__ = ["EDGE_KINDS", "endpoint_rule"]

type _Rule = Callable[[object, object, str], bool]

#: How much each basis carries, from none to a check by someone else.
_STRENGTH: dict[Basis, int] = {
    "blocked_missing_source": 0,
    "conditional_recomputation": 1,
    "historical_as_reported": 2,
    "independently_verified": 3,
}


def _joins(_source: object, _target: object, _sha256: str) -> bool:
    """Agree without a further condition: the two kinds are all the table asks for."""
    return True


def _row[S, T](
    kind: str,
    source: type[S],
    target: type[T],
    rule: Callable[[S, T, str], bool] = _joins,
) -> tuple[tuple[str, type, type], _Rule]:
    """Return one row; its rule holds only for payloads of the row's two classes."""

    def holds(from_payload: object, to_payload: object, sha256: str) -> bool:
        return (
            isinstance(from_payload, source)
            and isinstance(to_payload, target)
            and rule(from_payload, to_payload, sha256)
        )

    return (kind, source, target), holds


def _decided(
    status: Literal["refused", "pending"],
) -> Callable[[AdmissionReceipt, object, str], bool]:
    """Return the rule that the receipt has the status its edge states."""
    return lambda receipt, _target, _sha256: receipt.admission_status == status


def _admits(receipt: AdmissionReceipt, received: str) -> bool:
    """Ask for the status, and for the digest of the admitted bytes among those the receipt lists."""
    attested = (attestation.sha256 for attestation in receipt.attested_digests)
    listed = {*receipt.verified_digests, *attested}
    return receipt.admission_status == "admitted" and received in listed


def _derives(derived: OutcomeRef, source: OutcomeRef, sha256: str) -> bool:
    """Ask for a cited statement, and that nothing derived is stronger than what it cites.

    An unavailable outcome gives no value, so only a blocked statement may cite it.
    """
    known = {
        (said.predicate, said.source_coordinate): _STRENGTH[said.basis]
        for said in source.observation_basis
    }
    if source.unavailability is not None:
        known = dict.fromkeys(known, 0)
    cited = [
        (_STRENGTH[said.basis], known.get((ref.predicate, ref.source_coordinate), -1))
        for said in derived.observation_basis
        for ref in said.derived_from
        if ref.outcome_sha256 == sha256
    ]
    return bool(cited) and all(claimed <= given for claimed, given in cited)


def _opened_in(outcome: OutcomeRef, opening: OpeningRecord, sha256: str) -> bool:
    return (
        outcome.opening_record_sha256 == sha256
        and outcome.record.canonical_sha256 in opening.outcome_sha256s
    )


def _proposes(proposal: ModelUpdateProposal, receipt: AdmissionReceipt, sha256: str) -> bool:
    return receipt.admission_status == "admitted" and sha256 in proposal.admitted_receipt_sha256s


_DISPOSABLE = (
    AdmissionReceipt,
    AttemptRef,
    CostRecord,
    Decision,
    DomainDecision,
    EvaluationRef,
    Forecast,
    FrameReview,
    FreezeRecord,
    FreezeRef,
    Hypothesis,
    HypothesisRef,
    ModelUpdateProposal,
    OpeningRecord,
    OutcomeRef,
    ProtocolFrame,
    ReplicationBundle,
    Request,
    RightsGrant,
    VerdictRef,
)
_BUNDLED = (
    AdmissionReceipt,
    AttemptRef,
    EvaluationRef,
    Forecast,
    FreezeRecord,
    OpeningRecord,
    OutcomeRef,
    ProtocolFrame,
    VerdictRef,
)
_JUDGED = (AttemptRef, EvaluationRef)
_GRANTED = (AttemptRef, EvaluationRef, OutcomeRef, ReplicationBundle)
_REPLACEABLE = (
    Forecast,
    Hypothesis,
    ModelUpdateProposal,
    ProtocolFrame,
    ReplicationBundle,
    Request,
)

_RULES: dict[tuple[str, type, type], _Rule] = dict(
    [
        _row("frames", Hypothesis, ProtocolFrame),
        *(_row("supersedes", kind, kind) for kind in _REPLACEABLE),
        _row("freezes", FreezeRecord, ProtocolFrame, lambda s, _, to: s.frame_sha256 == to),
        _row("chains", FreezeRecord, FreezeRecord, lambda s, _, to: s.previous_freeze_sha256 == to),
        _row("forecasts", Forecast, ProtocolFrame, lambda s, _, to: s.frame_sha256 == to),
        _row("opens", OpeningRecord, Forecast, lambda s, _, to: s.forecast_sha256 == to),
        _row("opened_in", OutcomeRef, OpeningRecord, _opened_in),
        _row("requests", Request, ProtocolFrame, lambda s, _, to: s.frame_sha256 == to),
        _row("decides", DomainDecision, Request, lambda s, _, to: s.request_sha256 == to),
        _row("decides", Decision, ModelUpdateProposal, lambda s, _, to: s.proposal_sha256 == to),
        _row("references", Hypothesis, HypothesisRef),
        _row("references", ProtocolFrame, FreezeRef),
        _row("reviews", FrameReview, ProtocolFrame, lambda s, _, to: s.frame_sha256 == to),
        _row("attempts", AttemptRef, Request),
        _row("produces", AttemptRef, OutcomeRef),
        _row("judges", VerdictRef, AttemptRef),
        _row("evaluates", EvaluationRef, OutcomeRef),
        _row("derives", OutcomeRef, OutcomeRef, _derives),
        _row(
            "admits",
            AdmissionReceipt,
            AttemptRef,
            lambda s, attempt, _: _admits(s, attempt.record.full_byte_sha256),
        ),
        _row(
            "admits",
            AdmissionReceipt,
            EvaluationRef,
            lambda s, evaluation, _: _admits(s, evaluation.result_sha256),
        ),
        *(_row("refuses", AdmissionReceipt, kind, _decided("refused")) for kind in _JUDGED),
        *(_row("holds", AdmissionReceipt, kind, _decided("pending")) for kind in _JUDGED),
        _row(
            "repairs",
            AdmissionReceipt,
            AdmissionReceipt,
            lambda _, refused, _to: refused.admission_status == "refused",
        ),
        _row("proposes", ModelUpdateProposal, AdmissionReceipt, _proposes),
        *(
            _row("grants", RightsGrant, kind, lambda s, _, to: s.artifact_sha256 == to)
            for kind in _GRANTED
        ),
        *(
            _row("disposes", Disposition, kind, lambda s, _, to: s.target_artifact_sha256 == to)
            for kind in _DISPOSABLE
        ),
        *(
            _row("bundles", ReplicationBundle, kind, lambda s, _, to: to in s.member_sha256s)
            for kind in _BUNDLED
        ),
        _row("costs", CostRecord, Request),
        _row("costs", CostRecord, AttemptRef),
    ]
)

#: The 25 edge kinds, in the order of the alphabet.
EDGE_KINDS = tuple(sorted({kind for kind, _, _ in _RULES}))


def endpoint_rule(kind: str, source: NodePayload, target: NodePayload) -> _Rule | None:
    """Return the rule of an edge between two payloads, or ``None`` when the table has no such row.

    Parameters
    ----------
    kind : str
        The edge kind.
    source : NodePayload
        What the node says from which the edge starts.
    target : NodePayload
        What the node says at which the edge ends.

    Returns
    -------
    _Rule | None
        The rule. It takes the two payloads and the digest of the target node.
    """
    return _RULES.get((kind, type(source), type(target)))
