# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-ADMISSION — the canonical form of JSON with any number
"""Write the RFC 8785 form of a JSON document whose numbers may have a fraction or an exponent.

The records of this package hold no such number, and :mod:`probantia_admission._strict_json` refuses
one. The files that somebody else refers to may hold them. A number is written as RFC 8785 asks:
as the shortest digits that read back as the same IEEE 754 binary64 value. A number whose own digits
say another value than these is refused, because two documents that differ would share one form.
"""

from __future__ import annotations

import json
from decimal import Decimal
from typing import NoReturn

from probantia_admission.payload import RecordError

type _Json = None | bool | float | str | list[_Json] | dict[str, _Json]

MAX_DEPTH = 64
# Below this power of ten a number is written without an exponent, and above the other one also.
_LAST_PLAIN, _FIRST_PLAIN = 21, -6


def _number_text(value: float) -> str:
    """Return a finite number as ECMAScript writes it, which RFC 8785 prescribes."""
    if value == 0:
        return "0"
    written = Decimal(repr(value))
    parts, point = written.as_tuple(), written.adjusted() + 1
    digits = "".join(map(str, parts.digits)).rstrip("0")
    if point > _LAST_PLAIN or point <= _FIRST_PLAIN:
        fraction = f".{digits[1:]}" if digits[1:] else ""
        text = f"{digits[0]}{fraction}e{point - 1:+d}"
    elif point <= 0:
        text = "0." + "0" * -point + digits
    elif len(digits) <= point:
        text = digits.ljust(point, "0")
    else:
        text = f"{digits[:point]}.{digits[point:]}"
    return "-" * parts.sign + text


def _number(text: str) -> float:
    value = float(text)
    if value in (float("inf"), float("-inf")):
        raise RecordError("non_finite_number", "a number is beyond the range of binary64")
    if not _is_kept(text, value):
        raise RecordError("number_not_exact", "a number says another value than binary64 keeps")
    return value


def _is_kept(text: str, value: float) -> bool:
    """Whether a text says exactly the value that its shortest digits say."""
    if value == 0:  # the digits decide, because no Decimal holds an exponent of any length
        return not text.lower().partition("e")[0].strip("-0.")
    return Decimal(text) == Decimal(_number_text(value))


def _constant(_: str) -> NoReturn:
    raise RecordError("non_finite_number", "NaN and infinities are not JSON numbers")


def _members(pairs: list[tuple[str, _Json]]) -> dict[str, _Json]:
    if len({name for name, _ in pairs}) != len(pairs):
        raise RecordError("duplicate_key", "an object repeats a key")
    return dict(pairs)


def _written(value: _Json, depth: int) -> str:
    if depth > MAX_DEPTH:
        raise RecordError("nesting_too_deep", f"nesting exceeds {MAX_DEPTH} levels")
    if isinstance(value, dict):
        ordered = sorted(value.items(), key=lambda member: member[0].encode("utf-16-be"))
        return "{" + ",".join(f"{_quoted(k)}:{_written(v, depth + 1)}" for k, v in ordered) + "}"
    if isinstance(value, list):
        return "[" + ",".join(_written(one, depth + 1) for one in value) + "]"
    if value is None or isinstance(value, str | bool):
        return _quoted(value)
    return _number_text(value)


def _quoted(value: str | bool | None) -> str:
    return json.dumps(value, ensure_ascii=False)


def canonical_form(data: bytes) -> bytes:
    """Return the RFC 8785 form of the JSON document in some bytes.

    Parameters
    ----------
    data : bytes
        The exact bytes of the document.

    Returns
    -------
    bytes
        The one form of its value, in UTF-8.

    Raises
    ------
    RecordError
        The code of the strict JSON reader for bytes that are no strict JSON, and
        ``number_not_exact`` for a number that binary64 would change.
    """
    try:
        text = data.decode("utf-8")
        value: _Json = json.loads(
            text,
            object_pairs_hook=_members,
            parse_float=_number,
            parse_int=_number,
            parse_constant=_constant,
        )
        return _written(value, 1).encode("utf-8")
    except UnicodeDecodeError:
        raise RecordError("not_utf8", "the document is not valid UTF-8") from None
    except UnicodeEncodeError:
        raise RecordError("invalid_unicode", "a string holds a lone surrogate") from None
    except RecursionError:
        raise RecordError("nesting_too_deep", "the parser's nesting limit was reached") from None
    except json.JSONDecodeError:
        raise RecordError("not_json", "the document is not one JSON value") from None
