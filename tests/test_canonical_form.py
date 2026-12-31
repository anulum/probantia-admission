# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-ADMISSION — tests of the canonical form with any number
"""Write the one form of JSON documents, with the numbers of RFC 8785 and against a second writer."""

from __future__ import annotations

import json
import math
import struct
from decimal import Decimal
from fractions import Fraction
from pathlib import Path
from typing import Any

import pytest
from hypothesis import example, given, settings
from hypothesis import strategies as st
from hypothesis.configuration import set_hypothesis_home_dir

from number_samples import SAMPLES
from probantia_admission._canonical_form import canonical_form
from probantia_admission._strict_json import canonical_bytes
from probantia_admission.payload import RecordError

# Hypothesis keeps its character tables in a directory; the ignored tool cache holds it, not the public tree.
set_hypothesis_home_dir(Path(__file__).resolve().parents[1] / ".tool-cache/hypothesis")


def refusal(data: bytes) -> str:
    """Return the code with which bytes are refused."""
    with pytest.raises(RecordError) as error:
        canonical_form(data)
    return error.value.code


@pytest.mark.parametrize(("bits", "text", "_"), SAMPLES)
def test_a_number_is_written_as_the_standard_writes_it(bits: str, text: str, _: object) -> None:
    """Read each sample of RFC 8785 from its own digits and from longer ones, and write it."""
    [value] = struct.unpack(">d", bytes.fromhex(bits))
    assert canonical_form(text.encode()) == text.encode()
    assert canonical_form(repr(value).encode()) == text.encode()


@pytest.mark.parametrize(
    ("written", "form"),
    [
        # From the conformance vectors of the evidence manifest toolkit, version 2 at 403b27f4.
        ("[9007199254740994]", "[9007199254740994]"),
        ("[9007199254740992.0]", "[9007199254740992]"),
        ("[1.50]", "[1.5]"),
        ("[1e20]", "[100000000000000000000]"),
        ("[1e23]", "[1e+23]"),
        ("[1e21]", "[1e+21]"),
        ("[0.000001]", "[0.000001]"),
        ("[0.0000001]", "[1e-7]"),
        ("[true, false, null]", "[true,false,null]"),
        ("[0.1]", "[0.1]"),
        ('["9007199254740993"]', '["9007199254740993"]'),
        ("[9007199254740993]", None),
        ("[0.1000000000000000001]", None),
        ("[1e-400]", None),
        # No decimal number of the standard library has an exponent of this length.
        ("[1e-9999615999999999996]", None),
        ("0e-9999615999999999996", "0"),
        ("-0.00E99999999999999999999", "0"),
        ("5e-00000000000000000000001", "0.5"),
        # The same rule at other places.
        ("-0.0", "0"),
        ("0e5", "0"),
        ("123e-2", "1.23"),
        ("-5E3", "-5000"),
    ],
)
def test_a_number_keeps_its_value_or_is_refused(written: str, form: str | None) -> None:
    """Refuse a number whose digits say another value than binary64 keeps."""
    if form is None:
        assert refusal(written.encode()) == "number_not_exact"
    else:
        assert canonical_form(written.encode()) == form.encode()


@pytest.mark.parametrize(
    ("data", "code"),
    [
        (b"\xff", "not_utf8"),
        (b"\xef\xbb\xbf[1]", "not_json"),
        (b"", "not_json"),
        (b"[1,]", "not_json"),
        (b"[01]", "not_json"),
        (b"[1] [2]", "not_json"),
        (b'{"a":1,"a":2}', "duplicate_key"),
        (b'{"x":{"a":1,"\\u0061":2}}', "duplicate_key"),
        (b"[NaN]", "non_finite_number"),
        (b"[-Infinity]", "non_finite_number"),
        (b"[1e999]", "non_finite_number"),
        (b"[-1e999]", "non_finite_number"),
        (b"[1e99999999999999999999]", "non_finite_number"),
        (b'["\\ud800"]', "invalid_unicode"),
        (b'{"\\udfff":1}', "invalid_unicode"),
        (b"[" * 65 + b"]" * 65, "nesting_too_deep"),
        (b"[" * 200_000, "nesting_too_deep"),
    ],
)
def test_bytes_that_are_no_strict_json_are_refused(data: bytes, code: str) -> None:
    """Give each kind of refusal its own code."""
    assert refusal(data) == code


def test_the_deepest_allowed_document_is_written() -> None:
    """Write a document of exactly the allowed depth."""
    data = b"[" * 64 + b"]" * 64
    assert canonical_form(data) == data


def test_members_stand_in_the_order_of_their_utf_16_units() -> None:
    """Sort as RFC 8785 does, where a letter beyond the first plane comes before some others."""
    text = (
        '{"\ufb33":1,"\U0001f600":2,"\u20ac":3,"b":4,"a":{"z":[true,null,false],"\\n":"\\u000f/"}}'
    )
    assert canonical_form(text.encode()).decode() == (
        '{"a":{"\\n":"\\u000f/","z":[true,null,false]},"b":4,"\u20ac":3,"\U0001f600":2,"\ufb33":1}'
    )


STRICT = st.recursive(
    st.none() | st.booleans() | st.integers(-(2**53) + 1, 2**53 - 1) | st.text(),
    lambda inner: st.lists(inner) | st.dictionaries(st.text(), inner),
    max_leaves=20,
)


@settings(database=None, deadline=None, max_examples=150)
@given(value=STRICT)
def test_without_fractions_it_is_the_form_of_the_records(value: Any) -> None:
    """Agree with the writer of the records wherever that one has a form."""
    written = json.dumps(value, indent=1, ensure_ascii=False).encode()
    assert canonical_form(written) == canonical_bytes(value)


@settings(database=None, deadline=None, max_examples=300)
@given(value=st.floats(allow_nan=False, allow_infinity=False))
@example(value=5e-324)
@example(value=1e21)
@example(value=999999999999999900000.0)
@example(value=1e-6)
@example(value=1e-7)
def test_any_number_reads_back_as_itself(value: float) -> None:
    """Write the shortest digits, in one of the forms of ECMAScript, that give the number back."""
    text = canonical_form(repr(value).encode()).decode()
    assert float(text) == value and Decimal(text) == Decimal(repr(value))
    assert canonical_form(text.encode()).decode() == text
    size = abs(value)
    assert ("e" in text) == (value != 0 and not 1e-6 <= size < 1e21)
    assert ("." in text.partition("e")[0]) == (
        not value.is_integer()
        and "e" not in text
        or ("e" in text and len(text.strip("-").partition("e")[0]) > 1)
    )
    assert math.copysign(1, float(text)) == math.copysign(1, value) or value == 0


@settings(database=None, deadline=None, max_examples=300)
@given(
    digits=st.integers(0, 10**20),
    exponent=st.integers(-(10**30), 10**30) | st.integers(-340, 310),
)
@example(digits=1, exponent=-9999615999999999996)
@example(digits=0, exponent=10**30)
def test_an_exponent_of_any_length_is_read_or_refused(digits: int, exponent: int) -> None:
    """Say of every whole number with an exponent whether binary64 keeps it, by exact fractions."""
    written = f"{digits}e{exponent}"
    try:
        answer = canonical_form(written.encode()).decode()
    except RecordError as error:
        answer = error.code
    value = float(written)
    near = digits > 0 and abs(exponent) < 400  # farther away no digits come back into the range
    kept = near and not math.isinf(value)
    exact = kept and Fraction(digits) * Fraction(10) ** exponent == Fraction(repr(value))
    refused = "non_finite_number" if math.isinf(value) else "number_not_exact"
    assert (float(answer) == value) if exact or digits == 0 else (answer == refused)
