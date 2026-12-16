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
from labelmaker.validation import FIELD_LABELS, valid_batch_input, validate

MIN_SCAN_CHARS = 4
MAX_SCAN_GAP_MS = 35
SCAN_IDLE_MS = 150


class LabelMakerApp:
    def __init__(
        self, root: tk.Tk, output_path: Path, today: Callable[[], date] = date.today,
    ):
        self.root = root
        self.output_path = output_path
        self._today = today
        self.status = tk.StringVar(root)
        self._path_var = tk.StringVar(root, value=str(output_path))
        self._scan_timer: Optional[str] = None
        self._scan_length = 0
        self._last_key_ms = 0
        self.entries: dict[str, ttk.Entry] = {}
        self._labels: dict[str, ttk.Label] = {}

        root.title(APP_NAME)
        root.resizable(True, False)
        root.columnconfigure(0, weight=1)
        frame = ttk.Frame(root, padding=10)
        frame.grid(sticky="nsew")
        frame.columnconfigure(1, weight=1)

        keys = list(FIELD_LABELS)
        self._first_key = keys[0]
        for row, (key, label) in enumerate(FIELD_LABELS.items()):
            self._labels[key] = ttk.Label(frame, text=label)
            self._labels[key].grid(row=row, column=0, sticky="w", padx=(0, 10), pady=4)
            entry = ttk.Entry(frame, width=40)
            if key == "batch":
                entry.configure(validate="key", validatecommand=(entry.register(valid_batch_input), "%P"))
            entry.grid(row=row, column=1, sticky="ew", pady=4)
            self.entries[key] = entry
            next_key = keys[row + 1] if row + 1 < len(keys) else None
            for sequence in ("<Return>", "<KP_Enter>"):
                entry.bind(sequence, lambda event, target=next_key: self._advance(target))
            entry.bind("<FocusIn>", lambda event: self._select(event.widget))
            if key != "quantity":
                entry.bind("<KeyPress>", lambda event, target=next_key: self._scan_key(event, target))
                entry.bind("<ButtonPress>", self._cancel_scan)
                entry.bind("<FocusOut>", self._cancel_scan)
            if key in ("mfg_date", "exp_date"):
                entry.bind("<FocusOut>", lambda event: self._normalize_date(event.widget), add="+")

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
        root.after_idle(self._focus, self._first_key)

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

    def _cancel_scan(self, event: Optional[tk.Event] = None) -> None:
        if self._scan_timer is not None:
            self.root.after_cancel(self._scan_timer)
            self._scan_timer = None
        self._scan_length = 0

    def _scan_key(self, event: tk.Event, target: Optional[str]) -> None:
        # A keyboard scanner may send Shift between uppercase letters.
        if event.keysym in ("Shift_L", "Shift_R", "Caps_Lock"):
            return
        gap = event.time - self._last_key_ms
        previous = self._scan_length if 0 <= gap <= MAX_SCAN_GAP_MS else 0
        self._cancel_scan()
        if not event.char or not event.char.isprintable():
            return

        self._last_key_ms = event.time
        self._scan_length = previous + 1
        if self._scan_length >= MIN_SCAN_CHARS:
            self._scan_timer = self.root.after(SCAN_IDLE_MS, self._finish_scan, event.widget, target)

    def _finish_scan(self, entry: ttk.Entry, target: Optional[str]) -> None:
        self._scan_timer = None
        # Only a whole-field scan qualifies, not a fast edit within typed text.
        if self.root.focus_get() is entry and entry.index("end") == self._scan_length:
            self._advance(target)
        self._scan_length = 0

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
        self._cancel_scan()
        for entry in self.entries.values():
            entry.delete(0, "end")
        self._focus(self._first_key)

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
        if result.warnings:
            field = result.warnings[0].field
            message = "\n".join(warning.message for warning in result.warnings)
            if not messagebox.askyesno(
                f"Confirm {FIELD_LABELS[field]}", f"{message}\n\nExport with these dates?",
                parent=self.root, default=messagebox.NO,
            ):
                self._focus(field)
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
