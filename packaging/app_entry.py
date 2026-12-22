"""Startpunkt der Standalone-EXE: startet standardmäßig mit echter Hardware (--serial).
Mit --demo startet das eingebaute Demo-Gerät, mit --wlan [ADRESSE] die WLAN-Verbindung."""
import sys

if "--demo" in sys.argv:
    sys.argv.remove("--demo")
elif not any(a == "--serial" or a.startswith("--wlan") for a in sys.argv):
    sys.argv.append("--serial")

import lidar_gui  # noqa: E402

lidar_gui.main()
