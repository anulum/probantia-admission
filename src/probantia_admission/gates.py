# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-ADMISSION — the ten gates of an admission
"""Decide whether a submission may support a claim, and say what stands in the way.

Ten gates look at a submission in a fixed order. The first gate that refuses decides, and its
ground names the artefacts it is about. A submission that passes all ten gets the ceiling of its
procedure. A refusal is no verdict on the result, and an admission is none either: both speak about
custody, identity, rights and counts, and the verdict of a domain is never read here.

What the facts of a submission say about each other is compared: digests, attempts, scorers, counts
and the requested use. The facts themselves are taken as stated. The reference page lists those that
nothing in this package can check, such as whether an artefact carries target values, the state of
the custody envelope, what the check of a signed statement gave and whether a replay agreed.

Examples
--------
>>> from dataclasses import replace
>>> scores = CitedArtifact(
...     role="evidence",
...     cited_sha256="a" * 64,
...     computed_sha256="a" * 64,
...     attested_by=None,
...     attempt_id="run-7",
...     disposition="active",
...     carries_target_data=False,
...     signed_statement="none",
... )
>>> def listed(role, digit):
...     sha256 = digit * 64
...     return replace(scores, role=role, cited_sha256=sha256, computed_sha256=sha256)
>>> use = RequestedUse("none", "evaluation", "internal", "forecast review")
>>> submission = Submission(
...     attempt_id="run-7",
...     judged=JudgedRecord(
...         sha256="d" * 64, disposition="active", attempt_id="run-7", scorer_sha256=None
...     ),
...     artifacts=(
...         scores,
...         listed("approval", "b"),
...         listed("envelope", "e"),
...         listed("counts", "c"),
...         listed("scorer", "5"),
...     ),
...     envelope=Envelope(state="verified", sha256="e" * 64, older_anchor=None),
...     requested_use=use,
...     grants=(
...         RightsGrant("a" * 64, "none", "evaluation", "internal", "forecast review", "b" * 64),
...     ),
...     cohort=Cohort(
...         record_sha256="c" * 64,
...         enrolled=2,
...         observed=1,
...         missing_acquisition=1,
...         candidate_abstained=0,
...         excluded_by_protocol=0,
...         scored_zero=0,
...         paired=1,
...         without_reason=0,
...     ),
...     submitted_as="original",
...     scorer_sha256="5" * 64,
...     frozen_scorer_sha256="5" * 64,
...     replay=None,
...     procedure=Procedure(
...         reference="simulator",
...         openings=("sealed_until_after_registration",),
...         anchor_tier="isolated_internal_anchor",
...         chronology_order="resolved",
...         evaluator="distinct_vendor",
...         custodian="distinct_vendor",
...         envelope_issued=True,
...         scores_attested_by_author_only=False,
...         reanalysis_with_changed_scorer=False,
...     ),
... )
>>> decide(submission).ceiling
Ceiling(reference='simulator', strength='prospective_confirmed')

The same work for another audience is not covered by the grant:

>>> public = replace(submission, requested_use=replace(use, audience="public"))
>>> decide(public).ground
'use_not_covered_by_rights'
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Literal

from probantia_admission._record_form import BLANK_CHARACTERS
from probantia_admission.ceiling import Eligibility, Procedure, claim_ceiling
from probantia_admission.payload import Ground, RecordError, RightsGrant

__all__ = [
    "CitedArtifact",
    "Cohort",
    "Envelope",
    "JudgedRecord",
    "Refusal",
    "Replay",
    "RequestedUse",
    "Submission",
    "decide",
    "refusals",
]

type ArtifactRole = Literal["evidence", "approval", "envelope", "counts", "scorer", "replay"]
type Attester = Literal["author", "other_person"]
type StatementCheck = Literal["none", "verified", "unchecked", "invalid"]
type ArtifactState = Literal["active", "withdrawn", "restored", "superseded"]
type EnvelopeState = Literal["verified", "invalid", "stale", "unavailable", "no_envelope"]
type SubmittedAs = Literal["original", "replay", "reanalysis"]

ARTIFACT_ROLES: tuple[ArtifactRole, ...] = (
    "evidence",
    "approval",
    "envelope",
    "counts",
    "scorer",
    "replay",
)
ATTESTERS: tuple[Attester, ...] = ("author", "other_person")
STATEMENT_CHECKS: tuple[StatementCheck, ...] = ("none", "verified", "unchecked", "invalid")
ARTIFACT_STATES: tuple[ArtifactState, ...] = ("active", "withdrawn", "restored", "superseded")
ENVELOPE_STATES: tuple[EnvelopeState, ...] = (
    "verified",
    "invalid",
    "stale",
    "unavailable",
    "no_envelope",
)
SUBMISSION_FORMS: tuple[SubmittedAs, ...] = ("original", "replay", "reanalysis")
#: What scores and outcomes rest on. An approval and an envelope say who stands behind them.
_SCORED_ON: tuple[ArtifactRole, ...] = ("evidence", "counts", "scorer", "replay")
#: The records that a submission cites in a member of their own.
_CITED_RECORDS: tuple[ArtifactRole, ...] = ("envelope", "counts", "scorer", "replay")
_SHA256 = re.compile(r"[0-9a-f]{64}")


def _known(value: object, words: tuple[object, ...], where: str) -> None:
    """Refuse a word that a field does not know; it must never pass for a harmless one."""
    if not any(value is word or (type(value) is str and value == word) for word in words):
        raise RecordError("invalid_value", f"{where} has an unknown value")


def _digest(value: object, where: str) -> None:
    """Refuse anything but a SHA-256 in lowercase hexadecimal."""
    if type(value) is not str or _SHA256.fullmatch(value) is None:
        raise RecordError("invalid_value", f"{where} is no SHA-256 in lowercase hexadecimal")


def _named(value: object, where: str) -> None:
    """Refuse a name that is blank or no text; two facts without a name must not match."""
    if type(value) is not str or not value.strip(BLANK_CHARACTERS):
        raise RecordError("invalid_value", f"{where} is no text")


def _agrees(holds: bool, where: str) -> None:
    """Refuse two facts of one submission that contradict each other."""
    if not holds:
        raise RecordError("field_state_mismatch", f"{where} contradicts another fact")


@dataclass(frozen=True, slots=True)
class CitedArtifact:
    """One artefact that a submission rests on, with what is known about its bytes.

    Attributes
    ----------
    role : ArtifactRole
        ``evidence`` for what the requested use is about, ``approval`` for the decision that a
        grant refers to, and ``envelope``, ``counts``, ``scorer`` or ``replay`` for a record that
        the submission cites in the member of that name. Only evidence needs rights, so a grant
        must refer to an approval and the submission must cite every other one.
    cited_sha256 : str
        The digest by which the submission names the artefact.
    computed_sha256 : str | None
        The digest of the bytes, computed by the party that decides; ``None`` when the bytes stay
        with their owner.
    attested_by : Attester | None
        Who vouches for a digest that was not computed: only the ``author`` or also an
        ``other_person``. ``None`` exactly when the digest was computed.
    attempt_id : str | None
        The attempt that the artefact belongs to; ``None`` for one that belongs to no attempt,
        such as a protocol. This fact is taken as stated.
    disposition : ArtifactState
        What its owner says about it now.
    carries_target_data : bool
        Whether target values were found in it. This fact is taken as stated.
    signed_statement : StatementCheck
        What the check of a signed statement inside it gave: ``none`` without such a statement,
        ``verified``, ``unchecked`` when nobody has checked it, or ``invalid``. This fact is taken
        as stated.

    Raises
    ------
    RecordError
        ``invalid_value`` for a word or a digest that the field does not know and for a blank
        attempt, and ``field_state_mismatch`` when nobody vouches for the digest or when somebody
        vouches for a computed one.
    """

    role: ArtifactRole
    cited_sha256: str
    computed_sha256: str | None
    attested_by: Attester | None
    attempt_id: str | None
    disposition: ArtifactState
    carries_target_data: bool
    signed_statement: StatementCheck

    def __post_init__(self) -> None:
        """Refuse unknown words and a digest without exactly one source."""
        _known(self.role, ARTIFACT_ROLES, "artifact.role")
        _digest(self.cited_sha256, "artifact.cited_sha256")
        if self.computed_sha256 is not None:
            _digest(self.computed_sha256, "artifact.computed_sha256")
        _known(self.attested_by, (*ATTESTERS, None), "artifact.attested_by")
        if self.attempt_id is not None:
            _named(self.attempt_id, "artifact.attempt_id")
        _known(self.disposition, ARTIFACT_STATES, "artifact.disposition")
        _known(self.carries_target_data, (False, True), "artifact.carries_target_data")
        _known(self.signed_statement, STATEMENT_CHECKS, "artifact.signed_statement")
        computed = self.computed_sha256 is not None
        _agrees(computed == (self.attested_by is None), "artifact.attested_by")


@dataclass(frozen=True, slots=True)
class JudgedRecord:
    """The record of the attempt or evaluation that is judged, which can be withdrawn by itself.

    Attributes
    ----------
    sha256 : str
        The identity of the record.
    disposition : ArtifactState
        What its owner says about it now.
    attempt_id : str | None
        The attempt that the record is about; ``None`` for the record of an evaluation, which names
        no attempt.
    scorer_sha256 : str | None
        The scorer that the record of an evaluation names; ``None`` for the record of an attempt.

    Raises
    ------
    RecordError
        ``invalid_value`` for a digest of another form, an unknown word and a blank attempt, and
        ``field_state_mismatch`` for a record of both or of neither.
    """

    sha256: str
    disposition: ArtifactState
    attempt_id: str | None
    scorer_sha256: str | None

    def __post_init__(self) -> None:
        """Refuse unknown words, digests of another form and a record of no known kind."""
        _digest(self.sha256, "judged.sha256")
        _known(self.disposition, ARTIFACT_STATES, "judged.disposition")
        if self.attempt_id is not None:
            _named(self.attempt_id, "judged.attempt_id")
        if self.scorer_sha256 is not None:
            _digest(self.scorer_sha256, "judged.scorer_sha256")
        _agrees((self.attempt_id is None) != (self.scorer_sha256 is None), "judged.scorer_sha256")


@dataclass(frozen=True, slots=True)
class Envelope:
    """The signed custody envelope of a submission, as its verifier reported it.

    Attributes
    ----------
    state : EnvelopeState
        What the verifier found: ``stale`` when the key has expired or was revoked, ``unavailable``
        when the envelope could not be checked, ``no_envelope`` when none was ever issued.
    sha256 : str | None
        The digest of the envelope; ``None`` exactly when none was issued.
    older_anchor : bool | None
        For a ``stale`` envelope, whether an anchor that its signer cannot write shows that it is
        older than the end of its key; ``None`` in every other state.

    Raises
    ------
    RecordError
        ``invalid_value`` for an unknown word and ``field_state_mismatch`` for a field that does
        not belong to the state.
    """

    state: EnvelopeState
    sha256: str | None
    older_anchor: bool | None

    def __post_init__(self) -> None:
        """Refuse unknown words and fields that belong to another state."""
        _known(self.state, ENVELOPE_STATES, "envelope.state")
        _known(self.older_anchor, (False, True, None), "envelope.older_anchor")
        if self.sha256 is not None:
            _digest(self.sha256, "envelope.sha256")
        _agrees((self.sha256 is None) == (self.state == "no_envelope"), "envelope.sha256")
        _agrees((self.older_anchor is None) == (self.state != "stale"), "envelope.older_anchor")


@dataclass(frozen=True, slots=True)
class RequestedUse:
    """What the submission wants to do with its evidence, in the words of a grant.

    Attributes
    ----------
    derivative_scope : str
        Which works made from the evidence are meant.
    permitted_use : str
        The use that a grant has to permit.
    audience : str
        Who would get to see it.
    purpose : str
        What it is wanted for.

    Raises
    ------
    RecordError
        ``invalid_value`` for a blank text.
    """

    derivative_scope: str
    permitted_use: str
    audience: str
    purpose: str

    def __post_init__(self) -> None:
        """Refuse a use of which one part is left out."""
        _named(self.derivative_scope, "requested_use.derivative_scope")
        _named(self.permitted_use, "requested_use.permitted_use")
        _named(self.audience, "requested_use.audience")
        _named(self.purpose, "requested_use.purpose")


@dataclass(frozen=True, slots=True)
class Cohort:
    """How many targets a study had and what became of them.

    Attributes
    ----------
    record_sha256 : str
        The digest of the record that states the counts.
    enrolled : int
        Targets that the study set out to score.
    observed : int
        Targets with an outcome.
    missing_acquisition : int
        Targets without an outcome, because none could be acquired.
    candidate_abstained : int
        Observed targets for which the candidate gave no forecast.
    excluded_by_protocol : int
        Observed targets that the frozen protocol leaves out of the scoring, whether the candidate
        gave a forecast or not. A target that was left out for any other reason has no count here.
    scored_zero : int
        Targets whose score is exactly zero. They were scored, so they are neither missing nor
        abstained.
    paired : int
        Targets with an outcome and a forecast that were scored.
    without_reason : int
        Missing, abstained or excluded targets for which no reason is recorded.

    Raises
    ------
    RecordError
        ``invalid_value`` for a digest of another form and for a count that is no whole number from
        zero.
    """

    record_sha256: str
    enrolled: int
    observed: int
    missing_acquisition: int
    candidate_abstained: int
    excluded_by_protocol: int
    scored_zero: int
    paired: int
    without_reason: int

    def __post_init__(self) -> None:
        """Refuse what is no count; whether the counts add up is for the gate to say."""
        _digest(self.record_sha256, "cohort.record_sha256")
        counts = {
            "enrolled": self.enrolled,
            "observed": self.observed,
            "missing_acquisition": self.missing_acquisition,
            "candidate_abstained": self.candidate_abstained,
            "excluded_by_protocol": self.excluded_by_protocol,
            "scored_zero": self.scored_zero,
            "paired": self.paired,
            "without_reason": self.without_reason,
        }
        for name, count in counts.items():
            if type(count) is not int or count < 0:
                raise RecordError("invalid_value", f"cohort.{name} is no count")


@dataclass(frozen=True, slots=True)
class Replay:
    """A repetition of the scoring in the declared environment.

    ``record_sha256`` is the digest of its record. ``agreed`` says whether it gave the recorded
    result within the declared tolerance; this fact is taken as stated.
    """

    record_sha256: str
    agreed: bool

    def __post_init__(self) -> None:
        """Refuse a digest of another form and an answer that is neither yes nor no."""
        _digest(self.record_sha256, "replay.record_sha256")
        _known(self.agreed, (False, True), "replay.agreed")


def rests_on_author_alone(vouched: Iterable[tuple[ArtifactRole, Attester | None]]) -> bool:
    """Say whether only the author attests something that scores or outcomes rest on.

    Each artefact is given as its role and who attests it.
    """
    return any(role in _SCORED_ON and attester == "author" for role, attester in vouched)


@dataclass(frozen=True, slots=True)
class Submission:
    """The facts on which an admission is decided; every one must be stated.

    Attributes
    ----------
    attempt_id : str
        The attempt whose result is submitted.
    judged : JudgedRecord
        The record of the attempt or evaluation on which the decision is asked for.
    artifacts : tuple[CitedArtifact, ...]
        Everything the submission rests on, each artefact once and in one role. The envelope, the
        record of the counts, both scorers and the replay are among them, each under its role, and
        nothing else has one of these roles. A reanalysis also lists the scorer that the judged
        record names.
    envelope : Envelope
        The custody envelope.
    requested_use : RequestedUse
        The use that is asked for.
    grants : tuple[RightsGrant, ...]
        The grants that are in force now. A grant from before a withdrawal is not in force after
        the restoration; a grant states no time, so the caller leaves such a one out. A grant counts
        only when the approval that it refers to by digest is among the artefacts and its bytes
        were read.
    cohort : Cohort
        The counts of the study.
    submitted_as : SubmittedAs
        Whether the scoring is the ``original``, a ``replay`` of it or a later ``reanalysis``.
    scorer_sha256 : str
        The scorer that was used.
    frozen_scorer_sha256 : str
        The scorer that was frozen with the protocol.
    replay : Replay | None
        The replay of the scoring; ``None`` when none was made, which a replay itself cannot say.
        No gate then judges it, and an admission does not say that the result was reproduced.
    procedure : Procedure
        How the study was run, from which the ceiling follows. What it says about the envelope,
        a changed scorer and scores that only the author attests must agree with the other fields.
        Scores count as attested by the author alone when nobody else vouches for some evidence,
        the counts, a scorer or the replay.
    planted_sha256s : frozenset[str]
        The files of planted challenges that the party that decides knows of. They were made to
        find out what a check notices, so they belong to no attempt, whatever the submission says.
        Empty when it knows of none; the submission itself never states them.

    Raises
    ------
    RecordError
        ``empty_set`` without any evidence, ``duplicate_occurrence`` for an artefact that is named
        twice, ``invalid_value`` for an unknown word or digest and a blank attempt, and
        ``field_state_mismatch`` for two facts that contradict each other, for a cited record that
        is not listed under its role and for a listed one that nothing cites.
    """

    attempt_id: str
    judged: JudgedRecord
    artifacts: tuple[CitedArtifact, ...]
    envelope: Envelope
    requested_use: RequestedUse
    grants: tuple[RightsGrant, ...]
    cohort: Cohort
    submitted_as: SubmittedAs
    scorer_sha256: str
    frozen_scorer_sha256: str
    replay: Replay | None
    procedure: Procedure
    planted_sha256s: frozenset[str] = frozenset()

    def __post_init__(self) -> None:
        """Refuse a submission that names nothing, names a thing twice or contradicts itself."""
        _named(self.attempt_id, "submission.attempt_id")
        if not any(artifact.role == "evidence" for artifact in self.artifacts):
            raise RecordError("empty_set", "submission.artifacts has no evidence")
        if len({artifact.cited_sha256 for artifact in self.artifacts}) < len(self.artifacts):
            raise RecordError("duplicate_occurrence", "submission.artifacts names one twice")
        _known(self.submitted_as, SUBMISSION_FORMS, "submission.submitted_as")
        _digest(self.scorer_sha256, "submission.scorer_sha256")
        _digest(self.frozen_scorer_sha256, "submission.frozen_scorer_sha256")
        for sha256 in self.planted_sha256s:
            _digest(sha256, "submission.planted_sha256s")
        _agrees(self.replay is not None or self.submitted_as != "replay", "submission.replay")
        self._agree_with_the_procedure()
        self._list_every_cited_record()

    def _list_every_cited_record(self) -> None:
        """Refuse a cited record that is not listed under its role, and one that nothing cites.

        The scorer that only the judged record names must be listed for a reanalysis. For an original
        and a replay the last gate refuses it, listed or not.
        """
        cited = [
            ("envelope", self.envelope.sha256),
            ("counts", self.cohort.record_sha256),
            ("scorer", self.scorer_sha256),
            ("scorer", self.frozen_scorer_sha256),
            ("replay", None if self.replay is None else self.replay.record_sha256),
        ]
        recorded = ("scorer", self.judged.scorer_sha256)
        needed = [*cited, recorded] if self.submitted_as == "reanalysis" else cited
        listed = [(one.role, one.cited_sha256) for one in self.artifacts]
        for role, sha256 in needed:
            if sha256 is not None and (role, sha256) not in listed:
                raise RecordError(
                    "field_state_mismatch", f"submission.artifacts does not list {role} {sha256}"
                )
        for role, sha256 in listed:
            if role in _CITED_RECORDS and (role, sha256) not in (*cited, recorded):
                raise RecordError(
                    "field_state_mismatch",
                    f"submission.artifacts lists {role} {sha256}, which nothing cites",
                )

    def _agree_with_the_procedure(self) -> None:
        """Refuse a procedure that says something else about the envelope, scorer or attestation."""
        issued = self.envelope.state != "no_envelope"
        _agrees(self.procedure.envelope_issued == issued, "procedure.envelope_issued")
        reanalysed = self.submitted_as == "reanalysis" and bool(_changed_scorers(self))
        _agrees(
            self.procedure.reanalysis_with_changed_scorer == reanalysed,
            "procedure.reanalysis_with_changed_scorer",
        )
        _agrees(
            self.procedure.scores_attested_by_author_only
            == rests_on_author_alone((one.role, one.attested_by) for one in self.artifacts),
            "procedure.scores_attested_by_author_only",
        )


@dataclass(frozen=True, slots=True)
class Refusal:
    """The ground of one gate and the digests of the artefacts it is about, in ascending order."""

    ground: Ground
    affected_sha256s: tuple[str, ...]


def _cited(submission: Submission, affected: Callable[[CitedArtifact], bool]) -> tuple[str, ...]:
    """Return the cited digests of the artefacts that a condition holds for."""
    return tuple(one.cited_sha256 for one in submission.artifacts if affected(one))


def _judged(submission: Submission, affected: Callable[[JudgedRecord], bool]) -> tuple[str, ...]:
    """Return the digest of the judged record when a condition holds for it."""
    return (submission.judged.sha256,) if affected(submission.judged) else ()


def _author_alone(submission: Submission) -> tuple[str, ...]:
    """Return the digests for which nobody but the author vouches."""
    return _cited(submission, lambda one: one.attested_by == "author")


def _changed_scorers(submission: Submission) -> tuple[str, ...]:
    """Return the scorers other than the frozen one that the submission or its judged record names."""
    used = (submission.scorer_sha256, submission.judged.scorer_sha256)
    return tuple(one for one in used if one is not None and one != submission.frozen_scorer_sha256)


def _envelope(submission: Submission, state: EnvelopeState) -> tuple[str, ...]:
    """Return the digest of an envelope that is in the given state."""
    found = submission.envelope
    return () if found.sha256 is None or found.state != state else (found.sha256,)


def _target_data(submission: Submission) -> tuple[str, ...]:
    """Name the artefacts that carry target values."""
    return _cited(submission, lambda one: one.carries_target_data)


def _invalid_custody(submission: Submission) -> tuple[str, ...]:
    """Name an envelope that does not verify and the artefacts whose own signed statement fails."""
    failed = _cited(submission, lambda one: one.signed_statement == "invalid")
    return (*failed, *_envelope(submission, "invalid"))


def _stale_envelope(submission: Submission) -> tuple[str, ...]:
    """Name an envelope whose key has ended, unless something else shows that it is older."""
    return () if submission.envelope.older_anchor else _envelope(submission, "stale")


def _unchecked_custody(submission: Submission) -> tuple[str, ...]:
    """Name an envelope that could not be checked or, without one, what only the author attests."""
    if submission.envelope.state == "no_envelope":
        return _author_alone(submission)
    return _envelope(submission, "unavailable")


def _withdrawn(submission: Submission) -> tuple[str, ...]:
    """Name the artefacts that their owner has withdrawn, and a withdrawn judged record."""

    def withdrawn(one: CitedArtifact | JudgedRecord) -> bool:
        return one.disposition == "withdrawn"

    return (*_cited(submission, withdrawn), *_judged(submission, withdrawn))


def _other_bytes(submission: Submission) -> tuple[str, ...]:
    """Name the artefacts whose bytes have another digest than the cited one."""
    return _cited(submission, lambda one: one.computed_sha256 not in (None, one.cited_sha256))


def planted_artifacts(submission: Submission) -> tuple[str, ...]:
    """Name the artefacts that are files of a planted challenge, by the cited or by the read bytes."""
    planted = submission.planted_sha256s
    return _cited(submission, lambda one: bool({one.cited_sha256, one.computed_sha256} & planted))


def _other_attempt(submission: Submission) -> tuple[str, ...]:
    """Name what is of another attempt or was replaced, and every file of a planted challenge."""
    own = (None, submission.attempt_id)

    def other(one: CitedArtifact | JudgedRecord) -> bool:
        return one.attempt_id not in own or one.disposition == "superseded"

    return (
        *_cited(submission, other),
        *_judged(submission, other),
        *planted_artifacts(submission),
    )


def _uncovered_use(submission: Submission) -> tuple[str, ...]:
    """Name the evidence without an approved grant for exactly the requested use.

    An approval that no grant refers to is named too, because it approves nothing here and would
    otherwise be an artefact without rights that nobody sees. A record in any other role needs no
    grant; the submission cites it in a member of its own.
    """
    use = submission.requested_use
    asked = (use.derivative_scope, use.permitted_use, use.audience, use.purpose)
    approvals = _cited(
        submission, lambda one: one.role == "approval" and one.computed_sha256 is not None
    )
    covered = {
        grant.artifact_sha256
        for grant in submission.grants
        if grant.approving_reference in approvals
        and asked == (grant.derivative_scope, grant.permitted_use, grant.audience, grant.purpose)
    }
    needed = {
        "evidence": covered,
        "approval": {grant.approving_reference for grant in submission.grants},
    }
    return _cited(
        submission,
        lambda one: one.role in needed and one.cited_sha256 not in needed[one.role],
    )


def _cohort_mismatch(submission: Submission) -> tuple[str, ...]:
    """Name the record of counts that do not add up or that leave a target without a reason.

    A study that scored no target states the opening of every enrolled one.
    """
    cohort = submission.cohort
    unscored = cohort.candidate_abstained + cohort.excluded_by_protocol
    adds_up = (
        cohort.enrolled == cohort.observed + cohort.missing_acquisition
        and cohort.observed == cohort.paired + unscored
        and cohort.scored_zero <= cohort.paired
        and len(submission.procedure.openings) == (cohort.paired or cohort.enrolled)
        and cohort.without_reason == 0
    )
    return () if adds_up else (cohort.record_sha256,)


def _other_result(submission: Submission) -> tuple[str, ...]:
    """Name a replay that did not agree, and a scorer that only a reanalysis may change."""
    replay = submission.replay
    affected = () if replay is None or replay.agreed else (replay.record_sha256,)
    if submission.submitted_as == "reanalysis":
        return affected
    return (*affected, *_changed_scorers(submission))


#: Each gate with its ground, in the order in which the evidence-admission contract states them.
_GATES: tuple[tuple[Ground, Callable[[Submission], tuple[str, ...]]], ...] = (
    ("target_data_present", _target_data),
    ("custody_invalid", _invalid_custody),
    ("custody_stale_without_existence_anchor", _stale_envelope),
    ("custody_unavailable_at_admission", _unchecked_custody),
    ("withdrawn_active", _withdrawn),
    ("custody_digest_mismatch", _other_bytes),
    ("attempt_identity_mismatch", _other_attempt),
    ("use_not_covered_by_rights", _uncovered_use),
    ("cohort_accounting_mismatch", _cohort_mismatch),
    ("replay_not_reproduced", _other_result),
)


def refusals(submission: Submission) -> tuple[Refusal, ...]:
    """Return every gate that refuses a submission, in the order of the gates.

    The first one decides. The others are for a submitter who wants to repair everything at once;
    they are no further grounds of the decision.

    Parameters
    ----------
    submission : Submission
        The facts to judge.

    Returns
    -------
    tuple[Refusal, ...]
        One entry for each gate that refuses, with the artefacts concerned; empty when none does.
    """
    found: list[Refusal] = []
    for ground, gate in _GATES:
        affected = gate(submission)
        if affected:
            found.append(Refusal(ground, tuple(sorted(set(affected)))))
    return tuple(found)


def decide(submission: Submission) -> Refusal | Eligibility:
    """Return the ground of the first gate that refuses, or the ceiling when none does.

    Parameters
    ----------
    submission : Submission
        The facts to judge.

    Returns
    -------
    Refusal | Eligibility
        A refusal has no ceiling. An eligibility says what the procedure can support at most and
        never what the study found.
    """
    found = refusals(submission)
    return found[0] if found else claim_ceiling(submission.procedure)
