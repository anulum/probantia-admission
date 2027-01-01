<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2027 Miroslav Šotek. All rights reserved.
© Code 2020–2027 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA-ADMISSION — repository foundation
-->

# Changelog

## [Unreleased]

<!-- towncrier release notes start -->

## [0.1.1] - 2027-01-01

### Added

- A file of a planted challenge is no evidence. `submission decide`, `receipt write` and `receipt verify` take the sealed
  sets of such challenges after their other arguments, in the form `probantia_experiments.planted_challenge_set.v1`, and
  the functions `load_submission`, `admit` and `verify_receipt` take them as `planted`. An artefact with the digest or the
  bytes of such a file is refused by the seventh gate in whatever role it stands. The report names the sets and the files
  in `planted_sets` and `planted_sha256s`. A decision without a set, and its receipt, stay as they were in 0.1.0.
- `probantia-admission manifest read` reads an evidence manifest of the schema `evidence_manifest_toolkit.manifest.v1`,
  computes the digests of the files that it refers to, and says of each claim whether it is evidence and whether it can be
  about a simulator or about something physical. A file that no reference means is refused. Nothing is decided: a manifest
  is no submission. The module `probantia_admission.manifest` offers the same to a program.
- The descriptor names in `consumed_schema_ids` the schemas of other projects whose documents the package reads. Whoever
  changes one of these two forms finds here who reads it.
- Nine statements that the documentation makes about the package are proved with Lean 4.37.1, for every input: about the
  canonical form of JSON, the range of integers, exit codes and the packaged descriptor. The proved functions answer 274
  cases, and a test compares the package with these answers on every supported CPython. A page names each statement and
  what stays outside; `make proofs` builds the proofs and computes the cases again.

### Changed

- A report never holds `NaN` or an infinite number, which JSON does not have: writing one is an error now. None could get
  there before either, because every reader of the package refuses it.
- The pages name the package on PyPI: the README and two tutorials say how to install it from there, with the badge of its
  newest version.
- When one of the repository's own checks refuses, the preflight report names what it refuses, as `path: code`, at most
  twenty entries. Until now it gave only the digest of the check's report.
- The development lock moves to attrs 26.2.0, typos 1.54.0, vulture 2.17 and wcwidth 0.9.7, the check of the fuzzing
  recipe to hadolint 2.20.0, the explanation of a difference between two builds to diffoscope 344, and the images that
  build and run the fuzz targets to those of 1 January 2027. The package itself needs no other package.

## [0.1.0] - 2026-12-30

### Added

- The record model. `probantia_admission.record` and the command group `record` read, identify and store the nodes and
  edges of the record graph: 21 node kinds, 25 edge kinds and one canonical form, whose digest is the identity of a
  record. Each statement about an outcome names what it rests on, and an edge refuses a derived statement that is
  stronger than one it cites. The package ships the JSON Schema `probantia_admission.record_identity.v1`.
- The decision on a submission. `probantia-admission submission decide` reads a submission with the evidence,
  approvals, grants and dispositions that it names, computes their digests, and prints the ground of every gate that
  refuses or the claim ceiling. Each artefact says whether a signed statement inside it was checked and holds. Ten
  gates look at a submission in a fixed order; `probantia_admission.gates` offers them to a program. A study that
  scored no target can be submitted too, so that such a result does not disappear. `probantia-admission outcome check`
  compares what a loop reports to a domain with the domain's own verdict and the owner's decision. The package ships
  the schemas `probantia_admission.submission.v1` and `probantia_admission.loop_outcome.v1`.
- The claim ceiling. `probantia_admission.ceiling` computes the strongest claim that the procedure of a study can
  support, from the opening of the labels, the anchor that proves the order, and the independence of evaluator and
  custodian. The result names the rule that set the ceiling and every limit that applied.
- The receipt of a decision. `probantia-admission receipt write` keeps the decision on a submission in a folder, under
  the digest of everything on which it rests. Delivered again, or by several programs at once, the same submission in
  the same circumstances finds that receipt, and nothing is ever replaced. Beside the receipt stand its digest for
  `sha256sum`, the edge to what was judged, for a repair the edge to the earlier refusal, and a page for people.
  `probantia-admission receipt verify` decides again from the files and compares all of them. The module
  `probantia_admission.receipts` offers both to a program, and the package ships the schema
  `probantia_admission.admission_receipt.v1`. A record is written into a file without a name and gets its name in one
  step, so that an interrupted write leaves nothing behind.
- What a loop asks of an experiment. `probantia_admission.adapter` states it, so that neither imports the other. An
  adapter declares its frozen protocol, its planned units and its words. Asked about a bundle of files, it says whether
  the bundle is accepted and what became of every planned unit, which declared word is the outcome, and whether two
  bundles agree. `check_adapter` runs an adapter twice over copies of bundles, the second time in the opposite order,
  and returns its faults as data; `examine_adapter` returns the answers, with the digest of every file that they are
  about, when no fault shows. `cohort` counts the units of an inspection for a submission. The package ships the schema
  `probantia_admission.adapter_protocol.v1`. The interface is a prototype with one edition; a later one will let an
  experiment name its planted challenges.
- In a checkout, `PYTHONPATH=src python tools/conformance_package.py write FOLDER AT` writes the conformance package
  `claim-ceiling-procedure` 0.3.0: 300 inputs with the decision that an implementation of the admission gates and the
  claim ceiling must reach. The same program with `check FOLDER` names everything that a receiver refuses in a package
  of this form.
- The package supports CPython 3.14 and 3.15 beside 3.13. For every push to main its tests run on the installed package
  on each of them, and once a week on the next CPython while that is in pre-release. The range follows SPEC 0 of the
  Scientific Python project: a CPython is supported for three years after its first release.
- The documentation has its own site. A workflow builds the documentation of each push to main as the site of its minor
  version and adds it to the branch `gh-pages`, beside the earlier versions; the job that may write to the repository
  runs only git. Four tutorials, whose examples the checks run, join it. The documentation check resolves rendered links
  from the site's own path and refuses one that leaves it. Every page carries the reservation of text and data mining
  that `NOTICE.md` makes. The README and the tooling page link the site.
- The package's tests also run against the installed wheel: with the lowest versions the package admits and on ARM64
  for every push to main, and with the newest released versions once a week. A weekly report times the strict JSON
  reader and writer and the identity of a record beside the standard library, with the uncertainty of every mean and the
  machine's facts. The command's reports are held to recorded texts, and a test holds the declared Python versions to
  the versions the workflows run.
- Every release carries its evidence as assets of the GitHub Release: the package SBOM in CycloneDX 1.6, the PyPI
  provenance of each published file, the lifecycle of the version in the form of ECMA-428, the known vulnerabilities as
  a CycloneDX VEX document, the signed build provenance and the manifest. A release build of its own builds the tag a
  second time on another machine and requires the same bytes; the publication workflow calls it at a pinned commit.
- `codemeta.json` describes the software in CodeMeta 2.0. `tools/codemeta.py` selects it from `pyproject.toml`,
  `CITATION.cff` and the descriptor, and a value no committed input supports is refused.
- `make accessibility` and a step of the documentation workflow check every page of the built site against WCAG 2.0, 2.1
  and 2.2 at levels A and AA with axe-core 4.14.1, in headless Chrome with no network. A violation is refused, and so is
  a page that asks for a remote resource or whose stylesheet did not load.
- A weekly workflow, also run on dispatch, and `make link-check` check every external web link of the tracked Markdown
  with lychee 0.25.0. A link that still fails after three retries fails the run; a 429 answer counts as reachable. An
  ORCID identifier is asked for at ORCID's public record interface. On GitHub the run names a refusal by the funding
  page as not verified, because that page refuses some of GitHub's machines with 403; `make link-check` makes no
  exception. The workflow also opens the published documentation as a visitor does.
- `make discipline`, also in the preflight, holds the code to a complexity ceiling, a second strict type checker,
  an import-layer contract, a check of the declared dependencies, docstrings checked against signatures, the
  documented examples run as tests, runtime type checks of the package while its tests run and a dead-code report. The
  test suite runs in random order with every warning as an error, and property tests hold the strict JSON reader to
  generated values.
- `make packaging`, also in the preflight, checks the project table against its schemas and the known classifiers and,
  on the built package, the description as PyPI renders it and the contents of the wheel; `make dist` repeats the last
  two on the release files.
- Semgrep with local rules in its own workflow, a dependency review of every pull request, spelling, YAML, Markdown,
  prose, TOML and shell checks as commit hooks and in `make style`, a commit-message form hook, changelog fragments
  compiled by `make changelog`, `llms.txt` in the built site, `SECURITY-INSIGHTS.yml` and `MAINTAINERS.md`.
- Four end-to-end tests follow the repository's own instructions: installing and using the package, checking its report
  from another system, reading the documentation site and contributing a change.
- A weekly job fuzzes the strict JSON reader and the readers of records and submissions: every generated document must
  be refused by name or have a canonical form that reads back as itself.
- Every push to main shows the measured coverage on Codecov. The workflow proves itself with the identity GitHub gives
  it, so no token is stored. The coverage is still judged by the workflow itself, which refuses less than 100 %.
- The dependency audits also run osv-scanner on the hash-pinned locks against the OSV database. The audit reads no
  ignore list, passes only when the scanner parsed exactly the pinned packages and found no known vulnerability, and
  counts a failed or unreachable scanner as unavailable.
- The checks of this repository admit a package that needs another one at run time: the software metadata names it with
  its versions, the package SBOM with the pinned wheel, and the installation check installs that wheel beside the built
  one without an index. The package itself still needs nothing.
- A development container reproduces the CI environment: the Ubuntu release the CI runners use, pinned by digest, the uv
  release CI uses and CI's own environment commands. A test keeps its values equal to the workflow policy's.

### Changed

- Development, checks and releases move from CPython 3.13.16 to 3.13.18, which repairs security faults of the standard
  library. The package still admits 3.13.16, and the lane with the lowest versions runs its tests on that release. The
  interpreter that must be refused moves to 3.12.16.
- The development inputs move to their newest releases, among them hypothesis 6.179.0, mkdocs-material 9.8.3, mypy
  2.5.0, PyYAML 6.0.5, ruff 0.17.8, typeguard 4.8.0, uv 0.14.0 and zizmor 1.34.0, and with them the native tools and the
  images. PyYAML 6.0.5 bounds the parsing of base-60 integers (CVE-2026-142207). wheel-filename stays at 1.4.2, because
  check-wheel-contents 0.6.3 does not admit version 2. The lock is also exported as `pylock.dev.toml` and as the
  dependency group `dev`.
- The CodeQL action moves to 4.39.7 and its bundle to 2.27.7. Both close advisories on the exposure of registry
  credentials (GHSA-r4rr-x8p7-qv2x, GHSA-xxjw-29hm-5vc9); the workflows here never passed such credentials.
- The checks of a change run on its pull request and on pushes to main. A push to another branch no longer starts them a
  second time. Dependabot proposes version updates once a month, with the minor and patch updates of each ecosystem in
  one pull request; security updates still arrive as soon as an advisory applies.
- The tool environment is one setting. Every make target, hook and maintained command runs its tools from `.venv` in the
  checkout, or from the virtual environment the `PROJECT_ENVIRONMENT` variable names, so one environment can serve
  several checkouts that pin the same development lock.
- The tests run the installed Chrome, the installed vulnerability scanner and real small projects; scripts took their
  place before. They choose the temporary directory with the variable TMPDIR, as a user does, no longer depend on the
  developer's own Git settings, and a run keeps only the files of failed tests. The full test suite needs Google Chrome.
- `make preflight` weakens every decision of the package and not only the `if` statements that leave a function: also
  comparisons, `and`, `or` and `not`, both sides of a conditional expression, the filter of a comprehension and every
  other `if`. The expectations state the number of these decisions for each module.
- A check of the repository or a hosted job is stopped only when it hangs. Every check of the preflight has two hours,
  every program that a check starts five minutes, every hosted job an hour and the fuzzing job ninety minutes. The
  earlier limits also ended sound checks on a heavily loaded machine.
- The canonical form of a text is written in one substitution instead of character by character, so the digest of a
  document with long texts takes a fraction of the time. The bytes are the same.
- The documentation check composes the visible text of a page once and needs less than half of its former time.
- The brand marks in `docs/assets` are the shared brand kit's files, byte for byte, and are recorded under
  `LicenseRef-Owner-Supplied-Emblem` as the owner's own marks. The images carry only the house metadata set; the decoded
  pixels of every image are unchanged.
- The licence badge of the README opens the repository's own licence file instead of a copy on a server that often does
  not answer.

### Fixed

- `probantia-admission` exits with 3 or higher, as documented, when its report cannot be written. On a full device and
  on a pipe whose reader has gone the process ended with 120, and with a closed standard output it ended with a
  traceback and 1. The installed command now starts in `run`, which empties a refused output before the interpreter
  ends.
- A refusal of a JSON document or of the packaged descriptor keeps its parts between processes. Before, a process of a
  pool that met one ended without a result and broke the pool.
- The weekly check on the next CPython leaves out typeguard 4.8.0. That release imports a name which CPython 3.16
  reports as deprecated, and the check treats every warning as an error. Any other release of typeguard is taken.
- A download of a selected tool, of the analysis bundle or of the container's uv is repeated up to five times when its
  server fails for a short time. One such failure stopped a whole run before.
- The source-analysis job fails when the analysis reports a finding, could not read a file or left a Python file out; it
  ended successfully before, whatever the analysis found. The benchmarks are part of the analysis. A recipe of the
  Makefile stops when a command whose output it needs fails, instead of going on without the value.
- Combining the CI test shards requires complete evidence for every case. Each shard records the options that could
  narrow its run, every collected case and its exit status. A shard that did not finish cleanly or ran with a narrowing
  option is refused, and so is a collected case without exactly one passed setup, call and teardown in that order.
  Before, a missing case or a check that contradicted itself could still combine to 100 % coverage.
- The checks of a release refuse what they passed before: a distribution without its wheel or its source archive; a
  wheel that holds a member twice or under a name that leaves its folder, or that differs from the package files of the
  checkout; a source archive with a changed byte; a CVSS vector with an unknown or a repeated metric; and a link check
  that reached no link. The lifecycle document follows from the changelog and the commit, so a clone without tags writes
  the same document.
- The repository tools end with their documented exit code when standard output is closed or refuses the report; the
  process ended with 120 or 1 before. The shard, release, wheel, scanner and metadata checks refuse a damaged input by
  name, where some ended with a traceback.
- The checks of the repository read more exactly. The text of a built policy page must be the text of its source, an
  install command for this package in another form is refused, and a second licence tag behind code counts as a second
  declaration. A page of the documentation cannot stand for the result of its own accessibility check.
- The recipes no longer hand the variables PYTEST_ADDOPTS and COVERAGE_RCFILE on to pytest and coverage. A value set for
  other work could hide a failing test or a line without coverage in a local run.
- The check of the source headers accepts every end year from 2026 to the present one in UTC. It knew only 2026 and
  would have refused each file changed after the turn of the year.
- The README, the architecture page, the start page of the documentation and the roadmap say what the repository holds,
  the package included; some still denied it.
- Lists that followed a paragraph without a blank line were shown as running text on the documentation site.
- Tests that named a fault without noticing it fail for it now: refusals are compared by their reason instead of by
  their exit code alone.
- The documentation tests can run in parallel: the test that rebuilds the site holds an exclusive lock, and the tests
  that read the site hold a shared one, so no worker sees a half-built site.

### Removed

- The repository descriptor no longer names a validation profile and its digests. They belonged to a document that is
  not published, so no reader could check them, and they had fallen behind it.

### Security

- Every CI job starts with Harden-Runner 2.24.1, pinned to one release commit. A job whose endpoints hosted runs have
  recorded may reach only those endpoints; the other jobs record their connections. The workflow policy holds each step
  to its exact mode and endpoint list, and a test compares the recorded lists and the jobs that stay in audit mode with
  the workflows.
- The tag that somebody names when starting a release run by hand is passed on as text. Before, a tag written for the
  purpose was run as a command of the release job and could skip the check of the tag. Only an account that may write to
  the repository can start such a run.

## [0.0.2] - 2026-12-08

### Added

- The README shows the repository's concept DOI badge and says that each release is archived on Zenodo; the concept DOI always resolves to the newest archived release. CITATION.cff declares that DOI, and RELEASING.md says it does not change with a release. The README's non-claims and VALIDATION's limits no longer name a DOI. The documentation check admits exactly the badge image and its doi.org target, each as a whole link value and only while CITATION.cff declares that DOI; every other DOI or doi.org reference, in a link or in visible text, is still refused.
- The package `probantia-admission`, release 0.0.2, at architecture-only maturity. Its one command, `probantia-admission describe`, prints the repository's declared design from the descriptor the package ships: the repository, the lifecycle, no capability and no claim, the planned record schemas, the public remote and the concept DOI. It reads the descriptor strictly and refuses one that says more. The package declares no runtime dependency. The release builds it twice, byte for byte the same, writes its manifest and SBOM, and installs and exercises the wheel and a wheel rebuilt from the source archive outside the checkout; guard mutation covers the package. The publication workflow uploads it with PyPI trusted publishing and PEP 740 attestations after the build is verified. 0.0.1 stays the source archive with its DOI.

### Fixed

- A directory given where the release check or the metadata check expects a file is refused as not regular instead of unavailable: the file type is checked on the opened descriptor before it is read. The release check reads .zenodo.json strictly, refusing duplicate members and non-finite numbers, as it reads the repository descriptor. The metadata check opens each input beneath the root without following a link in any component, so a linked schemas directory is refused.

## [0.0.1] - 2026-12-06

### Added

- Repository foundation at architecture-only maturity: identity and legal texts, governance, architecture and threat model, native documentation, the seven repository validation controls, the single process launcher and seven bounded workflows.
- Six planned record schemas, declared by name only; none is registered or qualified.
- The README shows the OpenSSF Scorecard badge. It reads the result that the Scorecard workflow publishes from the main branch and links to that result in the Scorecard viewer.
- Release 0.0.1, the foundation release: a source archive of the repository's design and validation tooling, without a package. The repository moves to the release_or_deployment lifecycle. `tools/release_check.py` requires one version in the newest released changelog section, CITATION.cff and .zenodo.json, and a release tag that names the checked-out commit on main; the changelog admits released sections, newest first and none ahead of that version.

### Changed

- The whole development dependency chain moves to its newest compatible versions: babel 2.18.0 → 2.19.0, backrefs 8.0 → 8.3.1, cachecontrol 0.14.4 → 0.15.0, certifi 2026.10.19 → 2026.11.20, chardet 7.6.0 → 7.7.0, charset-normalizer 3.5.2 → 3.5.3, click 8.5.0 → 8.5.1, coverage 7.17.3 → 7.18.0, cyclonedx-bom 9.0.0 → 9.0.2, cyclonedx-python-lib 11.12.0 → 11.14.0, distlib 0.4.3 → 0.4.4, filelock 4.2.1 → 4.3.2, griffelib 2.3.0 → 2.4.1, iniconfig 2.3.0 → 2.3.1, jsonpointer 3.1.1 → 3.12, librt 0.16.0 → 0.17.0, lxml 6.1.3 → 6.2.1, markdown 3.11 → 3.11.4, markdown-it-py 4.2.0 → 4.3.0, markupsafe 3.0.3 → 3.0.4, mkdocs-autorefs 1.4.4 → 1.4.5, mkdocs-material 9.8.1 → 9.8.2, mkdocstrings 1.0.6 → 1.0.8, mkdocstrings-python 2.0.9 → 2.0.11, msgpack 1.2.3 → 1.2.4, mypy-extensions 1.1.0 → 1.2.0, nodeenv 1.11.0 → 1.12.0, packaging 26.3 → 26.4, pip 26.2.1 → 26.3, platformdirs 4.12.2 → 4.14.9, pluggy 1.6.0 → 1.7.0, py-serializable 2.1.0 → 2.2.0, pymdown-extensions 12.1 → 13.1.2, pytest 9.1.1 → 9.2.0, python-dateutil 2.9.0.post0 → 4.0.0, python-discovery 1.6.1 → 1.9.9, pyyaml 6.0.3 → 6.0.4, reuse 6.2.0 → 6.3.0, rpds-py 2026.6.3 → 2026.9.1, ruff 0.16.10 → 0.17.6, stevedore 5.9.1 → 5.10.0, tomli 2.4.1 → 2.5.0, tomlkit 0.15.1 → 0.15.3, types-jsonschema 4.26.0.20260518 → 4.26.0.20261006, types-markdown 3.10.2.20260712 → 3.11.4.20261128, types-pyyaml 6.0.12.20261113 → 6.0.12.20261122, tzdata 2026.4 → 2026.6, uv 0.13.4 → 0.13.12, virtualenv 21.14.13 → 21.15.14, watchdog 6.0.0 → 7.1.1 and zizmor 1.30.1 → 1.33.1. The rejection lock moves coverage 7.17.3 → 7.18.0. Both locks are recompiled from their inputs with the current pins as preferences, the dependency receipt records each moved package, and the CI uv moves with the locked uv (0.13.12).
- The workflows pin astral-sh/setup-uv at v10.4.2, the Scorecard image of ossf/scorecard-action v2.6.0 and the CodeQL bundle 2.27.6; the workflow receipt records each new source, digest and size.
- The Scorecard workflow publishes its result to the OpenSSF Scorecard service, which the Scorecard badge reads. Its one job is the single exception to the read-only workflow rule: it holds an identity token (`id-token: write`) besides `contents: read`, runs on pushes to main and a weekly schedule, has no environment, defaults or run step, and calls the commit-pinned Scorecard action, which fails the run if the service rejects the result. The workflow policy admits exactly that job and refuses its action or an identity token anywhere else. The workflow receipt now names the image tag the pinned action runs, v2.6.0; it had recorded v2.5.0.
- CI runs the tests in four duration-balanced shards beside the repository checks. A plan job assigns every test module to exactly one shard, longest first, from the durations recorded on main. The checks run in their own scope without tests. A combine job states full acceptance only after it verifies that each shard ran exactly its planned modules, each test once, with no failure or skip, and that the shards' raw coverage combines to 100 %. The correctness workflow's jobs are held to an exact contract, and the artifact and cache actions they use have source receipts. Locally, make ci still runs the full serial preflight. Each shard first builds the native documentation site its documentation tests inspect, as the serial preflight's documentation check does before the tests; the first hosted sharded run failed without it.
- Each test shard's observations open with the interpreter profile: the optimisation level, pytest's assertion mode, the Python and pytest versions and the loaded plugins. The combine job refuses a missing, malformed, optimised, non-rewriting or disagreeing profile and states the common profile with the result. pytest turns its warning about an optimised interpreter into an error, so an optimised run refuses before any test.
- Before this release, the release gates are tightened after an independent debug audit. The preflight runs the release version check. The lifecycle is read from repository-domain.json instead of a constant. A release tag must be annotated, name the checked-out commit and find the tracked files unchanged, and a failing Git read is reported as unavailable. Every changelog release date must be a real calendar date, and an undated section above the released one is refused. The release check and the metadata check read their inputs only as regular files inside a root reached without links. The contributing guide and the validation tooling page no longer describe the local-only profile; they state the inventory policy the published repository enforces: branch main or a detached checkout, and no remote or only origin at the canonical public remote.
