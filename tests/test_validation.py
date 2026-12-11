from __future__ import annotations

from datetime import date

import pytest

from labelmaker.validation import FIELD_LABELS, FieldError, LabelRecord, validate

TODAY = date(2026, 11, 13)
GOOD = {
    "part_number": " PN-1 ", "revision": "A", "batch": "B123",
    "mfg_date": "03/04/2025", "exp_date": "03/04/2027", "quantity": "25",
}


def test_valid_input_builds_record():
    result = validate(GOOD, TODAY)
    assert result.errors == ()
    assert result.warnings == ()
    assert result.record == LabelRecord(
        "PN-1", "A", "B123", date(2025, 3, 4), date(2027, 3, 4), 25,
    )


@pytest.mark.parametrize("key, label", FIELD_LABELS.items())
def test_each_blank_field_is_required(key, label):
    result = validate(dict(GOOD, **{key: "   "}), TODAY)
    assert FieldError(key, f"{label} is required.") in result.errors
    assert result.record is None


def test_errors_are_collected():
    result = validate(dict(GOOD, part_number="", quantity="abc"), TODAY)
    assert result.errors == (
        FieldError("part_number", "Part Number is required."),
        FieldError("quantity", "Quantity must be a whole number, like 25."),
    )
    assert result.record is None


def test_unreadable_date():
    result = validate(dict(GOOD, mfg_date="hello"), TODAY)
    assert len(result.errors) == 1
    assert result.errors[0].field == "mfg_date"
    assert result.errors[0].message.startswith("Manufacturer Date: ")
    assert result.record is None


@pytest.mark.parametrize("expiration", ["2025-03-04", "2025-03-03"])
def test_expiration_must_be_after_manufacture(expiration):
    result = validate(dict(GOOD, exp_date=expiration), TODAY)
    assert result.errors == (FieldError(
        "exp_date",
        f"Expiration Date ({expiration}) must be later than Manufacturer Date (2025-03-04).",
    ),)
    assert result.record is None
    assert result.warnings == ()


def test_future_manufacture_date():
    result = validate(dict(GOOD, mfg_date="11/14/2026"), TODAY)
    assert result.errors == (FieldError(
        "mfg_date", "Manufacturer Date (2026-11-14) is in the future.",
    ),)
    assert result.record is None
    assert validate(dict(GOOD, mfg_date="11/13/2026", exp_date="2027-01-01"), TODAY).record


def test_expired_warns_but_allows():
    result = validate(dict(GOOD, exp_date="11/12/2026"), TODAY)
    assert result.errors == ()
    assert result.record is not None
    assert result.warnings == ("Expiration Date 2026-11-12 has already passed.",)
    assert validate(dict(GOOD, exp_date="11/13/2026"), TODAY).warnings == ()


@pytest.mark.parametrize("quantity, message, expected", [
    ("0", "Quantity must be at least 1.", None),
    ("-3", "Quantity must be a whole number, like 25.", None),
    ("2.5", "Quantity must be a whole number, like 25.", None),
    ("abc", "Quantity must be a whole number, like 25.", None),
    ("1,000", "Quantity must be a whole number, like 25.", None),
    ("100001", "Quantity must be 100,000 or less.", None),
    ("0123456789012", "Quantity must be 100,000 or less.", None),
    ("100000", None, 100000),
    ("025", None, 25),
])
def test_quantity_rules(quantity, message, expected):
    result = validate(dict(GOOD, quantity=quantity), TODAY)
    if message:
        assert result.errors == (FieldError("quantity", message),)
        assert result.record is None
    else:
        assert result.errors == ()
        assert result.record.quantity == expected
