# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-ADMISSION — manifests for tests
"""Write out an evidence manifest and the files that it refers to, with the standard library alone."""

from __future__ import annotations

import hashlib
import json
from copy import deepcopy
from pathlib import Path
from typing import Any

#: The files behind the references, by what they are here. The settings are JSON with a fraction.
FILES: dict[str, bytes] = {
    "payload": b'{"rate": 0.25, "count": 3}',
    "source": b"print('one run')\n",
    "environment": b"python==3.13.18\n",
    "conditions": b"One temperature.\n",
    "trace": b"\x00\x01\x02 raw samples",
    "check": b"The numbers were compared with the table.\n",
    "target": b"the board",
    "instrument": b"the probe",
    "acceptance": b"accepted on one day",
    "uncertainty": b"two parts in a hundred",
}
#: The canonical form of the payload, written by hand: sorted members and no space.
CANONICAL_PAYLOAD = b'{"count":3,"rate":0.25}'


def reference(data: bytes, basis: str = "raw_bytes", schema: str | None = None) -> dict[str, str]:
    """Return a reference to some bytes as a manifest writes it."""
    written = {
        "digest": f"sha256:{hashlib.sha256(data).hexdigest()}",
        "byte_length": str(len(data)),
        "media_type": "text/plain",
        "digest_basis": basis,
    }
    return written if schema is None else {**written, "schema_id": schema}


def claim(origin: str = "simulated", **changed: Any) -> dict[str, Any]:
    """Return a sound claim of one origin, with some members replaced."""
    made: dict[str, Any] = {
        "claim_id": f"the-{origin}-one",
        "statement": "The rate stays below one half.",
        "scope": {
            "subject_digest": reference(CANONICAL_PAYLOAD)["digest"],
            "input_class": "one board",
            "observation_window": "one day",
            "conditions_ref": reference(FILES["conditions"]),
            "exclusions": ["another temperature"],
        },
        "source_refs": [reference(FILES["trace"])],
        "origin": origin,
        "evidence_maturity": origin,
        "validation": {"status": "not_claimed"},
        "verdict": "not_evaluated",
        "limitations": ["One run."],
    }
    if origin == "measured":
        made["measurement"] = {
            "target_ref": reference(FILES["target"]),
            "instrument_ref": reference(FILES["instrument"]),
            "acceptance_record_ref": reference(FILES["acceptance"]),
            "uncertainty_record_ref": reference(FILES["uncertainty"]),
        }
    return {**made, **changed}


def manifest(*claims: dict[str, Any], **changed: Any) -> dict[str, Any]:
    """Return a sound manifest with these claims, or with one simulated claim."""
    made: dict[str, Any] = {
        "schema_id": "evidence_manifest_toolkit.manifest.v1",
        "producer": {"tool": "example-runner", "version": "1.0", "principal": "alpha-domain"},
        "created_at": "2026-12-30T09:00:00Z",
        "canonical_profile": "rfc8785-jcs-v1",
        "payload_ref": reference(CANONICAL_PAYLOAD, "jcs_content", "example.payload.v1"),
        "source_ref": reference(FILES["source"]),
        "environment_ref": reference(FILES["environment"]),
        "claims": list(claims) or [claim()],
        "derived_from": [],
    }
    return deepcopy({**made, **changed})


#: What a check of a claim by somebody else says about itself.
CHECKED = {
    "status": "reference_checked",
    "record_ref": reference(FILES["check"]),
    "runner_id": "beta-domain",
}
REPRODUCED = {**CHECKED, "status": "independently_reproduced", "independent_of_producer": True}
#: Sound claims of every origin and with every kind of check.
SOUND_CLAIMS: dict[str, dict[str, Any]] = {
    "without evidence": claim("architecture_only"),
    "executed": claim("executed", verdict="pass"),
    "simulated": claim("simulated", verdict="diverge", limitations=[]),
    "measured": claim("measured", verdict="inconclusive"),
    "checked by its producer": claim(
        "executed", validation={**CHECKED, "runner_id": "alpha-domain"}
    ),
    "checked, and said to depend": claim(
        "measured", validation={**CHECKED, "independent_of_producer": False}
    ),
    "reproduced": claim("simulated", validation=REPRODUCED, evidence_maturity="validated"),
}


def write(folder: Path, document: dict[str, Any], *names: str) -> tuple[Path, list[Path]]:
    """Lay a manifest and some of the files into a folder and return their paths."""
    path = folder / "manifest.json"
    path.write_text(json.dumps(document, indent=2, ensure_ascii=False), encoding="utf-8")
    files = []
    for name in names:
        files.append(folder / f"{name}.bin")
        files[-1].write_bytes(FILES[name])
    return path, files
