# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-ADMISSION — the closed form of record nodes
"""Read a node's payload from JSON values and turn it back into them.

One reader takes the members of a closed object by name. What it does not find, what has another
type or form, and what is left over are refused, so every kind states only its fields.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Hashable, Iterable
from dataclasses import astuple, fields, is_dataclass
from datetime import datetime
from typing import Literal, cast

from probantia_admission._strict_json import JsonValue, canonical_bytes
from probantia_admission.payload import (
    AdmissionReceipt,
    AdmissionStatus,
    AncestryRole,
    Anchor,
    AnchorTier,
    AttemptRef,
    Attestation,
    Basis,
    BasisStatement,
    Ceiling,
    ClaimReference,
    CostRecord,
    Decision,
    Disposition,
    DispositionKind,
    DomainAnswer,
    DomainDecision,
    DomainRecord,
    EvaluationRef,
    Forecast,
    FrameReview,
    FreezeRecord,
    FreezeRef,
    FrozenItem,
    Ground,
    Hypothesis,
    HypothesisRef,
    IntervalCustody,
    ModelAnswer,
    ModelUpdateProposal,
    NodePayload,
    OpeningRecord,
    OutcomeRef,
    OwnCost,
    Parent,
    PendingReason,
    ProtocolFrame,
    RecordError,
    ReplayCapsule,
    ReplicationBundle,
    Request,
    RightsGrant,
    RoleAssignment,
    SourceCoordinate,
    StatementRef,
    Strength,
    Unavailability,
    Verdict,
    VerdictRef,
)

_ANCHOR_TIERS: tuple[AnchorTier, ...] = (
    "author_clock",
    "same_host_hub_sequence",
    "isolated_internal_anchor",
    "external_independent",
)
_BASES: tuple[Basis, ...] = (
    "blocked_missing_source",
    "conditional_recomputation",
    "historical_as_reported",
    "independently_verified",
)
_ANCESTRY_ROLES: tuple[AncestryRole, ...] = ("calibration", "training", "test", "evaluation")
_STATUSES: tuple[AdmissionStatus, ...] = ("admitted", "refused", "pending", "not_submitted")
_PENDING_REASONS: tuple[PendingReason, ...] = (
    "awaiting_opening",
    "awaiting_review",
    "awaiting_domain_verdict",
)
_GROUNDS: tuple[Ground, ...] = (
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
_REFERENCES: tuple[ClaimReference, ...] = ("simulator", "physical")
_STRENGTHS: tuple[Strength, ...] = (
    "feasibility",
    "internal_development",
    "development_comparison",
    "prospective_single_vendor",
    "prospective_confirmed",
)
_VERDICTS: tuple[Verdict, ...] = ("CLEAR", "CHANGES_REQUESTED")
_DOMAIN_ANSWERS: tuple[DomainAnswer, ...] = ("accepted", "declined", "deferred")
_MODEL_ANSWERS: tuple[ModelAnswer, ...] = ("accepted", "rejected", "deferred")
_DISPOSITIONS: tuple[DispositionKind, ...] = ("withdrawn", "restored", "superseded")
_ENVIRONMENTS: tuple[Literal["wheelhouse", "container"], ...] = ("wheelhouse", "container")

_HEX64 = re.compile(r"[0-9a-f]{64}")
_ROLE = re.compile(r"role-[a-z0-9]{2,16}")
_OWNER = re.compile(r"[a-z][a-z0-9-]{0,63}")
_WORD = re.compile(r"[a-z][a-z0-9_]{0,63}")
_SCHEMA_NAME = re.compile(r"[a-z][a-z0-9_-]{0,63}(?:\.[a-z0-9][a-z0-9_-]{0,63}){1,7}")
# One spelling per quantity: no sign, no leading zero, no zero at the end of a fraction.
_QUANTITY = re.compile(r"(?:0|[1-9][0-9]{0,39})(?:\.[0-9]{0,39}[1-9])?")
# A day ends at 23:59:59. Python 3.14 also reads 24:00:00, a second spelling of the next midnight.
_UTC_SECOND = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T(?:[01][0-9]|2[0-3])(?::[0-5][0-9]){2}Z")
# RFC 6901: each part begins with a slash, and a tilde only opens the escapes of a tilde and a slash.
# No repetition gives anything back, so the longest pointer needs no more memory than its text.
_JSON_POINTER = re.compile(r"(?:/(?:[^/~]++|~[01])*+)*+")
# The characters that count as blank: the union of what Python's ``str.isspace`` and ECMAScript's
# ``\s`` treat as white space, so the JSON Schema and this module agree on which text is blank.
BLANK_CHARACTERS = (
    "\t\n\x0b\x0c\r\x1c\x1d\x1e\x1f \x85\xa0\u1680\u2000\u2001\u2002\u2003\u2004\u2005"
    "\u2006\u2007\u2008\u2009\u200a\u2028\u2029\u202f\u205f\u3000\ufeff"
)
_NOT_BLANK = re.compile("[^" + re.escape(BLANK_CHARACTERS) + "]")


_INDEPENDENCE_STATES: tuple[Literal["independence_unavailable"], ...] = (
    "independence_unavailable",
)


class Members:
    """The members of one closed object, taken by name; :meth:`close` refuses what is left.

    Parameters
    ----------
    value : JsonValue
        The value that must be an object.
    where : str
        The place of the object, for the detail of a refusal.

    Raises
    ------
    RecordError
        ``wrong_type`` when the value is no object.
    """

    def __init__(self, value: JsonValue, where: str) -> None:
        if not isinstance(value, dict):
            raise RecordError("wrong_type", f"{where} must be an object")
        self._left = dict(value)
        self._where = where

    def take(self, name: str) -> tuple[JsonValue, str]:
        if name not in self._left:
            raise RecordError("missing_field", f"{self._where} lacks {name}")
        return self._left.pop(name), f"{self._where}.{name}"

    def close(self) -> None:
        """Refuse a member that no reader has taken."""
        if self._left:
            raise RecordError("unexpected_field", f"{self._where} has an unexpected field")

    def _is_null(self, name: str) -> bool:
        """Report whether the member is null, and take it when it is."""
        if name in self._left and self._left[name] is None:
            del self._left[name]
            return True
        return False

    def maybe[T](self, name: str, read: Callable[[str], T]) -> T | None:
        """Return ``None`` for a null member and what the reader makes of any other."""
        return None if self._is_null(name) else read(name)

    def maybe_choice[T: str](self, name: str, options: tuple[T, ...]) -> T | None:
        """Return ``None`` for a null member and one of a closed list of words otherwise."""
        return None if self._is_null(name) else self.choice(name, options)

    def text(self, name: str) -> str:
        """Return a string that is not blank."""
        return _text(*self.take(name))

    def matching(self, name: str, pattern: re.Pattern[str]) -> str:
        """Return a string of the given form."""
        return _matching(*self.take(name), pattern)

    def digest(self, name: str) -> str:
        """Return a SHA-256 in lowercase hexadecimal."""
        return self.matching(name, _HEX64)

    def role(self, name: str) -> str:
        """Return an opaque role identifier."""
        return self.matching(name, _ROLE)

    def choice[T: str](self, name: str, options: tuple[T, ...]) -> T:
        """Return the member as one of a closed list of words."""
        value, where = self.take(name)
        if not isinstance(value, str):
            raise RecordError("wrong_type", f"{where} must be a string")
        for option in options:
            if value == option:
                return option
        raise RecordError("invalid_value", f"{where} is none of: {', '.join(options)}")

    def flag(self, name: str) -> bool:
        """Return a boolean."""
        value, where = self.take(name)
        if not isinstance(value, bool):
            raise RecordError("wrong_type", f"{where} must be a boolean")
        return value

    def count(self, name: str, minimum: int) -> int:
        """Return an integer that is not below the minimum."""
        value, where = self.take(name)
        if type(value) is not int:
            raise RecordError("wrong_type", f"{where} must be an integer")
        if value < minimum:
            raise RecordError("invalid_value", f"{where} is below {minimum}")
        return value

    def part[T](self, name: str, read: Callable[[JsonValue, str], T]) -> T:
        """Return what a reader makes of the member and its place."""
        return read(*self.take(name))

    def texts(self, name: str) -> tuple[str, ...]:
        """Return an array of texts in the order received."""
        value, where = self.take(name)
        return tuple(_text(item, f"{where}[{at}]") for at, item in enumerate(_array(value, where)))

    def members[T](
        self, name: str, read: Callable[[JsonValue, str], T], *, minimum: int = 0
    ) -> tuple[T, ...]:
        """Return a set in the order of its canonical bytes and refuse a repeated member."""
        value, where = self.take(name)
        items = _array(value, where)
        if len(items) < minimum:
            raise RecordError("empty_set", f"{where} has no member")
        found = {
            canonical_bytes(item): read(item, f"{where}[{at}]") for at, item in enumerate(items)
        }
        if len(found) != len(items):
            raise RecordError("duplicate_member", f"{where} repeats a member")
        return tuple(found[key] for key in sorted(found))


def _array(value: JsonValue, where: str) -> list[JsonValue]:
    if not isinstance(value, list):
        raise RecordError("wrong_type", f"{where} must be an array")
    return value


def _text(value: JsonValue, where: str) -> str:
    if not isinstance(value, str):
        raise RecordError("wrong_type", f"{where} must be a string")
    if _NOT_BLANK.search(value) is None:
        raise RecordError("empty_text", f"{where} is blank")
    return value


def _matching(value: JsonValue, where: str, pattern: re.Pattern[str]) -> str:
    if not isinstance(value, str):
        raise RecordError("wrong_type", f"{where} must be a string")
    if pattern.fullmatch(value) is None:
        raise RecordError("invalid_value", f"{where} has an invalid form")
    return value


def _digest(value: JsonValue, where: str) -> str:
    return _matching(value, where, _HEX64)


def _utc_second(value: JsonValue, where: str) -> str:
    text = _matching(value, where, _UTC_SECOND)
    try:
        datetime.fromisoformat(text)
    except ValueError:
        raise RecordError("invalid_value", f"{where} is not a time of the calendar") from None
    return text


def _once(keys: Iterable[Hashable], where: str) -> None:
    """Refuse a set that names one thing twice under members that differ."""
    listed = list(keys)
    if len(set(listed)) != len(listed):
        raise RecordError("duplicate_occurrence", f"{where} names one thing twice")


def _exactly_one(first: object, second: object, where: str) -> None:
    if (first is None) == (second is None):
        raise RecordError(
            "not_exactly_one", f"{where} needs one of two fields and null in the other"
        )


def _applies(value: object, expected: bool, where: str) -> None:
    """Refuse a value where the field does not apply, and null where it does."""
    if (value is not None) != expected:
        raise RecordError("field_state_mismatch", f"{where} does not agree with the state")


def domain_record(value: JsonValue, where: str) -> DomainRecord:
    """Read a reference to a record of another owner."""
    entry = Members(value, where)
    record = DomainRecord(
        owner=entry.matching("owner", _OWNER),
        schema_id=entry.matching("schema_id", _SCHEMA_NAME),
        canonical_sha256=entry.digest("canonical_sha256"),
        full_byte_sha256=entry.digest("full_byte_sha256"),
    )
    entry.close()
    return record


def anchor(value: JsonValue, where: str) -> Anchor:
    """Read an anchor: its tier and the digest of its reference."""
    entry = Members(value, where)
    found = Anchor(
        tier=entry.choice("tier", _ANCHOR_TIERS),
        reference_sha256=entry.digest("reference_sha256"),
    )
    entry.close()
    return found


def _replay_capsule(value: JsonValue, where: str) -> ReplayCapsule:
    entry = Members(value, where)
    capsule = ReplayCapsule(
        environment_kind=entry.choice("environment_kind", _ENVIRONMENTS),
        environment_sha256=entry.digest("environment_sha256"),
        source_date_epoch=entry.count("source_date_epoch", 0),
        schema_version=entry.text("schema_version"),
    )
    entry.close()
    return capsule


def _frozen_item(value: JsonValue, where: str) -> FrozenItem:
    entry = Members(value, where)
    item = FrozenItem(name=entry.text("name"), sha256=entry.digest("sha256"))
    entry.close()
    return item


def _role_assignment(value: JsonValue, where: str) -> RoleAssignment:
    entry = Members(value, where)
    roles = RoleAssignment(
        author=entry.role("author"),
        executor=entry.role("executor"),
        custodian=entry.role("custodian"),
        evaluator=entry.role("evaluator"),
    )
    entry.close()
    return roles


def _parent(value: JsonValue, where: str) -> Parent:
    entry = Members(value, where)
    parent = Parent(
        role=entry.choice("role", _ANCESTRY_ROLES),
        parent_sha256=entry.digest("parent_sha256"),
        parent_owner=entry.matching("parent_owner", _OWNER),
    )
    entry.close()
    return parent


def _source_coordinate(value: JsonValue, where: str) -> SourceCoordinate:
    if not isinstance(value, dict):
        raise RecordError("wrong_type", f"{where} must be an object")
    if not value:
        raise RecordError("empty_set", f"{where} has no member")
    return SourceCoordinate(
        tuple((_word(name, where), _coordinate(value[name], where)) for name in sorted(value))
    )


def _word(name: str, where: str) -> str:
    if _WORD.fullmatch(name) is None:
        raise RecordError("invalid_value", f"{where} has a name of an invalid form")
    return name


def _coordinate(value: JsonValue, where: str) -> str | int:
    if type(value) is int:
        return value
    return _text(value, f"a part of {where}")


def _statement_ref(value: JsonValue, where: str) -> StatementRef:
    entry = Members(value, where)
    cited = StatementRef(
        outcome_sha256=entry.digest("outcome_sha256"),
        predicate=entry.matching("predicate", _WORD),
        source_coordinate=entry.part("source_coordinate", _source_coordinate),
    )
    entry.close()
    return cited


def _basis_statement(value: JsonValue, where: str) -> BasisStatement:
    entry = Members(value, where)
    statement = BasisStatement(
        predicate=entry.matching("predicate", _WORD),
        source_coordinate=entry.part("source_coordinate", _source_coordinate),
        basis=entry.choice("basis", _BASES),
        reason=entry.text("reason"),
        verification_sha256=entry.maybe("verification_sha256", entry.digest),
        derived_from=entry.members("derived_from", _statement_ref),
    )
    entry.close()
    verified = statement.basis == "independently_verified"
    _applies(statement.verification_sha256, verified, f"{where}.verification_sha256")
    return statement


def _unavailability(value: JsonValue, where: str) -> Unavailability:
    entry = Members(value, where)
    unavailability = Unavailability(
        reason_code=entry.matching("reason_code", _WORD),
        diagnostics=entry.maybe("diagnostics", lambda name: entry.part(name, domain_record)),
    )
    entry.close()
    return unavailability


def _interval_custody(value: JsonValue, where: str) -> IntervalCustody:
    entry = Members(value, where)
    custody = IntervalCustody(
        delivered_subject_sha256=entry.digest("delivered_subject_sha256"),
        semantic_calibration_sha256=entry.digest("semantic_calibration_sha256"),
        issued_artifact_sha256=entry.digest("issued_artifact_sha256"),
    )
    entry.close()
    _once(astuple(custody), where)
    return custody


def _attestation(value: JsonValue, where: str) -> Attestation:
    entry = Members(value, where)
    attestation = Attestation(
        sha256=entry.digest("sha256"),
        attesting_role_id=entry.role("attesting_role_id"),
        signed=entry.flag("signed"),
    )
    entry.close()
    return attestation


def _ceiling(value: JsonValue, where: str) -> Ceiling:
    entry = Members(value, where)
    ceiling = Ceiling(
        reference=entry.choice("reference", _REFERENCES),
        strength=entry.choice("strength", _STRENGTHS),
    )
    entry.close()
    return ceiling


def _own_cost(value: JsonValue, where: str) -> OwnCost:
    entry = Members(value, where)
    cost = OwnCost(
        resource=entry.text("resource"),
        quantity=entry.matching("quantity", _QUANTITY),
        unit=entry.text("unit"),
    )
    entry.close()
    return cost


def _hypothesis(entry: Members, _: str) -> Hypothesis:
    return Hypothesis(
        statement=entry.text("statement"), scope=entry.text("scope"), origin=entry.text("origin")
    )


def _hypothesis_ref(entry: Members, _: str) -> HypothesisRef:
    return HypothesisRef(record=entry.part("record", domain_record))


def _protocol_frame(entry: Members, _: str) -> ProtocolFrame:
    return ProtocolFrame(
        version=entry.text("version"),
        text_sha256=entry.digest("text_sha256"),
        domain_choices_sha256=entry.digest("domain_choices_sha256"),
        verdict_sha256s=entry.members("verdict_sha256s", _digest),
        replay_capsule=entry.part("replay_capsule", _replay_capsule),
    )


def _freeze_record(entry: Members, where: str) -> FreezeRecord:
    frozen_items = entry.members("frozen_items", _frozen_item, minimum=1)
    _once((item.name for item in frozen_items), f"{where}.frozen_items")
    _once((item.sha256 for item in frozen_items), f"{where}.frozen_items")
    return FreezeRecord(
        frame_sha256=entry.digest("frame_sha256"),
        previous_freeze_sha256=entry.maybe("previous_freeze_sha256", entry.digest),
        frozen_items=frozen_items,
        owner_word_sha256=entry.digest("owner_word_sha256"),
        role_assignment=entry.part("role_assignment", _role_assignment),
    )


def _freeze_ref(entry: Members, _: str) -> FreezeRef:
    return FreezeRef(record=entry.part("record", domain_record))


def _frame_review(entry: Members, _: str) -> FrameReview:
    return FrameReview(
        frame_sha256=entry.digest("frame_sha256"),
        verdict=entry.choice("verdict", _VERDICTS),
        points=entry.texts("points"),
        reviewer_role_id=entry.role("reviewer_role_id"),
    )


def _forecast(entry: Members, _: str) -> Forecast:
    return Forecast(
        frame_sha256=entry.digest("frame_sha256"),
        forecast_count=entry.count("forecast_count", 1),
        forecast_set_sha256=entry.digest("forecast_set_sha256"),
        author_role_id=entry.role("author_role_id"),
    )


def _opening_record(entry: Members, _: str) -> OpeningRecord:
    return OpeningRecord(
        forecast_sha256=entry.digest("forecast_sha256"),
        outcome_sha256s=entry.members("outcome_sha256s", _digest, minimum=1),
        custodian_role_id=entry.role("custodian_role_id"),
        anchor=entry.part("anchor", anchor),
    )


def _request(entry: Members, _: str) -> Request:
    return Request(
        frame_sha256=entry.digest("frame_sha256"),
        question=entry.text("question"),
        requested_adapter=entry.text("requested_adapter"),
        expected_result_type=entry.text("expected_result_type"),
    )


def _domain_decision(entry: Members, _: str) -> DomainDecision:
    return DomainDecision(
        request_sha256=entry.digest("request_sha256"),
        decision=entry.choice("decision", _DOMAIN_ANSWERS),
        reason=entry.text("reason"),
        owner_role_id=entry.role("owner_role_id"),
    )


def _attempt_ref(entry: Members, where: str) -> AttemptRef:
    attempt = AttemptRef(
        record=entry.part("record", domain_record),
        attempt_id=entry.text("attempt_id"),
        terminal_state=entry.text("terminal_state"),
        ancestry=entry.members("ancestry", _parent),
        independence_key=entry.maybe("independence_key", entry.digest),
        independence_state=entry.maybe_choice("independence_state", _INDEPENDENCE_STATES),
    )
    _exactly_one(attempt.independence_key, attempt.independence_state, where)
    used = {(parent.parent_sha256, parent.role) for parent in attempt.ancestry}
    if len({sha256 for sha256, _ in used}) != len(used):
        raise RecordError(
            "cross_role_lineage_overlap", f"{where}.ancestry uses one parent in two roles"
        )
    parents = [parent.parent_sha256 for parent in attempt.ancestry]
    _once(parents, f"{where}.ancestry")
    if {attempt.record.canonical_sha256, attempt.record.full_byte_sha256} & set(parents):
        raise RecordError("duplicate_occurrence", f"{where}.ancestry names the attempt itself")
    return attempt


def _outcome_ref(entry: Members, where: str) -> OutcomeRef:
    outcome = OutcomeRef(
        record=entry.part("record", domain_record),
        holder=entry.matching("holder", _OWNER),
        rights_sha256=entry.digest("rights_sha256"),
        opening_record_sha256=entry.maybe("opening_record_sha256", entry.digest),
        unavailability=entry.maybe(
            "unavailability", lambda name: entry.part(name, _unavailability)
        ),
        interval_custody=entry.maybe(
            "interval_custody", lambda name: entry.part(name, _interval_custody)
        ),
        observation_basis=entry.members("observation_basis", _basis_statement, minimum=1),
    )
    statements = ((said.predicate, said.source_coordinate) for said in outcome.observation_basis)
    _once(statements, f"{where}.observation_basis")
    if outcome.unavailability is not None:
        _applies(outcome.interval_custody, False, f"{where}.interval_custody")
    return outcome


def _verdict_ref(entry: Members, _: str) -> VerdictRef:
    return VerdictRef(
        record=entry.part("record", domain_record),
        pointer=entry.matching("pointer", _JSON_POINTER),
        verdict=entry.text("verdict"),
        scope=entry.text("scope"),
        authority=entry.text("authority"),
    )


def _evaluation_ref(entry: Members, _: str) -> EvaluationRef:
    return EvaluationRef(
        scorer_sha256=entry.digest("scorer_sha256"),
        metric=entry.text("metric"),
        result_sha256=entry.digest("result_sha256"),
        evaluator_role_id=entry.role("evaluator_role_id"),
    )


def _admission_receipt(entry: Members, where: str) -> AdmissionReceipt:
    receipt = AdmissionReceipt(
        submission_sha256=entry.maybe("submission_sha256", entry.digest),
        decided_utc=entry.part("decided_utc", _utc_second),
        admission_status=entry.choice("admission_status", _STATUSES),
        pending_reason=entry.maybe_choice("pending_reason", _PENDING_REASONS),
        ground=entry.maybe_choice("ground", _GROUNDS),
        affected_sha256s=entry.maybe(
            "affected_sha256s", lambda name: entry.members(name, _digest, minimum=1)
        ),
        ceiling=entry.maybe("ceiling", lambda name: entry.part(name, _ceiling)),
        verified_digests=entry.members("verified_digests", _digest),
        attested_digests=entry.members("attested_digests", _attestation),
        outward_verifiable=entry.flag("outward_verifiable"),
        trust_policy_sha256=entry.digest("trust_policy_sha256"),
    )
    status = receipt.admission_status
    submitted = status != "not_submitted"
    _applies(receipt.submission_sha256, submitted, f"{where}.submission_sha256")
    _applies(receipt.pending_reason, status == "pending", f"{where}.pending_reason")
    _applies(receipt.ground, status == "refused", f"{where}.ground")
    _applies(receipt.affected_sha256s, status == "refused", f"{where}.affected_sha256s")
    _applies(receipt.ceiling, status == "admitted", f"{where}.ceiling")
    attested = [attestation.sha256 for attestation in receipt.attested_digests]
    _once([*receipt.verified_digests, *attested], f"{where}.attested_digests")
    return receipt


def _model_update_proposal(entry: Members, _: str) -> ModelUpdateProposal:
    return ModelUpdateProposal(
        model=entry.text("model"),
        model_version=entry.text("model_version"),
        admitted_receipt_sha256s=entry.members("admitted_receipt_sha256s", _digest, minimum=1),
        expected_effect=entry.text("expected_effect"),
        validity_window_change=entry.text("validity_window_change"),
    )


def _decision(entry: Members, _: str) -> Decision:
    return Decision(
        proposal_sha256=entry.digest("proposal_sha256"),
        decision=entry.choice("decision", _MODEL_ANSWERS),
        owner_role_id=entry.role("owner_role_id"),
    )


def _rights_grant(entry: Members, _: str) -> RightsGrant:
    return RightsGrant(
        artifact_sha256=entry.digest("artifact_sha256"),
        derivative_scope=entry.text("derivative_scope"),
        permitted_use=entry.text("permitted_use"),
        audience=entry.text("audience"),
        purpose=entry.text("purpose"),
        approving_reference=entry.text("approving_reference"),
    )


def _disposition(entry: Members, where: str) -> Disposition:
    disposition = Disposition(
        target_artifact_sha256=entry.digest("target_artifact_sha256"),
        disposition=entry.choice("disposition", _DISPOSITIONS),
        reason_code=entry.matching("reason_code", _WORD),
        effective_utc=entry.part("effective_utc", _utc_second),
        authority_reference=entry.text("authority_reference"),
        replacement_artifact_sha256=entry.maybe("replacement_artifact_sha256", entry.digest),
    )
    replacement = disposition.replacement_artifact_sha256
    superseded = disposition.disposition == "superseded"
    _applies(replacement, superseded, f"{where}.replacement_artifact_sha256")
    _once([disposition.target_artifact_sha256, replacement], where)
    return disposition


def _replication_bundle(entry: Members, _: str) -> ReplicationBundle:
    return ReplicationBundle(
        member_sha256s=entry.members("member_sha256s", _digest, minimum=1),
        environment_sha256=entry.digest("environment_sha256"),
        release_decision_sha256=entry.maybe("release_decision_sha256", entry.digest),
    )


def _cost_record(entry: Members, where: str) -> CostRecord:
    cost = CostRecord(
        domain_spend=entry.maybe("domain_spend", lambda name: entry.part(name, domain_record)),
        own_costs=entry.maybe("own_costs", lambda name: entry.members(name, _own_cost, minimum=1)),
    )
    _exactly_one(cost.domain_spend, cost.own_costs, where)
    _once(((own.resource, own.unit) for own in cost.own_costs or ()), f"{where}.own_costs")
    return cost


_READERS: dict[str, Callable[[Members, str], NodePayload]] = {
    "admission_receipt": _admission_receipt,
    "attempt_ref": _attempt_ref,
    "cost_record": _cost_record,
    "decision": _decision,
    "disposition": _disposition,
    "domain_decision": _domain_decision,
    "evaluation_ref": _evaluation_ref,
    "forecast": _forecast,
    "frame_review": _frame_review,
    "freeze_record": _freeze_record,
    "freeze_ref": _freeze_ref,
    "hypothesis": _hypothesis,
    "hypothesis_ref": _hypothesis_ref,
    "model_update_proposal": _model_update_proposal,
    "opening_record": _opening_record,
    "outcome_ref": _outcome_ref,
    "protocol_frame": _protocol_frame,
    "replication_bundle": _replication_bundle,
    "request": _request,
    "rights_grant": _rights_grant,
    "verdict_ref": _verdict_ref,
}


def read_payload(kind: JsonValue, value: JsonValue) -> NodePayload:
    """Return the payload of a node of the given kind.

    Parameters
    ----------
    kind : JsonValue
        The node kind as received.
    value : JsonValue
        The payload as received.

    Returns
    -------
    NodePayload
        The typed payload, whose sets stand in canonical order.

    Raises
    ------
    RecordError
        ``unknown_kind``, or the refusal of the first field that does not hold.
    """
    reader = _READERS.get(kind) if isinstance(kind, str) else None
    if reader is None:
        raise RecordError(
            "unknown_kind", f"record.node_kind is none of: {', '.join(sorted(_READERS))}"
        )
    entry = Members(value, "record.payload")
    payload = reader(entry, "record.payload")
    entry.close()
    return payload


def document(value: object) -> JsonValue:
    """Return the JSON value of a payload or of a part of one.

    Parameters
    ----------
    value : object
        A payload class, a tuple of parts, or a JSON scalar.

    Returns
    -------
    JsonValue
        The value whose canonical bytes stand in the record.

    Raises
    ------
    RecordError
        ``wrong_type`` for any other value and ``duplicate_occurrence`` for a source coordinate
        that gives one name twice. Only an instance made by hand can hold either.
    """
    if value is None or isinstance(value, bool | int | str):
        return value
    if isinstance(value, tuple):
        return [document(item) for item in cast("tuple[object, ...]", value)]
    if isinstance(value, SourceCoordinate):
        _once((name for name, _ in value.parts), "a source coordinate")
        return {name: document(part) for name, part in value.parts}
    if is_dataclass(value) and not isinstance(value, type):
        return {field.name: document(getattr(value, field.name)) for field in fields(value)}
    raise RecordError("wrong_type", f"{type(value).__name__} has no place in a record")
