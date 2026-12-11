from __future__ import annotations

import csv
from dataclasses import replace
from datetime import date

import pytest

from labelmaker import export
from labelmaker.validation import LabelRecord

REC = LabelRecord("PN-1", "A", "B123", date(2025, 3, 4), date(2027, 3, 4), 3)


def test_writes_header_and_one_row_per_unit(tmp_path):
    path = tmp_path / "out.csv"
    export.write_csv(path, REC)
    assert path.read_bytes() == (
        b"Part Number,Revision,Batch #,Manufacturer Date,Expiration Date\r\n"
        + b"PN-1,A,B123,2025-03-04,2027-03-04\r\n" * 3
    )


def test_overwrites_existing_file(tmp_path):
    path = tmp_path / "out.csv"
    export.write_csv(path, replace(REC, quantity=5))
    export.write_csv(path, replace(REC, quantity=2))
    assert path.read_text().splitlines() == [
        "Part Number,Revision,Batch #,Manufacturer Date,Expiration Date",
        "PN-1,A,B123,2025-03-04,2027-03-04",
        "PN-1,A,B123,2025-03-04,2027-03-04",
    ]
    assert list(path.parent.iterdir()) == [path]


def test_quotes_commas(tmp_path):
    path = tmp_path / "out.csv"
    export.write_csv(path, replace(REC, part_number="PN,1"))
    with path.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.reader(stream))
    assert rows[1] == ["PN,1", "A", "B123", "2025-03-04", "2027-03-04"]


def test_creates_missing_folder(tmp_path):
    path = tmp_path / "a" / "b" / "out.csv"
    export.write_csv(path, REC)
    assert b"PN-1,A,B123" in path.read_bytes()


def test_failed_replace_keeps_old_file_and_no_temp(tmp_path, monkeypatch):
    path = tmp_path / "out.csv"
    path.write_bytes(b"old")

    def locked(*args):
        raise PermissionError("locked")

    monkeypatch.setattr(export.os, "replace", locked)
    with pytest.raises(PermissionError, match="locked"):
        export.write_csv(path, REC)
    assert path.read_bytes() == b"old"
    assert list(path.parent.iterdir()) == [path]
