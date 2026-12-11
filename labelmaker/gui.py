from __future__ import annotations

import ctypes
import sys
import tkinter as tk
import traceback
from datetime import date, datetime
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import Callable, Optional

from labelmaker.dates import DateError, parse_date
from labelmaker.export import write_csv
from labelmaker.settings import APP_NAME, load_output_path, save_output_path
from labelmaker.validation import FIELD_LABELS, validate


class LabelMakerApp:
    def __init__(
        self, root: tk.Tk, output_path: Path, today: Callable[[], date] = date.today,
    ):
        self.root = root
        self.output_path = output_path
        self._today = today
        self.status = tk.StringVar(root)
        self._path_var = tk.StringVar(root, value=str(output_path))
        self.entries: dict[str, ttk.Entry] = {}
        self._labels: dict[str, ttk.Label] = {}

        root.title(APP_NAME)
        root.resizable(True, False)
        root.columnconfigure(0, weight=1)
        frame = ttk.Frame(root, padding=10)
        frame.grid(sticky="nsew")
        frame.columnconfigure(1, weight=1)

        keys = list(FIELD_LABELS)
        for row, (key, label) in enumerate(FIELD_LABELS.items()):
            self._labels[key] = ttk.Label(frame, text=label)
            self._labels[key].grid(row=row, column=0, sticky="w", padx=(0, 10), pady=4)
            entry = ttk.Entry(frame, width=40)
            entry.grid(row=row, column=1, sticky="ew", pady=4)
            self.entries[key] = entry
            next_key = keys[row + 1] if row + 1 < len(keys) else None
            for sequence in ("<Return>", "<KP_Enter>"):
                entry.bind(sequence, lambda event, target=next_key: self._advance(target))
            entry.bind("<FocusIn>", lambda event: self._select(event.widget))
            if key in ("mfg_date", "exp_date"):
                entry.bind("<FocusOut>", lambda event: self._normalize_date(event.widget))

        row = len(keys)
        ttk.Label(frame, text="Save to:").grid(row=row, column=0, sticky="w", pady=8)
        ttk.Label(frame, textvariable=self._path_var, wraplength=380).grid(
            row=row, column=1, sticky="w", pady=8,
        )
        ttk.Button(frame, text="Change…", command=self._change_path).grid(
            row=row, column=2, padx=(10, 0),
        )
        ttk.Button(frame, text="Export CSV (Ctrl+S)", command=self.export).grid(
            row=row + 1, column=1, sticky="w", pady=8,
        )
        ttk.Button(frame, text="Clear", command=self.clear).grid(
            row=row + 1, column=2, padx=(10, 0), pady=8,
        )
        ttk.Label(frame, textvariable=self.status, wraplength=550).grid(
            row=row + 2, column=0, columnspan=3, sticky="w",
        )
        root.bind("<Control-s>", self._export_shortcut)
        root.bind("<Control-S>", self._export_shortcut)
        root.after_idle(lambda: self._focus("part_number"))

    @staticmethod
    def _select(entry: ttk.Entry) -> None:
        entry.select_range(0, "end")
        entry.icursor("end")

    def _focus(self, key: str) -> None:
        entry = self.entries[key]
        entry.focus_set()
        self._select(entry)

    def _advance(self, key: Optional[str]) -> str:
        if key is not None:
            self._focus(key)
        return "break"

    @staticmethod
    def _normalize_date(entry: ttk.Entry) -> None:
        if not entry.get().strip():
            return
        try:
            value = parse_date(entry.get()).isoformat()
        except DateError:
            return
        entry.delete(0, "end")
        entry.insert(0, value)

    def _export_shortcut(self, event: tk.Event) -> str:
        self.export()
        return "break"

    def _reset_labels(self) -> None:
        for label in self._labels.values():
            label.configure(foreground="")

    def _clear_entries(self) -> None:
        for entry in self.entries.values():
            entry.delete(0, "end")
        self._focus("part_number")

    def export(self) -> bool:
        self._reset_labels()
        result = validate({key: entry.get() for key, entry in self.entries.items()}, self._today())
        if result.errors:
            for error in result.errors:
                self._labels[error.field].configure(foreground="red")
            messagebox.showerror(
                "Please fix these entries", "\n".join(error.message for error in result.errors),
                parent=self.root,
            )
            self._focus(result.errors[0].field)
            return False
        if result.warnings and not messagebox.askyesno(
            "Please check", "\n".join(result.warnings) + "\n\nExport anyway?", parent=self.root,
        ):
            self._focus("exp_date")
            return False

        record = result.record
        assert record is not None  # Validation supplies a record exactly when there are no errors.
        try:
            write_csv(self.output_path, record)
        except OSError as err:
            messagebox.showerror(
                "Could not save",
                f"Could not save the CSV to:\n{self.output_path}\n\n{err}\n\n"
                "If VEGA or Excel has this file open, close it and try again.",
                parent=self.root,
            )
            return False
        self.status.set(
            f"Saved {record.quantity} rows to {self.output_path} at {datetime.now():%H:%M:%S}"
        )
        self._clear_entries()
        return True

    def clear(self) -> None:
        self._clear_entries()
        self._reset_labels()
        self.status.set("")

    def _change_path(self) -> None:
        chosen = filedialog.asksaveasfilename(
            parent=self.root, title="Choose the CSV file VEGA reads",
            initialdir=str(self.output_path.parent), initialfile=self.output_path.name,
            defaultextension=".csv", filetypes=[("CSV files", "*.csv"), ("All files", "*.*")],
            confirmoverwrite=False,
        )
        if not chosen:
            return
        self.output_path = Path(chosen)
        self._path_var.set(str(self.output_path))
        try:
            save_output_path(self.output_path)
        except OSError as err:
            messagebox.showerror(
                "Could not remember this location",
                f"{err}\n\nThe app will still use it until it is closed.", parent=self.root,
            )


def main() -> None:
    if sys.platform == "win32":
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except (AttributeError, OSError):
            pass
    root = tk.Tk()

    def report_error(exc, val, tb):
        messagebox.showerror(
            "Unexpected error", "".join(traceback.format_exception(exc, val, tb))[-2000:],
            parent=root,
        )

    root.report_callback_exception = report_error
    LabelMakerApp(root, load_output_path())
    root.mainloop()
