<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA-ADMISSION — changelog entry
-->

A file of a planted challenge is no evidence. `submission decide`, `receipt write` and `receipt verify` take the sealed
sets of such challenges after their other arguments, in the form `probantia_experiments.planted_challenge_set.v1`, and
the functions `load_submission`, `admit` and `verify_receipt` take them as `planted`. An artefact with the digest or
the bytes of such a file is refused by the seventh gate in whatever role it stands. The report names the sets and the
files in `planted_sets` and `planted_sha256s`. A decision without a set, and its receipt, stay as they were.
