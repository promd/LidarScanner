#!/usr/bin/env python3
"""
Setzt mehrere CSV-Scans zu einem Grundriss zusammen, ohne Oberflaeche.

    python tools/grundriss_test.py scan1.csv scan2.csv ... [-o grundriss.svg] [--spiegeln]

Die Scans aus der GUI speichern (Knopf "CSV", Mittelung 20 U), in der Reihenfolge
der Standorte angeben. Der erste Scan legt den Nullpunkt fest. Uebernommen werden
nur Scans, deren Position sicher erkannt wurde. Die uebrigen werden erneut
versucht, sobald die Karte gewachsen ist.
"""

import argparse
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "software", "gui"))
from floorplan_io import read_csv, write_svg  # noqa: E402
from mapping import FloorMap, Scan  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description="Setzt CSV-Scans zu einem Grundriss zusammen.")
    ap.add_argument("scans", nargs="+", help="CSV-Dateien in der Reihenfolge der Standorte")
    ap.add_argument("-o", "--ausgabe", default="grundriss.svg")
    ap.add_argument("--spiegeln", action="store_true", help="links und rechts vertauschen")
    args = ap.parse_args()

    floor, names, details = FloorMap(), [], {}
    todo = [(os.path.basename(p), Scan(read_csv(p, args.spiegeln))) for p in args.scans]
    progress = True
    while todo and progress:
        progress, rest = False, []
        for name, scan in todo:
            m = floor.locate(scan)
            details[name] = (f"{m.status}: {m.reason}. Passende Wand {m.matched / 1000:.1f} m "
                             f"({m.share:.0%} des Scans), Widerspruch {m.conflict / 1000:.1f} m")
            if m.status != "sicher":
                rest.append((name, scan))
                continue
            floor.add(scan, m.pose)
            names.append(name)
            progress = True
            print(f"{name}: x {m.pose[0]:.0f} mm, y {m.pose[1]:.0f} mm, Drehung {math.degrees(m.pose[2]):.1f} Grad. {details[name]}")
        todo = rest
    for name, _ in todo:
        print(f"{name}: NICHT übernommen. {details[name]}")
    write_svg(args.ausgabe, floor, names)
    print(f"{len(names)} von {len(args.scans)} Scans übernommen, gespeichert: {args.ausgabe}")


if __name__ == "__main__":
    main()
