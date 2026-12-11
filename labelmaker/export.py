from __future__ import annotations

import csv
import itertools
import os
import tempfile
from pathlib import Path

from labelmaker.validation import LabelRecord

CSV_HEADER = ("Part Number", "Revision", "Batch #", "Manufacturer Date", "Expiration Date")


def write_csv(path: Path, record: LabelRecord) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(CSV_HEADER)
            row = [
                record.part_number, record.revision, record.batch,
                record.mfg_date.isoformat(), record.exp_date.isoformat(),
            ]
            writer.writerows(itertools.repeat(row, record.quantity))
        os.replace(tmp, path)
    except Exception:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise
