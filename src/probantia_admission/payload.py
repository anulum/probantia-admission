# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-ADMISSION — what each kind of record node says
"""What a record node says, as one typed class for each of the 21 node kinds.

Every class is frozen and closed: a field that does not apply holds ``None``, and nothing else can
be added. A tuple whose order carries no meaning is a set; its members differ and stand in the
ascending order of their canonical bytes. The one ordered tuple is ``FrameReview.points``.

A payload names roles and has no field for the person, organisation or program that fills them. It
names a record of another owner by digest, never by a copy. Text stays as it was written: nothing is
normalised, and two spellings are two texts.

:func:`probantia_admission.record.parse_record` builds these classes from received bytes and
:func:`probantia_admission.record.record_bytes` turns them back. An instance made by hand is
checked when it becomes a record; its fields must have the types that the class states.

Examples
--------
>>> payload = Hypothesis(statement="The mode is damped.", scope="One model.", origin="A review.")
>>> payload.kind, payload.scope
('hypothesis', 'One model.')
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import ClassVar, Literal

from probantia_admission._strict_json import StrictJsonCode

__all__ = [
    "AdmissionReceipt",
    "Anchor",
    "AttemptRef",
    "Attestation",
    "BasisStatement",
    "Ceiling",
    "CostRecord",
    "Decision",
    "Disposition",
    "DomainDecision",
    "DomainRecord",
    "EvaluationRef",
    "Forecast",
    "FrameReview",
    "FreezeRecord",
    "FreezeRef",
    "FrozenItem",
    "Hypothesis",
    "HypothesisRef",
    "IntervalCustody",
    "ModelUpdateProposal",
    "OpeningRecord",
    "OutcomeRef",
    "OwnCost",
    "Parent",
    "ProtocolFrame",
    "RecordError",
    "ReplayCapsule",
    "ReplicationBundle",
    "Request",
    "RightsGrant",
    "RoleAssignment",
    "SourceCoordinate",
    "StatementRef",
    "Unavailability",
    "VerdictRef",
]

type RefusalCode = (
    StrictJsonCode
    | Literal[
        "companion_mismatch",
        "cross_role_lineage_overlap",
        "duplicate_member",
        "duplicate_occurrence",
        "edge_payload_mismatch",
        "edge_to_itself",
        "empty_set",
        "empty_text",
        "endpoint_digest_mismatch",
        "endpoint_kind_mismatch",
        "field_state_mismatch",
        "invalid_value",
        "missing_field",
        "not_exactly_one",
        "not_regular_file",
        "not_single_link",
        "number_not_exact",
        "receipt_mismatch",
        "record_exists",
        "record_not_canonical",
        "reference_mismatch",
        "unexpected_field",
        "unknown_kind",
        "wrong_schema",
        "wrong_type",
    ]
)

type AnchorTier = Literal[
    "author_clock", "same_host_hub_sequence", "isolated_internal_anchor", "external_independent"
]
type Basis = Literal[
    "blocked_missing_source",
    "conditional_recomputation",
    "historical_as_reported",
    "independently_verified",
]
type AncestryRole = Literal["calibration", "training", "test", "evaluation"]
type AdmissionStatus = Literal["admitted", "refused", "pending", "not_submitted"]
type PendingReason = Literal["awaiting_opening", "awaiting_review", "awaiting_domain_verdict"]
type Ground = Literal[
    "target_data_present",
    "custody_invalid",
    "custody_stale_without_existence_anchor",
    "custody_unavailable_at_admission",
    "withdrawn_active",
    "custody_digest_mismatch",
    "attempt_identity_mismatch",
    "use_not_covered_by_rights",
    "cohort_accounting_mismatch",
    "replay_not_reproduced",
]
type ClaimReference = Literal["simulator", "physical"]
type Strength = Literal[
    "feasibility",
    "internal_development",
    "development_comparison",
    "prospective_single_vendor",
    "prospective_confirmed",
]
type Verdict = Literal["CLEAR", "CHANGES_REQUESTED"]
type DomainAnswer = Literal["accepted", "declined", "deferred"]
type ModelAnswer = Literal["accepted", "rejected", "deferred"]
type DispositionKind = Literal["withdrawn", "restored", "superseded"]

#: What proves an order in time, from the anchor that proves least to the one that proves most.
ANCHOR_TIERS: tuple[AnchorTier, ...] = (
    "author_clock",
    "same_host_hub_sequence",
    "isolated_internal_anchor",
    "external_independent",
)
#: What a loop can say about a submission.
ADMISSION_STATUSES: tuple[AdmissionStatus, ...] = (
    "admitted",
    "refused",
    "pending",
    "not_submitted",
)
#: The grounds of a refusal, in the order in which the gates look at a submission.
GROUNDS: tuple[Ground, ...] = (
    "target_data_present",
    "custody_invalid",
    "custody_stale_without_existence_anchor",
    "custody_unavailable_at_admission",
    "withdrawn_active",
    "custody_digest_mismatch",
    "attempt_identity_mismatch",
    "use_not_covered_by_rights",
    "cohort_accounting_mismatch",
    "replay_not_reproduced",
)
#: What a claim may be about.
CLAIM_REFERENCES: tuple[ClaimReference, ...] = ("simulator", "physical")
#: The strengths of a claim, from the weakest to the strongest.
STRENGTHS: tuple[Strength, ...] = (
    "feasibility",
    "internal_development",
    "development_comparison",
    "prospective_single_vendor",
    "prospective_confirmed",
)


class RecordError(ValueError):
    """Refusal of a record, of an edge between records or of a record file, with a stable code.

    Parameters
    ----------
    code : RefusalCode
        Stable refusal code.
    detail : str
        Bounded context that names the place, never the refused content.

    Examples
    --------
    >>> error = RecordError("empty_set", "payload.members has no member")
    >>> error.code
    'empty_set'
    >>> str(error)
    'empty_set: payload.members has no member'
    """

    def __init__(self, code: RefusalCode, detail: str) -> None:
        super().__init__(code, detail)
        self.code: RefusalCode = code
        self.detail = detail

    def __str__(self) -> str:
        """Return the code and the detail in one line."""
        return f"{self.code}: {self.detail}"


@dataclass(frozen=True, slots=True)
class DomainRecord:
    """A record of another owner, by the digest of its canonical form and of its exact bytes."""

    owner: str
    schema_id: str
    canonical_sha256: str
    full_byte_sha256: str


@dataclass(frozen=True, slots=True)
class Anchor:
    """A point in an ordering, given as older than the record naming it; its age is not checked."""

    tier: AnchorTier
    reference_sha256: str


@dataclass(frozen=True, slots=True)
class ReplayCapsule:
    """What a later run needs to repeat a frame: environment, build date and schema version."""

    environment_kind: Literal["wheelhouse", "container"]
    environment_sha256: str
    source_date_epoch: int
    schema_version: str


@dataclass(frozen=True, slots=True)
class FrozenItem:
    """One named artefact that a freeze fixes."""

    name: str
    sha256: str


@dataclass(frozen=True, slots=True)
class RoleAssignment:
    """The opaque roles that author, execute, keep and evaluate a frozen frame."""

    author: str
    executor: str
    custodian: str
    evaluator: str


@dataclass(frozen=True, slots=True)
class Parent:
    """One source an attempt descends from, and what it was used for.

    ``parent_sha256`` is the canonical digest under which its owner keeps the source.
    """

    role: AncestryRole
    parent_sha256: str
    parent_owner: str


@dataclass(frozen=True, slots=True)
class SourceCoordinate:
    """The exact place of a value in its source, as named parts in ascending order of their names."""

    parts: tuple[tuple[str, str | int], ...]


@dataclass(frozen=True, slots=True)
class StatementRef:
    """A statement of another outcome: the digest of its node, the predicate and the coordinate."""

    outcome_sha256: str
    predicate: str
    source_coordinate: SourceCoordinate


@dataclass(frozen=True, slots=True)
class BasisStatement:
    """What a statement about one value rests on, and the statements it is derived from.

    The basis belongs to the verifier that admits the value, not to its producer; who wrote the
    record is not checked here. ``reason`` says what the basis rests on or what is missing. The
    digest of the verifier's receipt stands in ``verification_sha256`` for a basis that was
    verified independently, and only there.
    """

    predicate: str
    source_coordinate: SourceCoordinate
    basis: Basis
    reason: str
    verification_sha256: str | None
    derived_from: tuple[StatementRef, ...]


@dataclass(frozen=True, slots=True)
class Unavailability:
    """Why a domain gives no value, in its own word, and its diagnostics, which are never a value."""

    reason_code: str
    diagnostics: DomainRecord | None


@dataclass(frozen=True, slots=True)
class IntervalCustody:
    """What one delivered interval is bound to, so that equal coverage never merges two deliveries."""

    delivered_subject_sha256: str
    semantic_calibration_sha256: str
    issued_artifact_sha256: str


@dataclass(frozen=True, slots=True)
class Attestation:
    """A digest that a named role vouches for and the verifier did not recompute."""

    sha256: str
    attesting_role_id: str
    signed: bool


@dataclass(frozen=True, slots=True)
class Ceiling:
    """The strongest claim the procedure and custody support, and what it refers to."""

    reference: ClaimReference
    strength: Strength


@dataclass(frozen=True, slots=True)
class OwnCost:
    """One resource spent by this group, as an exact decimal quantity in a unit."""

    resource: str
    quantity: str
    unit: str


@dataclass(frozen=True, slots=True)
class Hypothesis:
    """A statement to be tested; its state follows from the graph and is never stored."""

    kind: ClassVar[str] = "hypothesis"
    statement: str
    scope: str
    origin: str


@dataclass(frozen=True, slots=True)
class HypothesisRef:
    """A hypothesis that a domain keeps."""

    kind: ClassVar[str] = "hypothesis_ref"
    record: DomainRecord


@dataclass(frozen=True, slots=True)
class ProtocolFrame:
    """One version of a protocol, by digest, with the verdicts it cites and its replay capsule."""

    kind: ClassVar[str] = "protocol_frame"
    version: str
    text_sha256: str
    domain_choices_sha256: str
    verdict_sha256s: tuple[str, ...]
    replay_capsule: ReplayCapsule


@dataclass(frozen=True, slots=True)
class FreezeRecord:
    """The freeze of a frame, chained to the freeze before it."""

    kind: ClassVar[str] = "freeze_record"
    frame_sha256: str
    previous_freeze_sha256: str | None
    frozen_items: tuple[FrozenItem, ...]
    owner_word_sha256: str
    role_assignment: RoleAssignment


@dataclass(frozen=True, slots=True)
class FreezeRef:
    """The freeze evidence that a domain keeps."""

    kind: ClassVar[str] = "freeze_ref"
    record: DomainRecord


@dataclass(frozen=True, slots=True)
class FrameReview:
    """A group's review of a protocol frame; it judges the protocol, not a result."""

    kind: ClassVar[str] = "frame_review"
    frame_sha256: str
    verdict: Verdict
    points: tuple[str, ...]
    reviewer_role_id: str


@dataclass(frozen=True, slots=True)
class Forecast:
    """A frozen set of forecasts under a frame."""

    kind: ClassVar[str] = "forecast"
    frame_sha256: str
    forecast_count: int
    forecast_set_sha256: str
    author_role_id: str


@dataclass(frozen=True, slots=True)
class OpeningRecord:
    """The first opening of outcomes, with the older registration head that covers the forecast."""

    kind: ClassVar[str] = "opening_record"
    forecast_sha256: str
    outcome_sha256s: tuple[str, ...]
    custodian_role_id: str
    anchor: Anchor


@dataclass(frozen=True, slots=True)
class Request:
    """A question to a domain under a frame."""

    kind: ClassVar[str] = "request"
    frame_sha256: str
    question: str
    requested_adapter: str
    expected_result_type: str


@dataclass(frozen=True, slots=True)
class DomainDecision:
    """A domain's answer to a request."""

    kind: ClassVar[str] = "domain_decision"
    request_sha256: str
    decision: DomainAnswer
    reason: str
    owner_role_id: str


@dataclass(frozen=True, slots=True)
class AttemptRef:
    """One attempt that a domain keeps, with its ancestry and its unit of independence."""

    kind: ClassVar[str] = "attempt_ref"
    record: DomainRecord
    attempt_id: str
    terminal_state: str
    ancestry: tuple[Parent, ...]
    independence_key: str | None
    independence_state: Literal["independence_unavailable"] | None


@dataclass(frozen=True, slots=True)
class OutcomeRef:
    """One outcome that a domain keeps, with its opening and what each statement about it rests on.

    An unavailable outcome is an outcome of its own: it is neither a missing value nor a failure.
    ``interval_custody`` is set when the outcome is a delivered interval.
    """

    kind: ClassVar[str] = "outcome_ref"
    record: DomainRecord
    holder: str
    rights_sha256: str
    opening_record_sha256: str | None
    unavailability: Unavailability | None
    interval_custody: IntervalCustody | None
    observation_basis: tuple[BasisStatement, ...]


@dataclass(frozen=True, slots=True)
class VerdictRef:
    """A domain's verdict in its own words, and where the words stand in the domain's record."""

    kind: ClassVar[str] = "verdict_ref"
    record: DomainRecord
    pointer: str
    verdict: str
    scope: str
    authority: str


@dataclass(frozen=True, slots=True)
class EvaluationRef:
    """A score, by the digests of the scorer and of its result."""

    kind: ClassVar[str] = "evaluation_ref"
    scorer_sha256: str
    metric: str
    result_sha256: str
    evaluator_role_id: str


@dataclass(frozen=True, slots=True)
class AdmissionReceipt:
    """The decision on a submission, with what was verified and what was only attested.

    A refusal states its ground and, in ``affected_sha256s``, the artefacts that the ground is about.
    ``submission_sha256`` and ``decided_utc`` say what was decided on and as of when, so that
    somebody else can decide on the same submission again.
    """

    kind: ClassVar[str] = "admission_receipt"
    submission_sha256: str | None
    decided_utc: str
    admission_status: AdmissionStatus
    pending_reason: PendingReason | None
    ground: Ground | None
    affected_sha256s: tuple[str, ...] | None
    ceiling: Ceiling | None
    verified_digests: tuple[str, ...]
    attested_digests: tuple[Attestation, ...]
    outward_verifiable: bool
    trust_policy_sha256: str


@dataclass(frozen=True, slots=True)
class ModelUpdateProposal:
    """A proposed model change and the admitted receipts it rests on."""

    kind: ClassVar[str] = "model_update_proposal"
    model: str
    model_version: str
    admitted_receipt_sha256s: tuple[str, ...]
    expected_effect: str
    validity_window_change: str


@dataclass(frozen=True, slots=True)
class Decision:
    """A domain's answer to a proposed model change."""

    kind: ClassVar[str] = "decision"
    proposal_sha256: str
    decision: ModelAnswer
    owner_role_id: str


@dataclass(frozen=True, slots=True)
class RightsGrant:
    """The use of one artefact that its rights authority permits."""

    kind: ClassVar[str] = "rights_grant"
    artifact_sha256: str
    derivative_scope: str
    permitted_use: str
    audience: str
    purpose: str
    approving_reference: str


@dataclass(frozen=True, slots=True)
class Disposition:
    """The withdrawal, restoration or replacement of an artefact."""

    kind: ClassVar[str] = "disposition"
    target_artifact_sha256: str
    disposition: DispositionKind
    reason_code: str
    effective_utc: str
    authority_reference: str
    replacement_artifact_sha256: str | None


@dataclass(frozen=True, slots=True)
class ReplicationBundle:
    """The records a third party needs to repeat a result."""

    kind: ClassVar[str] = "replication_bundle"
    member_sha256s: tuple[str, ...]
    environment_sha256: str
    release_decision_sha256: str | None


@dataclass(frozen=True, slots=True)
class CostRecord:
    """A cost: a domain's own ledger entry by reference, or what this group spent itself."""

    kind: ClassVar[str] = "cost_record"
    domain_spend: DomainRecord | None
    own_costs: tuple[OwnCost, ...] | None


type NodePayload = (
    AdmissionReceipt
    | AttemptRef
    | CostRecord
    | Decision
    | Disposition
    | DomainDecision
    | EvaluationRef
    | Forecast
    | FrameReview
    | FreezeRecord
    | FreezeRef
    | Hypothesis
    | HypothesisRef
    | ModelUpdateProposal
    | OpeningRecord
    | OutcomeRef
    | ProtocolFrame
    | ReplicationBundle
    | Request
    | RightsGrant
    | VerdictRef
)
