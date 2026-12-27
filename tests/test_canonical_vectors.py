# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-ADMISSION — RFC 8785 number vectors
"""Hold the reader to the number samples of RFC 8785, which a record mostly refuses by name.

A record holds no binary fraction, so the package has no serialiser for one. Each sample is
therefore either given back as the RFC writes it or refused with the stated code, never written
in another way.
"""

from __future__ import annotations

import hashlib
import struct

import pytest
from typeguard import suppress_type_checks

from probantia_admission._strict_json import StrictJsonError, canonical_bytes, parse_strict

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


def _refusal(data: bytes) -> str:
    with pytest.raises(StrictJsonError) as error:
        parse_strict(data, max_bytes=1024)
    return error.value.code


@pytest.mark.parametrize(("bits", "text", "code"), SAMPLES)
def test_a_number_sample_is_given_back_or_refused(bits: str, text: str, code: str | None) -> None:
    """Read the text of each sample, and refuse to write any of the samples as a binary number."""
    [number] = struct.unpack(">d", bytes.fromhex(bits))
    assert float(text) == number
    if code is None:
        assert canonical_bytes(parse_strict(text.encode(), max_bytes=1024)) == text.encode()
    else:
        assert _refusal(text.encode()) == code
    with pytest.raises(StrictJsonError) as error, suppress_type_checks():
        canonical_bytes(number)
    assert error.value.code == FLOAT


@pytest.mark.parametrize("bits", ["7fffffffffffffff", "7ff0000000000000"])
def test_what_is_no_number_is_not_written(bits: str) -> None:
    """Refuse the two samples for which the RFC demands an error."""
    with pytest.raises(StrictJsonError) as error, suppress_type_checks():
        canonical_bytes(struct.unpack(">d", bytes.fromhex(bits))[0])
    assert error.value.code == FLOAT


@pytest.mark.parametrize("text", ["NaN", "Infinity", "-Infinity"])
def test_what_is_no_number_is_not_read(text: str) -> None:
    """Refuse the three words that some encoders write in place of a number."""
    assert _refusal(text.encode()) == "non_finite_number"


#: The input of RFC 8785, section 3.2.3, whose names sort by UTF-16 code units, and one plain integer.
DOCUMENTS = [
    (
        b"{\n"
        b'       "\\u20ac": "Euro Sign",\n'
        b'       "\\r": "Carriage Return",\n'
        b'       "\\ufb33": "Hebrew Letter Dalet With Dagesh",\n'
        b'       "1": "One",\n'
        b'       "\\ud83d\\ude00": "Emoji: Grinning Face",\n'
        b'       "\\u0080": "Control",\n'
        b'       "\\u00f6": "Latin Small Letter O With Diaeresis"\n'
        b"     }\n",
        "5e321556d22018a9656991a9e94f77ec175fa193e52a2429d312f8419ec8b08c",
    ),
    (
        b'{"deadline_us":5}',
        "bb0f04173fdd012a963827dcb9ce605d68f655b03a2d319cd91a4a613a4a419d",
    ),
]
#: The input of RFC 8785, section 3.2.2; its literals and texts are fine, its numbers are fractions.
SAMPLE = (
    b"{\n"
    b'       "numbers": [333333333.33333329, 1E30, 4.50,\n'
    b"                   2e-3, 0.000000000000000000000000001],\n"
    b'       "string": "\\u20ac$\\u000F\\u000aA\'\\u0042\\u0022\\u005c\\\\\\"\\/",\n'
    b'       "literals": [null, true, false]\n'
    b"     }\n"
)


@pytest.mark.parametrize(("data", "digest"), DOCUMENTS)
def test_a_sample_document_has_the_digest_of_its_canonical_form(data: bytes, digest: str) -> None:
    """Sort the names and write the texts as the RFC does."""
    value = parse_strict(data, max_bytes=1024)
    assert hashlib.sha256(canonical_bytes(value)).hexdigest() == digest


def test_the_sample_with_fractions_is_refused() -> None:
    """Refuse the whole document for its numbers."""
    assert _refusal(SAMPLE) == FLOAT


@pytest.mark.parametrize(
    "text", ["1E21", "5.0", "-0.0", "1e-7", "4.50", "0.0", "333333333.33333329", "1E30", "2e-3"]
)
def test_another_spelling_of_a_number_is_refused(text: str) -> None:
    """Refuse each number written with a fraction or an exponent, also when its value is whole."""
    assert _refusal(b'{"value":' + text.encode() + b"}") == FLOAT
