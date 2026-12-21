# VEGA Label Maker

## What it does

A single-window desktop app for scanning or typing **Batch #**, **Manufacturer Date**, **Expiration Date**, and **Quantity**, in that order. All four fields are required. **Batch #** accepts only digits `0`–`9` and preserves leading zeros. The other fields ignore surrounding whitespace.

Export writes this exact CSV header, followed by Quantity identical data rows:

```csv
Batch #,Mfg Date (YYYY-MM-DD),Mfg Date (YYMMDD),Exp Date(YYYY-MM-DD),Exp Date(YYMMDD)
00123,2025-03-04,250304,2027-03-04,270304
```

Enter each date once. The CSV includes both `YYYY-MM-DD` and `YYMMDD` for each date. Quantity and sequence numbers are not columns.

The file is UTF-8 without a BOM, comma-delimited, with CRLF line endings and standard minimal CSV quoting.

Export is blocked for missing fields, unreadable dates, an expiration date not strictly later than manufacture, a manufacture date after today, or a quantity that is not an ASCII whole number from 1 through 100,000. Leading zeros are allowed; signs, commas and decimals are not. There is no large-quantity confirmation.

Export asks you to confirm a **Manufacturer Date** more than three calendar months before today. A date exactly three months ago needs no confirmation. If the **Expiration Date** has passed, the same window warns about it. Choose **Yes** to export or **No** to return to the first flagged date without changing the CSV.

The CSV is written to a temporary file in the destination folder, then atomically replaces the previous CSV. If VEGA or Excel locks the destination, close it and try again; a failed export keeps the form contents and the old file.

The app needs no administrator rights, registry entries or network connection. It stores the CSV and your per-user output-path setting. The one-file executable also unpacks its bundled runtime into the user's temporary directory while running.

## Download a Windows build from GitHub

[Download the latest VEGALabelMaker.exe](https://github.com/lvmiller/vega-label-maker/releases/latest/download/VEGALabelMaker.exe) for 64-bit Windows. No GitHub account or Python installation is required. The executable is unsigned.

Every push to `main` runs **Build Windows executable** with Python 3.13. Successful `main` builds publish the executable under [Releases](https://github.com/lvmiller/vega-label-maker/releases), tagged `build-<run number>.<attempt>`. Rebuilding an older commit does not replace the latest download.

To build manually, open **Actions → Build Windows executable → Run workflow** and select a branch. Only `main` publishes releases. All successful builds also offer **VEGALabelMaker.exe** under **Artifacts** on the run page when signed in.

## Build on Windows

1. Install **Python 3.9 or newer** from [python.org](https://www.python.org/downloads/windows/). Choose **Install for me only** (no admin), and include **tcl/tk and IDLE** and the Python launcher (`py`).
2. Copy this project to a writable folder and run `build-windows.cmd` (or `./build-windows.cmd` in PowerShell). Building downloads PyInstaller and python-dateutil, so this step needs internet access.
3. Collect **`dist\VEGALabelMaker.exe`**. This single file includes Python and the runtime dependencies; recipient PCs do not need Python installed.

If pip cannot find a PyInstaller release for your Python version, install Python **3.13** and run the script again using that installation. If you have several Python versions, `py -3` selects the default Python 3; ensure it selects the supported version. Build on Windows: a Linux PyInstaller build is not a Windows executable.

The executable is unsigned. Do not use an older file from `dist` if the script reports a failed build.

## Run

Copy `VEGALabelMaker.exe` anywhere writable, for example the Desktop, and double-click it as a standard user.

On first launch, Windows SmartScreen may show **Windows protected your PC**. For a build you trust, choose **More info → Run anyway**. Company policy may still block unsigned executables; follow your organization's policy rather than bypassing it.

Use **Export CSV (Ctrl+S)** or **Ctrl+S** to export. A successful export clears all entries, returns focus to Batch #, and displays `Saved N rows to <path> at HH:MM:SS`. **Clear** clears the form and status without exporting.

## Point VEGA at the file

Use **Change…** to choose the CSV path the VEGA label is linked to. The default is:

```text
%USERPROFILE%\Documents\VEGA Label Maker\vega_label_data.csv
```

**Every export overwrites that same file.** It is not an export history. The chosen path is remembered in `%APPDATA%\VEGA Label Maker\settings.json`. Without `APPDATA` (for example during Linux development), settings use `~/.config/VEGA Label Maker/settings.json`.

If your VEGA template uses column positions, remap the `YYYY-MM-DD` expiration date from column 3 to column 4. Column 3 now contains the `YYMMDD` manufacture date.

VEGA's CSV import requirements have not been confirmed against the actual label software. This app implements the agreed format above. Confirm the headers, delimiter and encoding with your VEGA label before production use.

## Scanner setup

Use the Zebra DS8108 in USB Keyboard HID mode. No Enter or Tab suffix is required. Scan **Batch #**, **Manufacturer Date**, then **Expiration Date**, waiting for the cursor to move after each scan. Type **Quantity** manually. Each barcode should contain one field only; use **MM/DD/YYYY** for dates. Full GS1 barcode strings are not parsed.

The app treats a whole field of at least four characters arriving no more than 35 ms apart as a scan. It moves to the next field after 150 ms of silence. Very fast typing can look like a scan. For short codes, slower scanners, or manual typing, use Enter or Tab. A scanner that already sends Enter or Tab advances immediately.

Enter (main or keypad) advances through the fields. **Enter in Quantity does nothing**: it never exports. Focusing an entry selects its existing contents so a re-scan replaces them. Tab uses normal keyboard navigation. Leaving a readable date field shows its normalized ISO date; an unreadable value stays unchanged so you can correct it.

## Accepted date formats

- Numeric dates are **US month-first**, never day-first: `03/04/2025` means March 4. `13/04/2025` is rejected. Slashes, hyphens and dots work (`3/4/25`, `03-04-2025`, `03.04.2025`). Use the same separator throughout. Two-digit years mean 2000–2099.
- A four-digit year first is accepted: `2025-03-04` or `2025/3/4`.
- Eight digits are `YYYYMMDD` if the first four digits are a year in 1900–2099; otherwise they are `MMDDYYYY`. Both `20250304` and `03042025` mean March 4, 2025.
- Six digits are **MMDDYY**, not YYMMDD: `030425` means March 4, 2025; `250304` is rejected.
- Full dates with named months work, such as `March 4, 2025`, `Mar 4 2025`, `4-Mar-2025`, and `04MAR2025`.
- All dates must be real calendar dates with a year in **1900–2099**. Leap days are checked. Missing day/month/year inputs, including `03/2027` and `March 2027`, are rejected instead of supplying today's day.

## Development

Python 3.9+ and [uv](https://docs.astral.sh/uv/) are required for development; tkinter must be installed with Python.

```sh
uv run pytest
uv run python vega_label_maker.py
```

Compatibility checks:

```sh
uv run --python 3.13 pytest -q
uv run --python 3.9 pytest -q
```

GUI tests run against real Tk widgets. They skip when tkinter or a display is unavailable. Tests isolate files and settings in temporary directories. No Windows runtime is available on the development host, so Windows packaging and acceptance must be verified on Windows.

Field order and labels live in `FIELD_LABELS` in `labelmaker/validation.py`; validation rules live in `validate()`, with date syntax in `labelmaker/dates.py`. To add a field, update `FIELD_LABELS`, `LabelRecord`, `validate()`, and (if exported) `CSV_HEADER` and the row in `write_csv()` in `labelmaker/export.py`. The form is built from `FIELD_LABELS`; there is no plugin or configuration system. Update the contract tests with the behavior.

If VEGA requires a BOM, another delimiter or different column names, adjust `CSV_HEADER` and the encoding/`csv.writer` arguments in `write_csv()`, then update the byte-exact CSV test.

### Windows acceptance checklist

After building, test as a standard user:

- The executable starts without admin rights.
- Scan a batch and both dates without a suffix: focus advances once per scan, stopping at Quantity. Type Quantity and verify it stays focused.
- Type fields manually or scan with an Enter or Tab suffix: focus advances once per suffix. Enter in Quantity writes nothing; check keypad Enter too.
- Tab out of Manufacturer Date containing `3/4/25`: it becomes `2025-03-04`.
- Expiration before manufacture blocks export with a red label and error dialog.
- Ctrl+S writes the chosen CSV, clears the form and shows the saved row count.
- With the CSV open and locked by Excel, Export shows **close it and try again**, keeps the form filled, and preserves the previous CSV.
- Close and reopen the app: the **Save to:** path persists.
