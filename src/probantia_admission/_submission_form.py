# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-ADMISSION — submissions as documents
"""Read a submission document member by member and refuse everything that it may not say.

The files that it names are read elsewhere. What follows from them or from other members is no
member of the document, so it cannot be stated differently.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import cast

from probantia_admission._named_files import file_member, file_name
from probantia_admission._record_form import Members, applies, once
from probantia_admission._strict_json import JsonValue, canonical_bytes, canonical_sha256
from probantia_admission.ceiling import (
    CUSTODIANS,
    EVALUATORS,
    OPENINGS,
    ORDERS,
    Opening,
    Procedure,
)
from probantia_admission.gates import (
    ARTIFACT_ROLES,
    ATTESTERS,
    ENVELOPE_STATES,
    STATEMENT_CHECKS,
    SUBMISSION_FORMS,
    ArtifactRole,
    Attester,
    Cohort,
    Envelope,
    Replay,
    RequestedUse,
    StatementCheck,
    SubmittedAs,
    rests_on_author_alone,
)
from probantia_admission.payload import ANCHOR_TIERS, CLAIM_REFERENCES, RecordError

__all__ = [
    "ListedArtifact",
    "Repair",
    "StatedAttestation",
    "SubmissionDocument",
    "document_sha256",
    "submission_document",
]

SCHEMA_ID = "probantia_admission.submission.v1"

# More targets than a study here will have, and few enough to be held in memory one by one.
MAX_TARGETS = 1_000_000


@dataclass(frozen=True, slots=True)
class StatedAttestation:
    """Who vouches for the digest of an artefact whose file is not submitted."""

    attested_by: Attester
    attesting_role_id: str
    signed: bool


@dataclass(frozen=True, slots=True)
class ListedArtifact:
    """One artefact as the document lists it, before its file is read."""

    name: str
    role: ArtifactRole
    sha256: str
    file: str | None
    attestation: StatedAttestation | None
    attempt_id: str | None
    carries_target_data: bool
    signed_statement: StatementCheck


def _attestation(value: JsonValue, where: str) -> StatedAttestation:
    entry = Members(value, where)
    attestation = StatedAttestation(
        attested_by=entry.choice("attested_by", ATTESTERS),
        attesting_role_id=entry.role("attesting_role_id"),
        signed=entry.flag("signed"),
    )
    entry.close()
    return attestation


def _listed(value: JsonValue, where: str) -> ListedArtifact:
    entry = Members(value, where)
    listed = ListedArtifact(
        name=entry.text("name"),
        role=entry.choice("role", ARTIFACT_ROLES),
        sha256=entry.digest("sha256"),
        file=entry.maybe("file", lambda name: file_member(entry, name)),
        attestation=entry.maybe("attestation", lambda name: entry.part(name, _attestation)),
        attempt_id=entry.maybe("attempt_id", entry.text),
        carries_target_data=entry.flag("carries_target_data"),
        signed_statement=entry.choice("signed_statement", STATEMENT_CHECKS),
    )
    entry.close()
    applies(listed.attestation, listed.file is None, f"{where}.attestation")
    return listed


def _hold_together(attestations: tuple[StatedAttestation, ...], envelope: Envelope) -> None:
    """Refuse an unsigned attestation beside an envelope, and one role as two different people."""
    if envelope.state != "no_envelope" and not all(one.signed for one in attestations):
        # Only as long as no envelope exists does the contract take an unsigned attestation.
        raise RecordError(
            "field_state_mismatch",
            "submission.artifacts has an unsigned attestation and an envelope",
        )
    spoken = {(one.attesting_role_id, one.attested_by) for one in attestations}
    if len({role for role, _ in spoken}) < len(spoken):
        raise RecordError(
            "field_state_mismatch",
            "submission.artifacts has one role as the author and as another person",
        )


def _envelope(value: JsonValue, where: str) -> Envelope:
    entry = Members(value, where)
    envelope = Envelope(
        state=entry.choice("state", ENVELOPE_STATES),
        sha256=entry.maybe("sha256", entry.digest),
        older_anchor=entry.maybe("older_anchor", entry.flag),
    )
    entry.close()
    return envelope


def _requested_use(value: JsonValue, where: str) -> RequestedUse:
    entry = Members(value, where)
    use = RequestedUse(
        derivative_scope=entry.text("derivative_scope"),
        permitted_use=entry.text("permitted_use"),
        audience=entry.text("audience"),
        purpose=entry.text("purpose"),
    )
    entry.close()
    return use


def _cohort(value: JsonValue, where: str) -> Cohort:
    entry = Members(value, where)
    cohort = Cohort(
        record_sha256=entry.digest("record_sha256"),
        enrolled=entry.count("enrolled", 0),
        observed=entry.count("observed", 0),
        missing_acquisition=entry.count("missing_acquisition", 0),
        candidate_abstained=entry.count("candidate_abstained", 0),
        excluded_by_protocol=entry.count("excluded_by_protocol", 0),
        scored_zero=entry.count("scored_zero", 0),
        paired=entry.count("paired", 0),
        without_reason=entry.count("without_reason", 0),
    )
    entry.close()
    return cohort


def _replay(value: JsonValue, where: str) -> Replay:
    entry = Members(value, where)
    replay = Replay(record_sha256=entry.digest("record_sha256"), agreed=entry.flag("agreed"))
    entry.close()
    return replay


def _openings(value: JsonValue, where: str) -> tuple[Opening, ...]:
    """Read how many targets had each opening."""
    entry = Members(value, where)
    counts = {opening: entry.count(opening, 0) for opening in OPENINGS}
    entry.close()
    if sum(counts.values()) > MAX_TARGETS:
        raise RecordError("invalid_value", f"{where} counts more than {MAX_TARGETS} targets")
    openings: list[Opening] = []
    for opening in OPENINGS:
        openings.extend(opening for _ in range(counts[opening]))
    return tuple(openings)


@dataclass(frozen=True, slots=True)
class Repair:
    """The files that show which refusal a submission repairs."""

    refusal: str
    refused: str
    refuses: str


def _repair(value: JsonValue, where: str) -> Repair:
    entry = Members(value, where)
    repair = Repair(
        refusal=file_member(entry, "refusal"),
        refused=file_member(entry, "refused"),
        refuses=file_member(entry, "refuses"),
    )
    entry.close()
    return repair


def _procedure(
    value: JsonValue, where: str, *, envelope_issued: bool, author_only: bool, changed_scorer: bool
) -> Procedure:
    """Read the procedure; three of its facts follow from the rest of the submission."""
    entry = Members(value, where)
    procedure = Procedure(
        reference=entry.choice("reference", CLAIM_REFERENCES),
        openings=entry.part("openings", _openings),
        anchor_tier=entry.choice("anchor_tier", ANCHOR_TIERS),
        chronology_order=entry.choice("chronology_order", ORDERS),
        evaluator=entry.choice("evaluator", EVALUATORS),
        custodian=entry.choice("custodian", CUSTODIANS),
        envelope_issued=envelope_issued,
        scores_attested_by_author_only=author_only,
        reanalysis_with_changed_scorer=changed_scorer,
    )
    entry.close()
    return procedure


@dataclass(frozen=True, slots=True)
class SubmissionDocument:
    """A submission document whose files have not been read."""

    artifacts: tuple[ListedArtifact, ...]
    subject: str
    dispositions: tuple[str, ...]
    grants: tuple[str, ...]
    repair: Repair | None
    attempt_id: str
    envelope: Envelope
    requested_use: RequestedUse
    cohort: Cohort
    submitted_as: SubmittedAs
    scorer_sha256: str
    frozen_scorer_sha256: str
    replay: Replay | None
    procedure: Procedure


def submission_document(value: JsonValue) -> SubmissionDocument:
    """Read every member of a submission document and refuse any other.

    Parameters
    ----------
    value : JsonValue
        The document as strict JSON gives it.

    Returns
    -------
    SubmissionDocument
        What it says, with its sets in canonical order. No file has been read.

    Raises
    ------
    RecordError
        For a member that is missing, unknown or of another form, with its place.
    """
    entry = Members(value, "submission")
    if entry.text("schema_id") != SCHEMA_ID:
        raise RecordError("wrong_schema", f"submission.schema_id is not {SCHEMA_ID}")
    artifacts = entry.members("artifacts", _listed, minimum=1)
    once((one.name for one in artifacts), "submission.artifacts.name")
    envelope = entry.part("envelope", _envelope)
    _hold_together(
        tuple(one.attestation for one in artifacts if one.attestation is not None), envelope
    )
    submitted_as: SubmittedAs = entry.choice("submitted_as", SUBMISSION_FORMS)
    scorer, frozen = entry.digest("scorer_sha256"), entry.digest("frozen_scorer_sha256")

    def procedure(part: JsonValue, where: str) -> Procedure:
        return _procedure(
            part,
            where,
            envelope_issued=envelope.state != "no_envelope",
            author_only=rests_on_author_alone(
                (one.role, None if one.attestation is None else one.attestation.attested_by)
                for one in artifacts
            ),
            changed_scorer=submitted_as == "reanalysis" and scorer != frozen,
        )

    stated = SubmissionDocument(
        artifacts=artifacts,
        subject=file_member(entry, "subject"),
        dispositions=entry.members("dispositions", file_name),
        grants=entry.members("grants", file_name),
        repair=entry.maybe("repairs", lambda name: entry.part(name, _repair)),
        attempt_id=entry.text("attempt_id"),
        envelope=envelope,
        requested_use=entry.part("requested_use", _requested_use),
        cohort=entry.part("cohort", _cohort),
        submitted_as=submitted_as,
        scorer_sha256=scorer,
        frozen_scorer_sha256=frozen,
        replay=entry.maybe("replay", lambda name: entry.part(name, _replay)),
        procedure=entry.part("procedure", procedure),
    )
    entry.close()
    return stated


def document_sha256(value: JsonValue) -> str:
    """Return the digest of a document that was read, with its three sets in canonical order."""
    ordered: dict[str, JsonValue] = {}
    for name, member in cast("dict[str, JsonValue]", value).items():
        ordered[name] = sorted(member, key=canonical_bytes) if isinstance(member, list) else member
    return canonical_sha256(ordered)
