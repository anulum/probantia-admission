# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-ADMISSION — package identity
"""Probantia Admission: records and claim ceilings of a deterministic evidence-admission engine.

:mod:`probantia_admission.record` reads, identifies and stores records,
:mod:`probantia_admission.ceiling` computes the strongest claim that a stated procedure can support,
and :mod:`probantia_admission.describe` prints the repository's declared state. The package admits
nothing.
"""

__all__ = ["__version__"]

__version__ = "0.0.2"
