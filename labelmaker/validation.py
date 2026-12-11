from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from typing import Mapping, Optional

from labelmaker.dates import DateError, parse_date

FIELD_LABELS: dict[str, str] = {
    "part_number": "Part Number",
    "revision": "Revision",
    "batch": "Batch #",
    "mfg_date": "Manufacturer Date",
    "exp_date": "Expiration Date",
    "quantity": "Quantity",
}
MAX_QUANTITY = 100_000


@dataclass(frozen=True)
class LabelRecord:
    part_number: str
    revision: str
    batch: str
    mfg_date: date
    exp_date: date
    quantity: int


@dataclass(frozen=True)
class FieldError:
    field: str
    message: str


@dataclass(frozen=True)
class ValidationResult:
    record: Optional[LabelRecord]
    errors: tuple[FieldError, ...]
    warnings: tuple[str, ...]


def validate(values: Mapping[str, str], today: date) -> ValidationResult:
    cleaned = {key: values.get(key, "").strip() for key in FIELD_LABELS}
    errors: list[FieldError] = []
    dates: dict[str, date] = {}
    quantity = 0

    for key, label in FIELD_LABELS.items():
        value = cleaned[key]
        if not value:
            errors.append(FieldError(key, f"{label} is required."))
        elif key in ("mfg_date", "exp_date"):
            try:
                dates[key] = parse_date(value)
            except DateError as err:
                errors.append(FieldError(key, f"{label}: {err}"))
        elif key == "quantity":
            if not re.fullmatch(r"[0-9]+", value):
                errors.append(FieldError(key, "Quantity must be a whole number, like 25."))
            else:
                # Bound conversion even for an accidentally scanned long barcode.
                digits = value.lstrip("0") or "0"
                if len(digits) > len(str(MAX_QUANTITY)):
                    errors.append(FieldError(key, f"Quantity must be {MAX_QUANTITY:,} or less."))
                else:
                    quantity = int(digits)
                    if quantity < 1:
                        errors.append(FieldError(key, "Quantity must be at least 1."))
                    elif quantity > MAX_QUANTITY:
                        errors.append(FieldError(key, f"Quantity must be {MAX_QUANTITY:,} or less."))

    mfg = dates.get("mfg_date")
    exp = dates.get("exp_date")
    if mfg is not None and exp is not None and exp <= mfg:
        errors.append(FieldError(
            "exp_date",
            f"{FIELD_LABELS['exp_date']} ({exp}) must be later than {FIELD_LABELS['mfg_date']} ({mfg}).",
        ))
    if mfg is not None and mfg > today:
        errors.append(FieldError("mfg_date", f"{FIELD_LABELS['mfg_date']} ({mfg}) is in the future."))

    if errors:
        return ValidationResult(None, tuple(errors), ())

    record = LabelRecord(
        cleaned["part_number"], cleaned["revision"], cleaned["batch"],
        dates["mfg_date"], dates["exp_date"], quantity,
    )
    warnings = (
        (f"{FIELD_LABELS['exp_date']} {record.exp_date} has already passed.",)
        if record.exp_date < today else ()
    )
    return ValidationResult(record, (), warnings)
