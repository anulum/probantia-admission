# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-ADMISSION — the number samples of RFC 8785
"""The numbers of RFC 8785, appendix B, with the text that the standard gives each of them."""

from __future__ import annotations

FLOAT = "float_not_allowed"
RANGE = "integer_out_of_range"

#: RFC 8785, appendix B: the bits of a number, the text the RFC gives it, and our refusal.
SAMPLES = [
    ("0000000000000000", "0", None),
    ("8000000000000000", "0", None),
    ("0000000000000001", "5e-324", FLOAT),
    ("8000000000000001", "-5e-324", FLOAT),
    ("7fefffffffffffff", "1.7976931348623157e+308", FLOAT),
    ("ffefffffffffffff", "-1.7976931348623157e+308", FLOAT),
    ("4340000000000000", "9007199254740992", RANGE),
    ("c340000000000000", "-9007199254740992", RANGE),
    ("4430000000000000", "295147905179352830000", RANGE),
    ("44b52d02c7e14af5", "9.999999999999997e+22", FLOAT),
    ("44b52d02c7e14af6", "1e+23", FLOAT),
    ("44b52d02c7e14af7", "1.0000000000000001e+23", FLOAT),
    ("444b1ae4d6e2ef4e", "999999999999999700000", RANGE),
    ("444b1ae4d6e2ef4f", "999999999999999900000", RANGE),
    ("444b1ae4d6e2ef50", "1e+21", FLOAT),
    ("3eb0c6f7a0b5ed8c", "9.999999999999997e-7", FLOAT),
    ("3eb0c6f7a0b5ed8d", "0.000001", FLOAT),
    ("41b3de4355555553", "333333333.3333332", FLOAT),
    ("41b3de4355555554", "333333333.33333325", FLOAT),
    ("41b3de4355555555", "333333333.3333333", FLOAT),
    ("41b3de4355555556", "333333333.3333334", FLOAT),
    ("41b3de4355555557", "333333333.33333343", FLOAT),
    ("becbf647612f3696", "-0.0000033333333333333333", FLOAT),
    ("43143ff3c1cb0959", "1424953923781206.2", FLOAT),
]
