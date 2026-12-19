@echo off
rem Baut dist\LidarScanner.exe (eine Datei, ohne Python lauffaehig)
cd /d "%~dp0.."
python -m pip install --quiet pyinstaller pyserial numpy pyqtgraph PyQt5 pillow
python packaging\make_icon.py
python -m PyInstaller --noconfirm --onefile --windowed --name LidarScanner --icon "%CD%\packaging\lidar.ico" --paths "%CD%\software\gui" --distpath dist --workpath build --specpath packaging --exclude-module matplotlib --exclude-module tkinter --exclude-module PyQt6 --exclude-module PySide6 --exclude-module PySide2 packaging\app_entry.py
echo Fertig: dist\LidarScanner.exe
pause
