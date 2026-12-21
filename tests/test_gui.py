from __future__ import annotations

from datetime import date

import pytest

tk = pytest.importorskip("tkinter")

from labelmaker import gui

GOOD = {
    "batch": "00123",
    "mfg_date": "08/13/2026", "exp_date": "March 4, 2027", "quantity": "3",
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


@pytest.fixture
def focused_app(app):
    # Map the window without the desktop reassigning focus during startup.
    app.root.overrideredirect(True)
    app.root.deiconify()
    app.root.update()
    app.entries["batch"].focus_force()
    app.root.update()
    return app


def type_digits(app, digits, gap_ms=10):
    for i, digit in enumerate(digits):
        app.root.focus_get().event_generate("<KeyPress>", keysym=digit, time=1000 + i * gap_ms)


def wait_for_scan(app):
    app.root.after(200, app.root.quit)
    app.root.mainloop()


def test_batch_rejects_non_digit_keys_and_mixed_insertions(focused_app):
    batch = focused_app.entries["batch"]
    type_digits(focused_app, "00")
    for key in ("a", "minus", "space", "period"):
        batch.event_generate("<KeyPress>", keysym=key)
    batch.insert("end", "12#34")
    assert batch.get() == "00"
    batch.delete(0, "end")
    batch.insert(0, "00123")
    assert batch.get() == "00123"


def test_scans_advance_through_dates_but_quantity_stays_manual(focused_app):
    app = focused_app
    for field, digits, expected, target in [
        ("batch", "1234", "1234", "mfg_date"),
        ("mfg_date", "03042025", "2025-03-04", "exp_date"),
        ("exp_date", "03042027", "2027-03-04", "quantity"),
        ("quantity", "1000", "1000", "quantity"),
    ]:
        type_digits(app, digits)
        assert app.root.focus_get() is app.entries[field]
        wait_for_scan(app)
        assert app.entries[field].get() == expected
        assert app.root.focus_get() is app.entries[target]
    assert not app.output_path.exists()


@pytest.mark.parametrize("digits, gap_ms", [("1234", 90), ("123", 10)])
def test_manual_or_short_input_does_not_advance(focused_app, digits, gap_ms):
    app = focused_app
    type_digits(app, digits, gap_ms)
    wait_for_scan(app)
    assert app.entries["batch"].get() == digits
    assert app.root.focus_get() is app.entries["batch"]


@pytest.mark.parametrize("suffix", ["Return", "KP_Enter", "Tab"])
def test_scan_suffix_advances_immediately_and_only_once(focused_app, suffix):
    app = focused_app
    type_digits(app, "12345")
    app.entries["batch"].event_generate(f"<{suffix}>")
    app.root.update()
    assert app.root.focus_get() is app.entries["mfg_date"]
    wait_for_scan(app)
    assert app.root.focus_get() is app.entries["mfg_date"]


def test_returning_to_a_field_cancels_pending_advance(focused_app):
    app = focused_app
    type_digits(app, "1234")
    app.entries["exp_date"].focus_set()
    app.root.update()
    app.entries["batch"].focus_set()
    wait_for_scan(app)
    assert app.root.focus_get() is app.entries["batch"]
    assert app.entries["batch"].get() == "1234"


def test_export_writes_rows_and_clears_form(app, dialogs):
    fill(app)
    assert app.export() is True
    assert app.output_path.read_bytes() == (
        b"Batch #,Mfg Date (YYYY-MM-DD),Mfg Date (YYMMDD),Exp Date(YYYY-MM-DD),Exp Date(YYMMDD)\r\n"
        + b"00123,2026-08-13,260813,2027-03-04,270304\r\n" * 3
    )
    assert all(entry.get() == "" for entry in app.entries.values())
    assert "Saved 3 rows to" in app.status.get()
    assert dialogs == ([], [])


def test_invalid_entries_block_export_and_keep_form(app, dialogs):
    values = fill(app, mfg_date="03/04/2025", exp_date="01/01/2025")
    assert app.export() is False
    assert not app.output_path.exists()
    assert {key: entry.get() for key, entry in app.entries.items()} == values
    assert len(dialogs[0]) == 1
    assert "must be later than" in dialogs[0][0][1]
    assert dialogs[1] == []


@pytest.mark.parametrize("answer", [False, True])
def test_old_manufacture_date_requires_confirmation_at_export(focused_app, dialogs, monkeypatch, answer):
    app = focused_app
    app.output_path.write_bytes(b"previous CSV")
    values = fill(app, mfg_date="08/12/2026")
    app.entries["quantity"].focus_set()
    app.root.update()
    assert dialogs[1] == []

    def confirm(*args, **kwargs):
        dialogs[1].append(args)
        return answer

    monkeypatch.setattr(gui.messagebox, "askyesno", confirm)
    assert app.export() is answer
    assert len(dialogs[1]) == 1
    title, message = dialogs[1][0]
    assert "Manufacturer Date" in title
    assert "2026-08-12" in message
    assert "3 months" in message
    if answer:
        assert b"00123,2026-08-12,260812,2027-03-04,270304" in app.output_path.read_bytes()
    else:
        app.root.update()
        assert app.output_path.read_bytes() == b"previous CSV"
        assert {key: entry.get() for key, entry in app.entries.items()} == values
        assert app.root.focus_get() is app.entries["mfg_date"]


def test_old_manufacture_and_expired_date_share_one_confirmation(app, dialogs):
    fill(app, mfg_date="03/04/2025", exp_date="11/12/2026")
    assert app.export()
    assert len(dialogs[1]) == 1
    assert "2025-03-04" in dialogs[1][0][1]
    assert "2026-11-12" in dialogs[1][0][1]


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
