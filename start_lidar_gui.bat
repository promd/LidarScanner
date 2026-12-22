@echo off
cd /d "%~dp0software\gui"
if /i "%1"=="demo" (
  python lidar_gui.py
) else if /i "%1"=="wlan" (
  python lidar_gui.py --wlan %2
) else (
  python lidar_gui.py --serial
)
