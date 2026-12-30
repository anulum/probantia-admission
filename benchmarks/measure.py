# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-ADMISSION — time the strict JSON and record functions beside the standard library
"""Time the strict JSON reader, the canonical writer, the record identity and a decision beside the standard library.

Every row is one operation with one implementation on one fixed document. The two implementations are not equivalent:
the strict reader also refuses duplicate names, fractions, unpaired surrogates and deep nesting, and the canonical writer orders
names by UTF-16 code unit. The record functions also hold every field to the rules of its kind, where the standard library
only sorts the members and takes the digest. A decision reads a submission with every file it names and asks the ten
gates, where the standard library only reads the same files and takes their digests. A repeated delivery finds the receipt
of the first one, decides twice and compares every file of the store, where the standard library only reads the files of
both folders. The pair shows what those checks cost; it is no comparison of products. The first delivery is not timed,
because it waits for the disk.

The report records the command, the processors the process may use, the load, the frequency governor, the hardware and the
versions. It states ``isolated: false``: neither a hosted runner nor a shared workstation keeps other work away. A
figure from one report is valid for that report only.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import statistics
import sys
import tempfile
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from command_runner import ChildUnavailableError, run_child
from probantia_admission import __version__
from probantia_admission._strict_json import JsonValue, canonical_bytes, parse_strict
from probantia_admission.gates import decide
from probantia_admission.manifest import check_manifest
from probantia_admission.receipts import admit
from probantia_admission.record import SCHEMA_ID, ArtifactIdentity, project_record
from probantia_admission.submission import load_submission

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = "json-timing-report.v1"
#: The number of records in each document, and of members in each replication bundle.
RECORDS = (1, 16, 256)
#: The number of artefacts of evidence in each submission.
EVIDENCE = (1, 4, 16)
MAX_BYTES = 1 << 20
#: The time of every decision.
DECIDED_AT = "2026-12-27T09:00:00Z"
#: Who decides in a timed delivery.
ADMITTER = ArtifactIdentity("json-timing", "1.0.0", "0" * 40, "role-ad1")
CPU_INFORMATION = Path("/proc/cpuinfo")
GOVERNOR = Path("/sys/devices/system/cpu/cpu0/cpufreq/scaling_governor")


@dataclass(frozen=True)
class Operation:
    """One timed call.

    Parameters
    ----------
    name : str
        What the call does: ``read``, ``write``, ``identify``, ``decide`` or ``find``.
    implementation : str
        ``package`` or ``standard library``.
    document_bytes : int
        The size of the document in its canonical form; for ``decide`` with every file it names, and
        for ``find`` also with the policy and every file of the store.
    call : collections.abc.Callable
        The call without arguments; its result is discarded.
    """

    name: str
    implementation: str
    document_bytes: int
    call: Callable[[], object]


def document(records: int) -> JsonValue:
    """Return a fixed document of plain records, the same on every machine.

    Parameters
    ----------
    records : int
        The number of records.

    Returns
    -------
    JsonValue
        An object with a list of records of names, integers, flags and short text.
    """
    return {
        "records": [
            {
                "index": index,
                "name": f"record-{index:05d}",
                "signed": index % 3 == 0,
                "note": "measured at 20 °C",
                "parents": [index - 1, index - 2] if index > 1 else None,
            }
            for index in range(records)
        ]
    }


def record(kind: str, payload: dict[str, JsonValue]) -> bytes:
    """Return the canonical bytes of a record of a fixed author.

    Parameters
    ----------
    kind : str
        The kind of the node.
    payload : dict
        The fields of that kind.

    Returns
    -------
    bytes
        One valid record.
    """
    return canonical_bytes(
        {
            "artifact_identity": {
                "schema_id": SCHEMA_ID,
                "producer_distribution": "example-producer",
                "producer_version": "1.0.0",
                "producer_commit_sha": "0" * 40,
                "author_role_id": "role-au1",
            },
            "node_kind": kind,
            "payload": payload,
        }
    )


def bundle(members: int) -> bytes:
    """Return the canonical bytes of a replication bundle, the same on every machine.

    Parameters
    ----------
    members : int
        The number of member digests.

    Returns
    -------
    bytes
        One valid record whose size grows with its set of members.
    """
    digests = (hashlib.sha256(b"member %d" % index).hexdigest() for index in range(members))
    return record(
        "replication_bundle",
        {
            "member_sha256s": [*sorted(digests)],
            "environment_sha256": hashlib.sha256(b"environment").hexdigest(),
            "release_decision_sha256": None,
        },
    )


def submission(folder: Path, evidence: int) -> Path:
    """Write a submission that every gate admits, the same on every machine.

    Parameters
    ----------
    folder : pathlib.Path
        An empty folder for the document and its files.
    evidence : int
        The number of artefacts of evidence; each has a file and a grant of its own.

    Returns
    -------
    pathlib.Path
        The document.
    """
    approval = b"Approved for the timing report.\n"
    use: dict[str, JsonValue] = {
        "derivative_scope": "summary",
        "permitted_use": "evaluation",
        "audience": "internal",
        "purpose": "timing report",
    }
    contents = {f"scores-{at:03d}.csv": b"target,score\n%d,1\n" % at for at in range(evidence)}
    grants = {
        f"grant-{at:03d}.json": record(
            "rights_grant",
            {
                **use,
                "artifact_sha256": hashlib.sha256(data).hexdigest(),
                "approving_reference": hashlib.sha256(approval).hexdigest(),
            },
        )
        for at, data in enumerate(contents.values())
    }
    cited = {"envelope.txt": b"envelope", "counts.txt": b"counts", "scorer.txt": b"scorer"}
    files = {"approval.txt": approval, **cited, **contents}
    scorer = hashlib.sha256(cited["scorer.txt"]).hexdigest()
    judged = record(
        "evaluation_ref",
        {
            "scorer_sha256": scorer,
            "metric": "number of scored targets",
            "result_sha256": hashlib.sha256(contents["scores-000.csv"]).hexdigest(),
            "evaluator_role_id": "role-t1",
        },
    )
    document = canonical_bytes(
        {
            "schema_id": "probantia_admission.submission.v1",
            "attempt_id": "run-1",
            "artifacts": [
                {
                    "name": name.partition(".")[0],
                    "role": "evidence" if name in contents else name.partition(".")[0],
                    "sha256": hashlib.sha256(data).hexdigest(),
                    "file": name,
                    "attestation": None,
                    "attempt_id": "run-1" if name in contents else None,
                    "carries_target_data": False,
                    "signed_statement": "none",
                }
                for name, data in files.items()
            ],
            "subject": "judged.json",
            "envelope": {
                "state": "verified",
                "sha256": hashlib.sha256(cited["envelope.txt"]).hexdigest(),
                "older_anchor": None,
            },
            "requested_use": use,
            "grants": [*grants],
            "dispositions": [],
            "cohort": {
                "record_sha256": hashlib.sha256(cited["counts.txt"]).hexdigest(),
                "enrolled": 1,
                "observed": 1,
                "missing_acquisition": 0,
                "candidate_abstained": 0,
                "excluded_by_protocol": 0,
                "scored_zero": 0,
                "paired": 1,
                "without_reason": 0,
            },
            "submitted_as": "original",
            "scorer_sha256": scorer,
            "frozen_scorer_sha256": scorer,
            "replay": None,
            "procedure": {
                "reference": "physical",
                "openings": {
                    "sealed_until_after_registration": 1,
                    "opened_before_registration": 0,
                    "missing": 0,
                },
                "anchor_tier": "external_independent",
                "chronology_order": "resolved",
                "evaluator": "distinct_vendor",
                "custodian": "distinct_vendor",
            },
            "repairs": None,
        }
    )
    for name, data in {
        **files,
        **grants,
        "judged.json": judged,
        "submission.json": document,
    }.items():
        (folder / name).write_bytes(data)
    return folder / "submission.json"


def evidence_manifest(folder: Path, sources: int) -> list[Path]:
    """Write an evidence manifest with one simulated claim, and every file that it refers to.

    Parameters
    ----------
    folder : pathlib.Path
        The folder to make.
    sources : int
        The number of files that the claim rests on.

    Returns
    -------
    list of pathlib.Path
        The manifest, then its files.
    """
    folder.mkdir()
    names = [
        "payload",
        "source",
        "environment",
        "conditions",
        *(f"run-{at}" for at in range(sources)),
    ]
    contents = {name: f'{{"file":"{name}"}}'.encode() for name in names}
    for name, data in contents.items():
        (folder / f"{name}.json").write_bytes(data)

    def reference(name: str) -> dict[str, object]:
        return {
            "digest": f"sha256:{hashlib.sha256(contents[name]).hexdigest()}",
            "byte_length": str(len(contents[name])),
            "media_type": "application/json",
            "digest_basis": "raw_bytes",
        }

    claim = {
        "claim_id": "timed",
        "statement": "The files are held against the manifest.",
        "scope": {
            "subject_digest": reference("payload")["digest"],
            "input_class": "invented files",
            "observation_window": "one call",
            "conditions_ref": reference("conditions"),
            "exclusions": [],
        },
        "source_refs": [reference(name) for name in names[4:]],
        "origin": "simulated",
        "evidence_maturity": "simulated",
        "validation": {"status": "not_claimed"},
        "verdict": "not_evaluated",
        "limitations": [],
    }
    manifest = {
        "schema_id": "evidence_manifest_toolkit.manifest.v1",
        "producer": {"tool": "json-timing", "version": "1.0.0", "principal": "timing"},
        "created_at": DECIDED_AT,
        "canonical_profile": "rfc8785-jcs-v1",
        "payload_ref": reference("payload")
        | {"digest_basis": "jcs_content", "schema_id": "timing.payload.v1"},
        "source_ref": reference("source"),
        "environment_ref": reference("environment"),
        "claims": [claim],
        "derived_from": [],
    }
    path = folder / "manifest.json"
    path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return [path, *(folder / f"{name}.json" for name in names)]


def operations(folder: Path) -> list[Operation]:
    """Return every timed call: both implementations of each operation for each document.

    Parameters
    ----------
    folder : pathlib.Path
        An empty folder for the submissions. It must stay while the calls are made.

    Returns
    -------
    list of Operation
        The calls in their fixed order.
    """
    rows: list[Operation] = []
    for records, evidence in zip(RECORDS, EVIDENCE, strict=True):
        value = document(records)
        data = canonical_bytes(value)
        member_bytes = bundle(records)
        place = folder / str(evidence)
        place.mkdir()
        path = submission(place, evidence)

        def read(data: bytes = data) -> object:
            return parse_strict(data, max_bytes=MAX_BYTES)

        def read_standard(data: bytes = data) -> object:
            return json.loads(data)

        def write(value: JsonValue = value) -> object:
            return canonical_bytes(value)

        def write_standard(value: JsonValue = value) -> object:
            text = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
            return text.encode("utf-8")

        def identify(data: bytes = member_bytes) -> object:
            return project_record(data).record_sha256

        def identify_standard(data: bytes = member_bytes) -> object:
            text = json.dumps(
                json.loads(data), sort_keys=True, separators=(",", ":"), ensure_ascii=False
            )
            return hashlib.sha256(text.encode("utf-8")).hexdigest()

        def judge(path: Path = path) -> object:
            stated = load_submission(path, DECIDED_AT).submission
            decide(stated)
            return {one.computed_sha256 for one in stated.artifacts}

        def digest_standard(path: Path = path) -> object:
            stated = json.loads(path.read_bytes())
            for name in stated["grants"]:
                json.loads((path.parent / name).read_bytes())
            files = (path.parent / one["file"] for one in stated["artifacts"])
            return {hashlib.sha256(file.read_bytes()).hexdigest() for file in files}

        store, policy = folder / f"store-{evidence}", folder / "policy.txt"
        store.mkdir()
        policy.write_bytes(b"The policy of the timing.\n")
        first = admit(path, DECIDED_AT, policy, store, ADMITTER)

        def find(path: Path = path, store: Path = store, policy: Path = policy) -> object:
            return admit(path, DECIDED_AT, policy, store, ADMITTER).receipt_sha256

        def find_standard(
            path: Path = path,
            store: Path = store,
            policy: Path = policy,
            name: str = f"{first.context_sha256}.receipt.json",
        ) -> object:
            digests = {
                file.name: hashlib.sha256(file.read_bytes()).hexdigest()
                for file in (policy, *path.parent.iterdir(), *store.iterdir())
            }
            return digests[name]

        sealed, *parts = evidence_manifest(folder / f"manifest-{evidence}", evidence)

        def hold(sealed: Path = sealed, parts: Sequence[Path] = parts) -> object:
            return {one.blob.sha256 for one in check_manifest(sealed, parts).references}

        def hold_standard(sealed: Path = sealed, parts: Sequence[Path] = parts) -> object:
            json.loads(sealed.read_bytes())
            return {hashlib.sha256(part.read_bytes()).hexdigest() for part in parts}

        held_bytes = sum(file.stat().st_size for file in (sealed, *parts))
        read_bytes = sum(file.stat().st_size for file in place.iterdir())
        kept_bytes = read_bytes + sum(file.stat().st_size for file in (policy, *store.iterdir()))
        rows += [
            Operation("read", "package", len(data), read),
            Operation("read", "standard library", len(data), read_standard),
            Operation("write", "package", len(data), write),
            Operation("write", "standard library", len(data), write_standard),
            Operation("identify", "package", len(member_bytes), identify),
            Operation("identify", "standard library", len(member_bytes), identify_standard),
            Operation("decide", "package", read_bytes, judge),
            Operation("decide", "standard library", read_bytes, digest_standard),
            Operation("find", "package", kept_bytes, find),
            Operation("find", "standard library", kept_bytes, find_standard),
            Operation("hold", "package", held_bytes, hold),
            Operation("hold", "standard library", held_bytes, hold_standard),
        ]
    return rows


def summary(rounds: Sequence[Sequence[int]]) -> dict[str, object]:
    """Summarise the samples of one operation.

    Parameters
    ----------
    rounds : collections.abc.Sequence of sequences of int
        The nanoseconds of each call, by round; at least two rounds of the same size.

    Returns
    -------
    dict
        The minimum, the median, the 95th and 99th percentiles, the mean and the maximum in
        nanoseconds, the calls per second at the mean, and the median of every round, which shows
        how steady the machine was. The mean carries its standard uncertainty, evaluated from the
        spread of the round means as JCGM 100:2008 describes for a type A evaluation.
    """
    samples = [sample for one in rounds for sample in one]
    cuts = statistics.quantiles(samples, n=100, method="inclusive")
    mean = statistics.fmean(samples)
    uncertainty = statistics.stdev(statistics.fmean(one) for one in rounds) / len(rounds) ** 0.5
    return {
        "minimum_ns": min(samples),
        "p50_ns": round(cuts[49]),
        "p95_ns": round(cuts[94]),
        "p99_ns": round(cuts[98]),
        "mean_ns": round(mean),
        "mean_standard_uncertainty_ns": round(uncertainty, 1),
        "maximum_ns": max(samples),
        "calls_per_second": round(1e9 / mean, 1),
        "round_p50_ns": [round(statistics.median(one)) for one in rounds],
    }


def measure(operation: Operation, *, warm_up: int, samples: int, rounds: int) -> dict[str, object]:
    """Time one operation: discard the first calls of every round, then keep each call's time.

    Parameters
    ----------
    operation : Operation
        The call to time.
    warm_up : int
        Calls at the start of a round that are not kept.
    samples : int
        Calls of a round that are kept.
    rounds : int
        How often the whole is repeated.

    Returns
    -------
    dict
        The operation's identity and its summary.
    """
    kept: list[list[int]] = []
    clock = time.perf_counter_ns
    for _ in range(rounds):
        for _ in range(warm_up):
            operation.call()
        times: list[int] = []
        for _ in range(samples):
            start = clock()
            operation.call()
            times.append(clock() - start)
        kept.append(times)
    return {
        "operation": operation.name,
        "implementation": operation.implementation,
        "document_bytes": operation.document_bytes,
        **summary(kept),
    }


def first_value(path: Path, name: str | None = None) -> str | None:
    """Return the first line of a system file, or the first value of a named field in it.

    Parameters
    ----------
    path : pathlib.Path
        The file, for example ``/proc/cpuinfo``.
    name : str, optional
        The field before the colon; the whole first line when omitted.

    Returns
    -------
    str or None
        The text, or None when this machine has no such file or field.
    """
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return None
    if name is None:
        return lines[0] if lines else None
    values = [
        value.strip()
        for key, _, value in (line.partition(":") for line in lines)
        if key.strip() == name
    ]
    return values[0] if values else None


def _git(root: Path, *arguments: str) -> bytes | None:
    """Return what Git answers, or None when it gives no answer."""
    try:
        code, output = run_child(("/usr/bin/git", *arguments), cwd=root, timeout=60)
    except ChildUnavailableError:
        return None
    return output.strip() if code == 0 else None


def revision(root: Path) -> dict[str, object]:
    """Return the measured commit and whether tracked files differ from it.

    Parameters
    ----------
    root : pathlib.Path
        The checkout.

    Returns
    -------
    dict
        ``commit`` and ``modified``; None for what Git does not answer, so both outside a checkout.
    """
    head = _git(root, "rev-parse", "HEAD")
    if head is None:
        return {"commit": None, "modified": None}
    changes = _git(root, "status", "--porcelain", "--untracked-files=no")
    return {"commit": head.decode("ascii"), "modified": None if changes is None else bool(changes)}


def report(command: Sequence[str], *, warm_up: int, samples: int, rounds: int) -> dict[str, object]:
    """Measure every operation and return the complete report.

    Parameters
    ----------
    command : collections.abc.Sequence of str
        The command that asked for the report.
    warm_up : int
        Calls at the start of a round that are not kept.
    samples : int
        Calls of a round that are kept.
    rounds : int
        How often each operation is repeated.

    Returns
    -------
    dict
        The report: its origin, the machine, the settings and one row per operation and
        implementation.
    """
    before = os.getloadavg()
    with tempfile.TemporaryDirectory(prefix="timing-") as folder:
        rows = [
            measure(row, warm_up=warm_up, samples=samples, rounds=rounds)
            for row in operations(Path(folder))
        ]
    return {
        "schema": SCHEMA,
        "command": list(command),
        "package_version": __version__,
        **revision(ROOT),
        "measured_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "machine": {
            "cpu_model": first_value(CPU_INFORMATION, "model name"),
            "architecture": platform.machine(),
            "platform": platform.platform(),
            "python": f"{platform.python_implementation()} {platform.python_version()}",
            "processors": sorted(os.sched_getaffinity(0)),
            "governor": first_value(GOVERNOR),
            "load_before": list(before),
            "load_after": list(os.getloadavg()),
            "isolated": False,
        },
        "settings": {"warm_up": warm_up, "samples": samples, "rounds": rounds},
        "rows": rows,
    }


def main(argv: Sequence[str] | None = None) -> int:
    """Measure and write one report.

    Parameters
    ----------
    argv : collections.abc.Sequence of str, optional
        The arguments; the process arguments when omitted.

    Returns
    -------
    int
        Zero once the report is written. The process ends with 2 for arguments that are refused and
        with 3 for a report that cannot be written.
    """
    parser = argparse.ArgumentParser(
        description="Time the strict JSON, record, submission and receipt functions."
    )
    parser.add_argument("--output", type=Path, required=True, help="the report to write")
    parser.add_argument("--warm-up", type=int, default=50, help="calls not kept per round")
    parser.add_argument("--samples", type=int, default=400, help="calls kept per round")
    parser.add_argument("--rounds", type=int, default=5, help="repetitions of the whole")
    arguments = list(sys.argv[1:] if argv is None else argv)
    chosen = parser.parse_args(arguments)
    if chosen.warm_up < 0 or min(chosen.samples, chosen.rounds) < 2:
        parser.error("at least two samples, two rounds and no negative count")
    result = report(
        ["benchmarks/measure.py", *arguments],
        warm_up=chosen.warm_up,
        samples=chosen.samples,
        rounds=chosen.rounds,
    )
    try:
        chosen.output.write_text(
            json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
    except OSError:
        parser.exit(3, f"{parser.prog}: the report cannot be written\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
