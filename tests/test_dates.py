from __future__ import annotations

import pytest

from labelmaker.dates import DateError, parse_date


@pytest.mark.parametrize(
    "text, expected",
    [(text, "2025-03-04") for text in (
        "03/04/2025", "3/4/2025", "3/4/25", "03-04-2025", "03.04.2025",
        "2025-03-04", "2025/3/4", "20250304", "03042025", "030425",
        "March 4, 2025", "Mar 4 2025", "4-Mar-2025", "04MAR2025",
        "  03/04/2025  ",
    )] + [("2024-02-29", "2024-02-29")],
)
def test_parses_supported_formats(text, expected):
    assert parse_date(text).isoformat() == expected


@pytest.mark.parametrize("text", [
    "13/04/2025", "02/30/2025", "03/2027", "March 2027", "250304",
    "12345", "hello", "1", "03/04/1850", "",
])
def test_rejects(text):
    with pytest.raises(DateError):
        parse_date(text)


def test_month_year_only_message_mentions_day():
    with pytest.raises(DateError) as err:
        parse_date("03/2027")
    assert "day" in str(err.value)
