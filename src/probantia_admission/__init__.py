# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-ADMISSION — package identity
"""Probantia Admission: the gates, records and claim ceilings of a deterministic admission.

:mod:`probantia_admission.submission` reads a submission from files,
:mod:`probantia_admission.gates` decides on it, :mod:`probantia_admission.ceiling` computes the
strongest claim that its procedure can support, and :mod:`probantia_admission.receipts` keeps the
decision as a receipt. :mod:`probantia_admission.record` reads, identifies and stores records,
:mod:`probantia_admission.outcome` checks what a loop reports to a domain,
:mod:`probantia_admission.adapter` asks an experiment about its files and checks how it answers,
and :mod:`probantia_admission.describe` prints the repository's declared state.
"""

__all__ = ["__version__"]

__version__ = "0.1.0"
