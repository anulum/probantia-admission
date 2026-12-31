<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA-ADMISSION — command reference
-->

# The probantia-admission command

The package installs one command, named after the project. Its six subcommand groups are `describe`, `manifest`, `outcome`, `receipt`, `record` and `submission`:

```text
probantia-admission describe
probantia-admission manifest read MANIFEST [FILE...]
probantia-admission outcome check OUTCOME VERDICT
probantia-admission receipt write SUBMISSION AT TRUST_POLICY STORE ROLE COMMIT [SET ...]
probantia-admission receipt verify RECEIPT SUBMISSION TRUST_POLICY [SET ...]
probantia-admission record verify RECORD
probantia-admission record verify-edge EDGE FROM TO
probantia-admission record project INPUT OUTPUT
probantia-admission submission decide SUBMISSION AT [SET ...]
probantia-admission --help
```

Everything after the group name goes unchanged to that group, which prints one JSON report, or its usage for `--help`, and chooses the exit code: 0 when done, 2 when a document does not have its form, 3 when a file is unavailable or the report cannot be written, 4 for an invalid invocation and 5 when the question was answered with no. The codes 4 and 5 stay when the report cannot be written. A missing or unknown group is an invalid invocation. See the [describe reference](describe.md), the [manifests](manifest.md), the [receipts](receipts.md), the [record reference](record.md) and the [gates](gates.md) for `submission` and `outcome`.

::: probantia_admission.command
