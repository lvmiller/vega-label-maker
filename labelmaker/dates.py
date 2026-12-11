from __future__ import annotations

import re
from datetime import date, datetime

from dateutil import parser


class DateError(ValueError):
    """A date entry error suitable for showing to an operator."""


def parse_date(text: str) -> date:
    s = text.strip()
    if not s:
        raise DateError("Enter a date.")

    numeric = re.fullmatch(r"[0-9]+", s)
    separated = re.fullmatch(r"(\d{1,4})\s*([/.-])\s*(\d{1,2})\s*\2\s*(\d{1,4})", s)
    if numeric:
        if len(s) == 8 and 1900 <= int(s[:4]) <= 2099:
            y, m, d = int(s[:4]), int(s[4:6]), int(s[6:])
        elif len(s) == 8:
            m, d, y = int(s[:2]), int(s[2:4]), int(s[4:])
        elif len(s) == 6:
            m, d, y = int(s[:2]), int(s[2:4]), 2000 + int(s[4:])
        else:
            raise DateError(f"'{s}' is not a date. Use MM/DD/YYYY.")
        result = _calendar_date(s, y, m, d)
    elif separated:
        a, _, b, c = separated.groups()
        if len(a) == 4 and len(c) <= 2:
            y, m, d = int(a), int(b), int(c)
        elif len(a) <= 2 and len(c) in (2, 4):
            m, d = int(a), int(b)
            y = 2000 + int(c) if len(c) == 2 else int(c)
        else:
            raise DateError(f"'{s}' is not a date. Use MM/DD/YYYY.")
        result = _calendar_date(s, y, m, d)
    elif re.fullmatch(r"\d{1,4}\s*[/.-]\s*\d{1,4}", s):
        raise DateError(f"'{s}' is missing the day. Enter a full date: MM/DD/YYYY.")
    else:
        try:
            result = parser.parse(
                s, default=datetime(2000, 1, 1), dayfirst=False, yearfirst=False,
            ).date()
            alternate = parser.parse(
                s, default=datetime(2001, 2, 2), dayfirst=False, yearfirst=False,
            ).date()
        except (ValueError, OverflowError) as err:
            raise DateError(
                f"'{s}' is not a date this program understands. Use MM/DD/YYYY."
            ) from err
        if result != alternate:
            raise DateError(
                f"'{s}' is missing the day, month or year. Enter a full date: MM/DD/YYYY."
            )

    if not 1900 <= result.year <= 2099:
        raise DateError(f"'{s}': the year must be between 1900 and 2099.")
    return result


def _calendar_date(text: str, year: int, month: int, day: int) -> date:
    try:
        return date(year, month, day)
    except ValueError as err:
        raise DateError(f"'{text}' is not a real calendar date.") from err
