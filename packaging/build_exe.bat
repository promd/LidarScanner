@echo off
rem Baut Installer und portable EXE. Ergebnis unter artifacts\installer und artifacts\portable.
cd /d "%~dp0.."
python -m pip install --quiet pyinstaller pyserial numpy pyqtgraph PyQt5 pillow
powershell -ExecutionPolicy Bypass -File tools\build_installer.ps1
pause
