@echo off
setlocal
rem Run this on Windows from PowerShell or Command Prompt. Python is needed
rem only to build; the resulting EXE includes Python, dateutil and Tcl/Tk.
pushd "%~dp0"
if errorlevel 1 exit /b 1

rem Keep packaging dependencies separate from the user's normal Python setup.
rem On GitHub Actions use setup-python's interpreter, not the runner's default.
if defined pythonLocation (
    "%pythonLocation%\python.exe" -m venv .venv-build
) else (
    py -3 -m venv .venv-build
)
if errorlevel 1 goto :failed
".venv-build\Scripts\python.exe" -m pip install "pyinstaller>=6,<7" "python-dateutil>=2.8.2,<5"
if errorlevel 1 goto :failed

".venv-build\Scripts\python.exe" -c "import tkinter"
if errorlevel 1 (
    echo Python was installed without Tcl/Tk. Re-run the python.org installer, choose Modify, tick "tcl/tk and IDLE".
    goto :failed
)

rem --windowed removes the console; unexpected callback errors appear in a dialog.
rem --onefile bundles runtime files into one movable EXE. Disable optional UPX.
".venv-build\Scripts\python.exe" -m PyInstaller --noconfirm --clean --onefile --windowed --noupx --name VEGALabelMaker --distpath dist --workpath build --specpath build vega_label_maker.py
if errorlevel 1 goto :failed

echo.
echo Built: "%CD%\dist\VEGALabelMaker.exe"
echo See README.md for running the app and connecting VEGA.
popd
exit /b 0

:failed
echo.
echo Build failed. Read the error above; do not use an older EXE as the new build.
popd
exit /b 1
