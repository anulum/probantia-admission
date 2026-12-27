# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-ADMISSION — time the strict JSON and record functions beside the standard library
"""Time the package's strict JSON reader, canonical writer and record identity beside the standard library.

Every row is one operation with one implementation on one fixed document. The two implementations are not equivalent:
the strict reader also refuses duplicate names, fractions, unpaired surrogates and deep nesting, and the canonical writer orders
names by UTF-16 code unit. The record functions also hold every field to the rules of its kind, where the standard library
only sorts the members and takes the digest. The pair shows what those checks cost; it is no comparison of products.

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
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from command_runner import ChildUnavailableError, run_child
from probantia_admission import __version__
from probantia_admission._strict_json import JsonValue, canonical_bytes, parse_strict
from probantia_admission.record import SCHEMA_ID, project_record

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = "json-timing-report.v1"
#: The number of records in each document, and of members in each replication bundle.
RECORDS = (1, 16, 256)
MAX_BYTES = 1 << 20
CPU_INFORMATION = Path("/proc/cpuinfo")
GOVERNOR = Path("/sys/devices/system/cpu/cpu0/cpufreq/scaling_governor")


@dataclass(frozen=True)
class Operation:
    """One timed call.

    Parameters
    ----------
    name : str
        What the call does: ``read``, ``write`` or ``identify``.
    implementation : str
        ``package`` or ``standard library``.
    document_bytes : int
        The size of the document in its canonical form.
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
    return canonical_bytes(
        {
            "artifact_identity": {
                "schema_id": SCHEMA_ID,
                "producer_distribution": "example-producer",
                "producer_version": "1.0.0",
                "producer_commit_sha": "0" * 40,
                "author_role_id": "role-au1",
            },
            "node_kind": "replication_bundle",
            "payload": {
                "member_sha256s": [*sorted(digests)],
                "environment_sha256": hashlib.sha256(b"environment").hexdigest(),
                "release_decision_sha256": None,
            },
        }
    )


def operations() -> list[Operation]:
    """Return every timed call: both implementations of each operation for each document.

    Returns
    -------
    list of Operation
        The calls in their fixed order.
    """
    rows: list[Operation] = []
    for records in RECORDS:
        value = document(records)
        data = canonical_bytes(value)
        record = bundle(records)

        def read(data: bytes = data) -> object:
            return parse_strict(data, max_bytes=MAX_BYTES)

        def read_standard(data: bytes = data) -> object:
            return json.loads(data)

        def write(value: JsonValue = value) -> object:
            return canonical_bytes(value)

        def write_standard(value: JsonValue = value) -> object:
            text = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
            return text.encode("utf-8")

        def identify(record: bytes = record) -> object:
            return project_record(record).record_sha256

        def identify_standard(record: bytes = record) -> object:
            text = json.dumps(
                json.loads(record), sort_keys=True, separators=(",", ":"), ensure_ascii=False
            )
            return hashlib.sha256(text.encode("utf-8")).hexdigest()

        rows += [
            Operation("read", "package", len(data), read),
            Operation("read", "standard library", len(data), read_standard),
            Operation("write", "package", len(data), write),
            Operation("write", "standard library", len(data), write_standard),
            Operation("identify", "package", len(record), identify),
            Operation("identify", "standard library", len(record), identify_standard),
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
    rows = [measure(row, warm_up=warm_up, samples=samples, rounds=rounds) for row in operations()]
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
    parser = argparse.ArgumentParser(description="Time the strict JSON and record functions.")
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
