<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA-ADMISSION — submission tutorial
-->

# Decide on a submission

This page takes a few minutes. It puts a result, its approval, its grant and the record of its evaluation into one folder, states a submission, is refused, keeps the refusal, repairs the submission and gets a receipt with a claim ceiling. The checks run every example on this page and compare its output.

## Put the evidence into a folder

A submission and the files that it names lie in one folder. A result can be a file of any kind; only its digest matters.

```pycon
>>> import hashlib
>>> import json
>>> import tempfile
>>> from pathlib import Path
>>> folder = tempfile.TemporaryDirectory()
>>> place = Path(folder.name)
>>> def put(name, data):
...     (place / name).write_bytes(data)
...     return hashlib.sha256(data).hexdigest()
>>> scores = put("scores.csv", b"target,score\n1,0.5\n")
>>> approval = put("approval.txt", b"Approved for the forecast review.\n")

```

A submission also cites the custody envelope, the record of the counts and the scorer. Each of them is a listed artefact like the scores, with a digest that is computed here.

```pycon
>>> envelope = put("envelope.txt", b"The signed envelope of this study.\n")
>>> counts = put("counts.csv", b"target,state\n1,paired\n2,paired\n3,missing\n")
>>> scorer = put("scorer.py", b"def score(forecast, outcome):\n    return (forecast - outcome) ** 2\n")

```

## Record the grant

A grant is a record of its own. It permits one use of one artefact and refers to its approval by digest. The [record tutorial](store-a-record.md) explains the form.

```pycon
>>> from probantia_admission.record import project_record, store_record
>>> use = {
...     "derivative_scope": "none",
...     "permitted_use": "evaluation",
...     "audience": "internal",
...     "purpose": "forecast review",
... }
>>> grant = {
...     "artifact_identity": {
...         "schema_id": "probantia_admission.record_identity.v1",
...         "producer_distribution": "example-producer",
...         "producer_version": "1.0.0",
...         "producer_commit_sha": "0" * 40,
...         "author_role_id": "role-a1",
...     },
...     "node_kind": "rights_grant",
...     "payload": {"artifact_sha256": scores, "approving_reference": approval, **use},
... }
>>> _ = store_record(project_record(json.dumps(grant).encode("utf-8")).record, place / "grant.json")

```

## Record what is judged

A submission asks for a decision on one attempt or one evaluation, and that is a record too. Here it is the evaluation whose result is the file with the scores.

```pycon
>>> evaluation = {
...     "artifact_identity": grant["artifact_identity"],
...     "node_kind": "evaluation_ref",
...     "payload": {
...         "scorer_sha256": scorer,
...         "metric": "Brier score",
...         "result_sha256": scores,
...         "evaluator_role_id": "role-e1",
...     },
... }
>>> judged = project_record(json.dumps(evaluation).encode("utf-8")).record
>>> _ = store_record(judged, place / "evaluation.json")

```

## State the submission

The document names the files and states what the gates compare. None of these files has a signed statement inside, and each artefact says so. The study had three targets. One of them has no outcome yet, and the forecasts for the other two were sealed before their labels were opened.

```pycon
>>> def artefact(name, role, sha256, file, attempt):
...     return {
...         "name": name,
...         "role": role,
...         "sha256": sha256,
...         "file": file,
...         "attestation": None,
...         "attempt_id": attempt,
...         "carries_target_data": False,
...         "signed_statement": "none",
...     }
>>> submission = {
...     "schema_id": "probantia_admission.submission.v1",
...     "attempt_id": "run-7",
...     "artifacts": [
...         artefact("scores", "evidence", scores, "scores.csv", "run-7"),
...         artefact("approval", "approval", approval, "approval.txt", None),
...         artefact("envelope", "envelope", envelope, "envelope.txt", None),
...         artefact("counts", "counts", counts, "counts.csv", "run-7"),
...         artefact("scorer", "scorer", scorer, "scorer.py", None),
...     ],
...     "subject": "evaluation.json",
...     "grants": [],
...     "dispositions": [],
...     "repairs": None,
...     "envelope": {"state": "verified", "sha256": envelope, "older_anchor": None},
...     "requested_use": use,
...     "cohort": {
...         "record_sha256": counts,
...         "enrolled": 3,
...         "observed": 2,
...         "missing_acquisition": 1,
...         "candidate_abstained": 0,
...         "excluded_by_protocol": 0,
...         "scored_zero": 0,
...         "paired": 2,
...         "without_reason": 0,
...     },
...     "submitted_as": "original",
...     "scorer_sha256": scorer,
...     "frozen_scorer_sha256": scorer,
...     "replay": None,
...     "procedure": {
...         "reference": "physical",
...         "openings": {
...             "sealed_until_after_registration": 2,
...             "opened_before_registration": 0,
...             "missing": 0,
...         },
...         "anchor_tier": "external_independent",
...         "chronology_order": "resolved",
...         "evaluator": "distinct_vendor",
...         "custodian": "distinct_seat_same_vendor",
...     },
... }

```

## Decide

The command takes the document and the time of the decision. `decide` below runs it as a program would and returns the exit code with the report.

```pycon
>>> import io
>>> from probantia_admission.command import main
>>> def decide(document):
...     path = place / "submission.json"
...     _ = path.write_text(json.dumps(document), encoding="utf-8")
...     printed = io.StringIO()
...     code = main(["submission", "decide", str(path), "2026-12-27T09:00:00Z"], output=printed)
...     return code, json.loads(printed.getvalue())
>>> code, report = decide(submission)
>>> code, report["admission_status"]
(5, 'refused')
>>> for refusal in report["refusals"]:
...     print(refusal["ground"], [one["name"] for one in refusal["affected"]])
use_not_covered_by_rights ['scores', 'approval']

```

The grant exists, but the submission does not list it. Nothing permits the use of the scores, and the approval belongs to nothing.

## Keep the refusal

`submission decide` only prints. `receipt write` decides in the same way and keeps the decision in a folder of receipts. It also takes the trust policy, the role that decides and the commit of the program.

```pycon
>>> _ = put("policy.txt", b"The project owner approves each use.\n")
>>> store = place / "receipts"
>>> store.mkdir()
>>> def keep(document):
...     path = place / "submission.json"
...     _ = path.write_text(json.dumps(document), encoding="utf-8")
...     printed = io.StringIO()
...     policy, role, commit = str(place / "policy.txt"), "role-ad1", "0" * 40
...     what = [str(path), "2026-12-27T09:00:00Z", policy, str(store), role, commit]
...     code = main(["receipt", "write", *what], output=printed)
...     return code, json.loads(printed.getvalue())
>>> code, refused = keep(submission)
>>> code, refused["status"], refused["ground"]
(5, 'stored', 'use_not_covered_by_rights')
>>> code, again = keep(submission)
>>> again["status"], again["receipt_sha256"] == refused["receipt_sha256"]
('found', True)

```

The second delivery found the first receipt and changed nothing.

## State it completely

```pycon
>>> code, report = decide({**submission, "grants": ["grant.json"]})
>>> code, report["admission_status"], report["eligibility"]["ceiling"]["strength"]
(0, 'admitted', 'prospective_single_vendor')
>>> report["eligibility"]["set_by"]
'base'

```

The ceiling is the strongest claim that this procedure can support. It says nothing about the scores.

## Keep the repair beside the refusal

The refusal has a receipt, so the complete submission can name it, with what was refused and the edge between the two. They lie in the folder of the submission like every other file.

```pycon
>>> import shutil
>>> before = store / refused["context_sha256"]
>>> _ = shutil.copy(f"{before}.receipt.json", place / "refusal.json")
>>> _ = shutil.copy(f"{before}.judges.json", place / "refuses.json")
>>> files = {"refusal": "refusal.json", "refused": "evaluation.json", "refuses": "refuses.json"}
>>> code, admitted = keep({**submission, "grants": ["grant.json"], "repairs": files})
>>> code, admitted["status"], admitted["admission_status"]
(0, 'stored', 'admitted')
>>> for name in sorted(path.name for path in store.glob(admitted["context_sha256"] + "*")):
...     print(name.partition(".")[2])
judges.json
receipt.json
receipt.json.sha256
receipt.md
repairs.json

```

Both receipts stay. Whoever has the files can decide again and compare the receipt with the result:

```pycon
>>> def verify():
...     receipt = store / (admitted["context_sha256"] + ".receipt.json")
...     printed = io.StringIO()
...     what = [str(receipt), str(place / "submission.json"), str(place / "policy.txt")]
...     code = main(["receipt", "verify", *what], output=printed)
...     return code, json.loads(printed.getvalue())
>>> code, report = verify()
>>> code, report["status"]
(0, 'verified')

```

## See a changed result

The digest is computed from the file in every decision. A result that was changed afterwards no longer has the cited one.

```pycon
>>> _ = put("scores.csv", b"target,score\n1,0.9\n")
>>> code, report = decide({**submission, "grants": ["grant.json"]})
>>> code, report["refusals"][0]["ground"]
(5, 'custody_digest_mismatch')

```

The receipt of the admission no longer fits the files either:

```pycon
>>> _ = keep({**submission, "grants": ["grant.json"], "repairs": files})
>>> code, report = verify()
>>> code, report["code"]
(2, 'receipt_mismatch')
>>> folder.cleanup()

```

The [receipts reference](../api/receipts.md) says what a receipt holds and what stands beside it. The [gates reference](../api/gates.md) lists every ground, every member of the document and the facts that are taken as stated.
