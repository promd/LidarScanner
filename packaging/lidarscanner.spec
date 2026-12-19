# PyInstaller-Bauplan für den Installer (Ordner-Variante, startet schnell). Bauen: tools\build_installer.ps1
import os

GUI = os.path.join(SPECPATH, "..", "software", "gui")

a = Analysis(
    [os.path.join(SPECPATH, "app_entry.py")],
    pathex=[GUI],
    excludes=["matplotlib", "tkinter", "PyQt6", "PySide6", "PySide2", "pytest"],
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="LidarScanner",
          icon=os.path.join(SPECPATH, "lidar.ico"), console=False, upx=False)
coll = COLLECT(exe, a.binaries, a.datas, name="LidarScanner", upx=False)
