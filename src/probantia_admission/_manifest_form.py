# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-ADMISSION — the form of an evidence manifest
"""Read an evidence manifest of another tool member by member, and refuse everything else.

The form is that of the JSON Schema ``evidence_manifest_toolkit.manifest.v1``, whose file has the
digest ``SCHEMA_SHA256``. The tool that seals such manifests is not needed here. Two rules of it
that no schema can state are held as well: a claim has an identifier of its own, and nobody
reproduces their own claim independently.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from typing import Literal, get_args

from probantia_admission._record_form import Members, applies, array, matching, once
from probantia_admission._strict_json import JsonValue
from probantia_admission.payload import RecordError

__all__ = ["BlobRef", "Claim", "Manifest", "Measurement", "Producer", "Validation"]

SCHEMA_ID = "evidence_manifest_toolkit.manifest.v1"
#: The SHA-256 of the schema file whose form is read here.
SCHEMA_SHA256 = "06028ae6f76b8be9ef313827ed384bb9412e75b04fb33365d572c7e784282f9d"
CANONICAL_PROFILE = "rfc8785-jcs-v1"

type DigestBasis = Literal["raw_bytes", "jcs_content"]
type Origin = Literal["architecture_only", "executed", "simulated", "measured"]
type Maturity = Literal["architecture_only", "executed", "simulated", "measured", "validated"]
type ValidationStatus = Literal["not_claimed", "reference_checked", "independently_reproduced"]
type StatedVerdict = Literal[
    "not_evaluated",
    "agree",
    "diverge",
    "inconclusive",
    "unsupported",
    "unclassifiable",
    "pass",
    "fail",
]

_BASES: tuple[DigestBasis, ...] = get_args(DigestBasis.__value__)
ORIGINS: tuple[Origin, ...] = get_args(Origin.__value__)
_MATURITIES: tuple[Maturity, ...] = get_args(Maturity.__value__)
_VALIDATIONS: tuple[ValidationStatus, ...] = get_args(ValidationStatus.__value__)
_VERDICTS: tuple[StatedVerdict, ...] = get_args(StatedVerdict.__value__)

# A text of a manifest is not empty; it may be blank, because its schema allows that.
_TEXT = re.compile(r"(?s).+")
_DIGEST = re.compile(r"sha256:[0-9a-f]{64}")
_LENGTH = re.compile(r"(?:0|[1-9][0-9]{0,255})")
_UTC = re.compile(r"([0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2})(?:\.[0-9]+)?Z")


@dataclass(frozen=True, slots=True)
class BlobRef:
    """Which bytes a manifest means, and whether they are the raw ones or their canonical form.

    Attributes
    ----------
    sha256 : str
        The SHA-256 of the bytes, without the prefix that the manifest writes before it.
    byte_length : int
        The number of the bytes.
    media_type : str
        What the producer calls them.
    digest_basis : DigestBasis
        ``raw_bytes`` for the bytes as they lie in the file, ``jcs_content`` for the RFC 8785 form
        of the JSON document in it.
    schema_id : str | None
        The schema that the producer names, or ``None``.
    """

    sha256: str
    byte_length: int
    media_type: str
    digest_basis: DigestBasis
    schema_id: str | None


@dataclass(frozen=True, slots=True)
class Producer:
    """The tool that sealed a manifest, its version, and who answers for it."""

    tool: str
    version: str
    principal: str


@dataclass(frozen=True, slots=True)
class Scope:
    """What a claim is about: its subject, the class of its inputs, the window and the conditions."""

    subject_sha256: str
    input_class: str
    observation_window: str
    conditions: BlobRef
    exclusions: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class Validation:
    """What the producer says about a check of the claim by somebody."""

    status: ValidationStatus
    record: BlobRef | None
    runner_id: str | None
    independent_of_producer: bool | None


@dataclass(frozen=True, slots=True)
class Measurement:
    """The four records without which no claim is a measured one."""

    target: BlobRef
    instrument: BlobRef
    acceptance_record: BlobRef
    uncertainty_record: BlobRef


@dataclass(frozen=True, slots=True)
class Claim:
    """One claim of a manifest in the words of its producer."""

    claim_id: str
    statement: str
    scope: Scope
    sources: tuple[BlobRef, ...]
    origin: Origin
    evidence_maturity: Maturity
    validation: Validation
    verdict: StatedVerdict
    limitations: tuple[str, ...]
    measurement: Measurement | None


@dataclass(frozen=True, slots=True)
class Manifest:
    """An evidence manifest whose form was checked and whose references were not."""

    producer: Producer
    created_at: str
    payload: BlobRef
    source: BlobRef
    environment: BlobRef
    claims: tuple[Claim, ...]
    derived_from: tuple[BlobRef, ...]


def _said(entry: Members, name: str) -> str:
    return entry.matching(name, _TEXT)


def _texts(entry: Members, name: str) -> tuple[str, ...]:
    value, where = entry.take(name)
    return tuple(
        matching(one, f"{where}[{at}]", _TEXT) for at, one in enumerate(array(value, where))
    )


def _prefixed(entry: Members, name: str) -> str:
    return entry.matching(name, _DIGEST).removeprefix("sha256:")


def _blob_ref(value: JsonValue, where: str) -> BlobRef:
    entry = Members(value, where)
    reference = BlobRef(
        sha256=_prefixed(entry, "digest"),
        byte_length=int(entry.matching("byte_length", _LENGTH)),
        media_type=_said(entry, "media_type"),
        digest_basis=entry.choice("digest_basis", _BASES),
        schema_id=entry.when_there("schema_id", lambda name: _said(entry, name)),
    )
    entry.close()
    return reference


def _blob_refs(value: JsonValue, where: str) -> tuple[BlobRef, ...]:
    return tuple(_blob_ref(one, f"{where}[{at}]") for at, one in enumerate(array(value, where)))


def _producer(value: JsonValue, where: str) -> Producer:
    entry = Members(value, where)
    producer = Producer(_said(entry, "tool"), _said(entry, "version"), _said(entry, "principal"))
    entry.close()
    return producer


def _scope(value: JsonValue, where: str) -> Scope:
    entry = Members(value, where)
    scope = Scope(
        subject_sha256=_prefixed(entry, "subject_digest"),
        input_class=_said(entry, "input_class"),
        observation_window=_said(entry, "observation_window"),
        conditions=entry.part("conditions_ref", _blob_ref),
        exclusions=_texts(entry, "exclusions"),
    )
    entry.close()
    return scope


def _validation(value: JsonValue, where: str) -> Validation:
    entry = Members(value, where)
    validation = Validation(
        status=entry.choice("status", _VALIDATIONS),
        record=entry.when_there("record_ref", lambda name: entry.part(name, _blob_ref)),
        runner_id=entry.when_there("runner_id", lambda name: _said(entry, name)),
        independent_of_producer=entry.when_there("independent_of_producer", entry.flag),
    )
    entry.close()
    checked = validation.status != "not_claimed"
    applies(validation.record, checked, f"{where}.record_ref")
    applies(validation.runner_id, checked, f"{where}.runner_id")
    if validation.status == "independently_reproduced":
        stated = validation.independent_of_producer is True
    else:
        stated = checked or validation.independent_of_producer is None
    if not stated:
        raise RecordError(
            "field_state_mismatch",
            f"{where}.independent_of_producer does not fit the status {validation.status}",
        )
    return validation


def _measurement(value: JsonValue, where: str) -> Measurement:
    entry = Members(value, where)
    measurement = Measurement(
        target=entry.part("target_ref", _blob_ref),
        instrument=entry.part("instrument_ref", _blob_ref),
        acceptance_record=entry.part("acceptance_record_ref", _blob_ref),
        uncertainty_record=entry.part("uncertainty_record_ref", _blob_ref),
    )
    entry.close()
    return measurement


def _hold_together(claim: Claim, where: str) -> None:
    """Refuse a claim whose words contradict each other."""
    applies(claim.measurement, claim.origin == "measured", f"{where}.measurement")
    reproduced = claim.validation.status == "independently_reproduced"
    if reproduced and claim.origin == "architecture_only":
        raise RecordError(
            "field_state_mismatch", f"{where} says that a claim without evidence was reproduced"
        )
    if claim.evidence_maturity != ("validated" if reproduced else claim.origin):
        raise RecordError(
            "field_state_mismatch",
            f"{where}.evidence_maturity does not follow from the origin and the validation",
        )
    if claim.origin == "architecture_only" and claim.verdict != "not_evaluated":
        raise RecordError(
            "field_state_mismatch", f"{where} has a verdict about a claim without evidence"
        )


def _claim(value: JsonValue, where: str) -> Claim:
    entry = Members(value, where)
    claim = Claim(
        claim_id=_said(entry, "claim_id"),
        statement=_said(entry, "statement"),
        scope=entry.part("scope", _scope),
        sources=entry.part("source_refs", _blob_refs),
        origin=entry.choice("origin", ORIGINS),
        evidence_maturity=entry.choice("evidence_maturity", _MATURITIES),
        validation=entry.part("validation", _validation),
        verdict=entry.choice("verdict", _VERDICTS),
        limitations=_texts(entry, "limitations"),
        measurement=entry.when_there("measurement", lambda name: entry.part(name, _measurement)),
    )
    entry.close()
    if not claim.sources:
        raise RecordError("empty_set", f"{where}.source_refs has no member")
    _hold_together(claim, where)
    return claim


def _claims(value: JsonValue, where: str) -> tuple[Claim, ...]:
    claims = tuple(_claim(one, f"{where}[{at}]") for at, one in enumerate(array(value, where)))
    if not claims:
        raise RecordError("empty_set", f"{where} has no member")
    once([claim.claim_id for claim in claims], where)
    return claims


def _utc(entry: Members, name: str) -> str:
    """Return a time in UTC as it is written. A leap second is refused, because no clock here has one."""
    written = entry.matching(name, _UTC)
    try:
        datetime.fromisoformat(written[: len("2026-12-30T00:00:00")])
    except ValueError:
        raise RecordError("invalid_value", f"manifest.{name} is no time of the calendar") from None
    return written


def _constant(entry: Members, name: str, word: str) -> None:
    if entry.matching(name, _TEXT) != word:
        raise RecordError("wrong_schema", f"manifest.{name} is not {word}")


def manifest_document(value: JsonValue) -> Manifest:
    """Return the manifest that a JSON value holds, after checking its whole form."""
    entry = Members(value, "manifest")
    _constant(entry, "schema_id", SCHEMA_ID)
    _constant(entry, "canonical_profile", CANONICAL_PROFILE)
    manifest = Manifest(
        producer=entry.part("producer", _producer),
        created_at=_utc(entry, "created_at"),
        payload=entry.part("payload_ref", _payload_ref),
        source=entry.part("source_ref", _blob_ref),
        environment=entry.part("environment_ref", _blob_ref),
        claims=entry.part("claims", _claims),
        derived_from=entry.part("derived_from", _blob_refs),
    )
    entry.close()
    for at, claim in enumerate(manifest.claims):
        own = claim.validation.runner_id == manifest.producer.principal
        if own and claim.validation.status == "independently_reproduced":
            raise RecordError(
                "field_state_mismatch",
                f"manifest.claims[{at}].validation.runner_id is the producer",
            )
    return manifest


def _payload_ref(value: JsonValue, where: str) -> BlobRef:
    reference = _blob_ref(value, where)
    if reference.schema_id is None:
        raise RecordError("missing_field", f"{where} lacks schema_id")
    return reference
