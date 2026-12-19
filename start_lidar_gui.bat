@echo off
cd /d "%~dp0software\gui"
if /i "%1"=="demo" (
  python lidar_gui.py
) else (
  python lidar_gui.py --serial
)
