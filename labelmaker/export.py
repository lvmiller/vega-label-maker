from __future__ import annotations

import csv
import itertools
import os
import tempfile
from pathlib import Path

from labelmaker.validation import LabelRecord

CSV_HEADER = (
    "Batch #",
    "Mfg Date (YYYY-MM-DD)",
    "Mfg Date (YYMMDD)",
    "Exp Date(YYYY-MM-DD)",
    "Exp Date(YYMMDD)",
)


def write_csv(path: Path, record: LabelRecord) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(CSV_HEADER)
            row = (
                record.batch,
                record.mfg_date.isoformat(),
                record.mfg_date.strftime("%y%m%d"),
                record.exp_date.isoformat(),
                record.exp_date.strftime("%y%m%d"),
            )
            writer.writerows(itertools.repeat(row, record.quantity))
        os.replace(tmp, path)
    except Exception:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise
