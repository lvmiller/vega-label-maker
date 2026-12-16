from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from typing import Mapping, Optional

from dateutil.relativedelta import relativedelta

from labelmaker.dates import DateError, parse_date

FIELD_LABELS: dict[str, str] = {
    "batch": "Batch #",
    "mfg_date": "Manufacturer Date",
    "exp_date": "Expiration Date",
    "quantity": "Quantity",
}
MAX_QUANTITY = 100_000


@dataclass(frozen=True)
class LabelRecord:
    batch: str
    mfg_date: date
    exp_date: date
    quantity: int


@dataclass(frozen=True)
class FieldMessage:
    field: str
    message: str


@dataclass(frozen=True)
class ValidationResult:
    record: Optional[LabelRecord]
    errors: tuple[FieldMessage, ...]
    warnings: tuple[FieldMessage, ...]


def valid_batch_input(value: str) -> bool:
    # Allow clearing the field while editing. Export still requires a value.
    return re.fullmatch(r"[0-9]*", value) is not None


def validate(values: Mapping[str, str], today: date) -> ValidationResult:
    cleaned = {key: values.get(key, "").strip() for key in FIELD_LABELS}
    errors: list[FieldMessage] = []
    dates: dict[str, date] = {}
    quantity = 0

    for key, label in FIELD_LABELS.items():
        value = cleaned[key]
        if not value:
            errors.append(FieldMessage(key, f"{label} is required."))
        elif key == "batch" and not valid_batch_input(values[key]):
            errors.append(FieldMessage(key, "Batch # must contain only digits (0-9)."))
        elif key in ("mfg_date", "exp_date"):
            try:
                dates[key] = parse_date(value)
            except DateError as err:
                errors.append(FieldMessage(key, f"{label}: {err}"))
        elif key == "quantity":
            if not re.fullmatch(r"[0-9]+", value):
                errors.append(FieldMessage(key, "Quantity must be a whole number, like 25."))
            else:
                # Bound conversion even for an accidentally scanned long barcode.
                digits = value.lstrip("0") or "0"
                if len(digits) > len(str(MAX_QUANTITY)):
                    errors.append(FieldMessage(key, f"Quantity must be {MAX_QUANTITY:,} or less."))
                else:
                    quantity = int(digits)
                    if quantity < 1:
                        errors.append(FieldMessage(key, "Quantity must be at least 1."))
                    elif quantity > MAX_QUANTITY:
                        errors.append(FieldMessage(key, f"Quantity must be {MAX_QUANTITY:,} or less."))

    mfg = dates.get("mfg_date")
    exp = dates.get("exp_date")
    if mfg is not None and exp is not None and exp <= mfg:
        errors.append(FieldMessage(
            "exp_date",
            f"{FIELD_LABELS['exp_date']} ({exp}) must be later than {FIELD_LABELS['mfg_date']} ({mfg}).",
        ))
    if mfg is not None and mfg > today:
        errors.append(FieldMessage("mfg_date", f"{FIELD_LABELS['mfg_date']} ({mfg}) is in the future."))

    if errors:
        return ValidationResult(None, tuple(errors), ())

    record = LabelRecord(cleaned["batch"], dates["mfg_date"], dates["exp_date"], quantity)
    warnings: list[FieldMessage] = []
    if record.mfg_date < today - relativedelta(months=3):
        warnings.append(FieldMessage(
            "mfg_date", f"{FIELD_LABELS['mfg_date']} {record.mfg_date} is more than 3 months in the past.",
        ))
    if record.exp_date < today:
        warnings.append(FieldMessage(
            "exp_date", f"{FIELD_LABELS['exp_date']} {record.exp_date} has already passed.",
        ))
    return ValidationResult(record, (), tuple(warnings))
