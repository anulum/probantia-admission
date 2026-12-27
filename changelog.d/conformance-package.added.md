<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA-ADMISSION — changelog entry
-->

In a checkout, `PYTHONPATH=src python tools/conformance_package.py write FOLDER AT` writes the conformance package
`claim-ceiling-procedure` 0.3.0: 300 inputs with the decision that an implementation of the admission gates and the claim
ceiling must reach. The 236 cases of version 0.2.0 are unchanged; new are the pairs of gates, several caps at once, the
counts of a cohort, simulator studies under a cap or a gate, and superseded evidence. The same program with `check FOLDER`
names everything that a receiver refuses in a package of this form.
