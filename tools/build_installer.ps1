# Baut LidarScanner (eigenständig, ohne Python auf dem Ziel-PC), den Installer und die portable EXE.
# Aufruf im Repo-Ordner:  powershell -ExecutionPolicy Bypass -File tools\build_installer.ps1
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

$version = (Select-String -Path 'software\gui\version.py' -Pattern '__version__ = "(.+)"').Matches[0].Groups[1].Value

Write-Host "Grafiken ..."
python packaging\make_graphics.py
if ($LASTEXITCODE -ne 0) { throw 'Grafiken fehlgeschlagen (Pillow installiert?).' }

Write-Host "Baue LidarScanner $version (Ordner fuer den Installer) ..."
if (Test-Path artifacts\publish) { Remove-Item -Recurse -Force artifacts\publish }
python -m PyInstaller --noconfirm --clean --distpath artifacts\publish --workpath artifacts\build packaging\lidarscanner.spec
if ($LASTEXITCODE -ne 0) { throw 'PyInstaller fehlgeschlagen.' }
if (-not (Test-Path artifacts\publish\LidarScanner\_internal\PyQt5)) { throw 'PyQt5 fehlt im Programmordner (GUI nicht gefunden).' }

Write-Host "Baue portable EXE ..."
python -m PyInstaller --noconfirm --onefile --windowed --name "LidarScanner-$version-portable" `
    --icon "$root\packaging\lidar.ico" --paths "$root\software\gui" --distpath artifacts\portable `
    --workpath artifacts\build-portable --specpath artifacts\build-portable `
    --exclude-module matplotlib --exclude-module tkinter --exclude-module PyQt6 --exclude-module PySide6 `
    --exclude-module PySide2 packaging\app_entry.py
if ($LASTEXITCODE -ne 0) { throw 'Portable EXE fehlgeschlagen.' }

$iscc = @(
    "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe",
    "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
    "$env:ProgramFiles\Inno Setup 6\ISCC.exe"
) | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $iscc) { throw 'Inno Setup 6 nicht gefunden (https://jrsoftware.org/isinfo.php).' }

& $iscc "/DAppVersion=$version" packaging\lidarscanner.iss
if ($LASTEXITCODE -ne 0) { throw 'Installer-Bau fehlgeschlagen.' }
Write-Host "Fertig: artifacts\installer\LidarScanner-Setup-$version.exe und artifacts\portable\LidarScanner-$version-portable.exe"
