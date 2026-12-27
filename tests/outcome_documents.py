# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-ADMISSION — accepted and refused loop outcomes for tests
"""State a sound loop outcome, and the forms that no reader may accept.

The tests of the command and those of the JSON Schema use the same lists, so that the two cannot
drift apart without a test that says so.
"""

from __future__ import annotations

from typing import Any

from record_documents import PAYLOADS, digest

SOUND: dict[str, Any] = {
    "schema_id": "probantia_admission.loop_outcome.v1",
    "submission_sha256": digest("submission"),
    "domain_verdict": PAYLOADS["verdict_ref"],
    "loop_status": "refused",
    "pending_reason": None,
    "ground": "use_not_covered_by_rights",
    "owner_update": "none",
    "proposal_sha256": None,
    "owner_decision": None,
}
#: Changes that no reader accepts, each with the code of the refusal and the place in its detail.
BROKEN: list[tuple[str, dict[str, Any], str, str]] = [
    ("another schema", {"schema_id": "example.v1"}, "wrong_schema", "outcome.schema_id"),
    ("a further member", {"note": "text"}, "unexpected_field", "outcome"),
    ("an unknown status", {"loop_status": "received"}, "invalid_value", "outcome.loop_status"),
    (
        "a refusal of nothing",
        {"submission_sha256": None},
        "field_state_mismatch",
        "outcome.submission_sha256",
    ),
    (
        "a submission that was not submitted",
        {"loop_status": "not_submitted", "ground": None},
        "field_state_mismatch",
        "outcome.submission_sha256",
    ),
    (
        "a refusal with a reason to wait",
        {"pending_reason": "awaiting_review"},
        "field_state_mismatch",
        "outcome.pending_reason",
    ),
    (
        "a pending outcome without a reason",
        {"loop_status": "pending", "ground": None},
        "field_state_mismatch",
        "outcome.pending_reason",
    ),
    (
        "a verdict without its scope",
        {
            "domain_verdict": {
                key: value for key, value in PAYLOADS["verdict_ref"].items() if key != "scope"
            }
        },
        "missing_field",
        "outcome.domain_verdict",
    ),
    ("a decision by a path", {"owner_decision": "../d.json"}, "invalid_value", "owner_decision"),
    (
        "a submission by another form of digest",
        {"submission_sha256": "abc"},
        "invalid_value",
        "outcome.submission_sha256",
    ),
    (
        "a proposal by another form of digest",
        {"proposal_sha256": "abc"},
        "invalid_value",
        "outcome.proposal_sha256",
    ),
    (
        "a reason to wait that is not known",
        {"loop_status": "pending", "ground": None, "pending_reason": "tired"},
        "invalid_value",
        "outcome.pending_reason",
    ),
]
