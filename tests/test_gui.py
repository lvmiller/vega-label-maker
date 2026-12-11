from __future__ import annotations

from datetime import date

import pytest

tk = pytest.importorskip("tkinter")

from labelmaker import gui

GOOD = {
    "part_number": " PN-1 ", "revision": "A", "batch": "B123",
    "mfg_date": "03/04/2025", "exp_date": "March 4, 2027", "quantity": "3",
}


@pytest.fixture
def app(tmp_path):
    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip("no display")
    root.withdraw()
    try:
        yield gui.LabelMakerApp(root, tmp_path / "out.csv", today=lambda: date(2026, 11, 13))
    finally:
        root.destroy()


@pytest.fixture
def dialogs(monkeypatch):
    errors, warnings = [], []
    monkeypatch.setattr(gui.messagebox, "showerror", lambda *args, **kwargs: errors.append(args))

    def confirm(*args, **kwargs):
        warnings.append(args)
        return True

    monkeypatch.setattr(gui.messagebox, "askyesno", confirm)
    return errors, warnings


def fill(app, **changes):
    values = dict(GOOD, **changes)
    for key, value in values.items():
        app.entries[key].insert(0, value)
    return values


def test_export_writes_rows_and_clears_form(app, dialogs):
    fill(app)
    assert app.export() is True
    assert app.output_path.read_bytes() == (
        b"Part Number,Revision,Batch #,Manufacturer Date,Expiration Date\r\n"
        + b"PN-1,A,B123,2025-03-04,2027-03-04\r\n" * 3
    )
    assert all(entry.get() == "" for entry in app.entries.values())
    assert "Saved 3 rows to" in app.status.get()
    assert dialogs[0] == []


def test_invalid_entries_block_export_and_keep_form(app, dialogs):
    values = fill(app, exp_date="01/01/2025")
    assert app.export() is False
    assert not app.output_path.exists()
    assert {key: entry.get() for key, entry in app.entries.items()} == values
    assert len(dialogs[0]) == 1
    assert "must be later than" in dialogs[0][0][1]


@pytest.mark.parametrize("answer", [False, True])
def test_expired_warning(app, dialogs, monkeypatch, answer):
    values = fill(app, exp_date="11/12/2026")

    def confirm(*args, **kwargs):
        dialogs[1].append(args)
        return answer

    monkeypatch.setattr(gui.messagebox, "askyesno", confirm)
    assert app.export() is answer
    assert app.output_path.exists() is answer
    assert len(dialogs[1]) == 1
    assert "2026-11-12 has already passed" in dialogs[1][0][1]
    if not answer:
        assert {key: entry.get() for key, entry in app.entries.items()} == values


def test_write_failure_shows_error_and_keeps_form(app, dialogs, monkeypatch):
    values = fill(app)

    def locked(*args):
        raise PermissionError("locked")

    monkeypatch.setattr(gui, "write_csv", locked)
    assert app.export() is False
    assert not app.output_path.exists()
    assert {key: entry.get() for key, entry in app.entries.items()} == values
    assert len(dialogs[0]) == 1
    assert "close it and try again" in dialogs[0][0][1]
