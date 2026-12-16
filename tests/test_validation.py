from __future__ import annotations

from datetime import date

import pytest

from labelmaker.validation import FIELD_LABELS, FieldMessage, LabelRecord, validate

TODAY = date(2026, 11, 13)
GOOD = {
    "batch": "00123",
    "mfg_date": "09/04/2026", "exp_date": "03/04/2027", "quantity": "25",
}


def test_valid_input_builds_record():
    result = validate(GOOD, TODAY)
    assert result.errors == ()
    assert result.warnings == ()
    assert result.record == LabelRecord(
        "00123", date(2026, 9, 4), date(2027, 3, 4), 25,
    )


@pytest.mark.parametrize("key, label", FIELD_LABELS.items())
def test_each_blank_field_is_required(key, label):
    result = validate(dict(GOOD, **{key: "   "}), TODAY)
    assert FieldMessage(key, f"{label} is required.") in result.errors
    assert result.record is None


@pytest.mark.parametrize("batch", ["B123", "12#3", "-123", "1.23", "1 23", " 123 ", "１２３"])
def test_batch_requires_ascii_digits(batch):
    result = validate(dict(GOOD, batch=batch), TODAY)
    assert result.record is None
    assert result.errors == (FieldMessage("batch", "Batch # must contain only digits (0-9)."),)


def test_errors_are_collected():
    result = validate(dict(GOOD, batch="", quantity="abc"), TODAY)
    assert result.errors == (
        FieldMessage("batch", "Batch # is required."),
        FieldMessage("quantity", "Quantity must be a whole number, like 25."),
    )
    assert result.record is None


def test_unreadable_date():
    result = validate(dict(GOOD, mfg_date="hello"), TODAY)
    assert len(result.errors) == 1
    assert result.errors[0].field == "mfg_date"
    assert result.errors[0].message.startswith("Manufacturer Date: ")
    assert result.record is None


@pytest.mark.parametrize("expiration", ["2026-09-04", "2026-09-03"])
def test_expiration_must_be_after_manufacture(expiration):
    result = validate(dict(GOOD, exp_date=expiration), TODAY)
    assert result.errors == (FieldMessage(
        "exp_date",
        f"Expiration Date ({expiration}) must be later than Manufacturer Date (2026-09-04).",
    ),)
    assert result.record is None
    assert result.warnings == ()


def test_future_manufacture_date():
    result = validate(dict(GOOD, mfg_date="11/14/2026"), TODAY)
    assert result.errors == (FieldMessage(
        "mfg_date", "Manufacturer Date (2026-11-14) is in the future.",
    ),)
    assert result.record is None
    assert validate(dict(GOOD, mfg_date="11/13/2026", exp_date="2027-01-01"), TODAY).record


@pytest.mark.parametrize("today, cutoff, older", [
    (TODAY, "2026-08-13", "2026-08-12"),
    (date(2026, 1, 31), "2025-10-31", "2025-10-30"),
    (date(2025, 5, 31), "2025-02-28", "2025-02-27"),
    (date(2024, 5, 31), "2024-02-29", "2024-02-28"),
])
def test_manufacture_warning_uses_three_calendar_months(today, cutoff, older):
    current = validate(dict(GOOD, mfg_date=cutoff), today)
    assert current.record is not None
    assert current.warnings == ()
    old = validate(dict(GOOD, mfg_date=older), today)
    assert old.record is not None
    assert old.warnings == (FieldMessage(
        "mfg_date", f"Manufacturer Date {older} is more than 3 months in the past.",
    ),)


def test_expired_warns_but_allows():
    result = validate(dict(GOOD, exp_date="11/12/2026"), TODAY)
    assert result.errors == ()
    assert result.record is not None
    assert result.warnings == (FieldMessage("exp_date", "Expiration Date 2026-11-12 has already passed."),)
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
        assert result.errors == (FieldMessage("quantity", message),)
        assert result.record is None
    else:
        assert result.errors == ()
        assert result.record.quantity == expected
