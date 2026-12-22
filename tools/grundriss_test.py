#!/usr/bin/env python3
"""
Setzt mehrere CSV-Scans zu einem Grundriss zusammen (Versuchswerkzeug).

    python tools/grundriss_test.py scan1.csv scan2.csv ... [-o grundriss.svg] [--spiegeln]

Die Scans aus der GUI speichern (Knopf "CSV", Mittelung 20 U), in der Reihenfolge
der Standorte angeben. Der erste Scan legt den Nullpunkt fest. Uebernommen werden
nur Scans, deren Position sicher erkannt wurde. Die uebrigen werden erneut
versucht, sobald die Karte gewachsen ist.
"""

import argparse
import csv
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "software", "gui"))
from mapping import FloorMap, Scan, transform  # noqa: E402

COLORS = ("#1565c0", "#c62828", "#2e7d32", "#ef6c00", "#6a1b9a", "#00838f", "#ad1457", "#5d4037")


def read_csv(path, mirror=False):
    dist = np.full(360, np.nan)
    with open(path, encoding="utf-8-sig", newline="") as fh:
        for row in csv.DictReader(fh, delimiter=";"):
            d = float(row["distanz_mm"])
            if d > 0 and row.get("ungueltig", "0") != "1":
                dist[int(row["winkel_grad"]) % 360] = d
    return dist[-np.arange(360) % 360] if mirror else dist


def write_svg(path, floor, names):
    """Grundriss als SVG, 1 mm = 0,1 Einheiten, Raster 1 m."""
    pts = [transform(p, s.pts) for s, p in zip(floor.scans, floor.poses)]
    everything = np.vstack(pts + [np.array([p[:2] for p in floor.poses])])
    lo = np.floor(everything.min(axis=0) / 1000) * 1000
    hi = np.ceil(everything.max(axis=0) / 1000) * 1000
    w, h = (hi - lo) / 10

    def xy(p):
        return (p[0] - lo[0]) / 10, (hi[1] - p[1]) / 10     # SVG zaehlt y nach unten

    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="-20 -20 {w + 40:.0f} {h + 40 + 22 * len(names):.0f}" '
           'font-family="sans-serif" font-size="16"><rect x="-20" y="-20" width="100%" height="100%" fill="white"/>']
    for x in np.arange(0, w + 1, 100):
        out.append(f'<path d="M{x:.0f} 0V{h:.0f}" stroke="#ddd"/>')
    for y in np.arange(0, h + 1, 100):
        out.append(f'<path d="M0 {y:.0f}H{w:.0f}" stroke="#ddd"/>')
    for i, (p, pose) in enumerate(zip(pts, floor.poses)):
        c = COLORS[i % len(COLORS)]
        out += [f'<circle cx="{x:.1f}" cy="{y:.1f}" r="2.5" fill="{c}"/>' for x, y in map(xy, p)]
        x, y = xy(pose)
        out.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="11" fill="{c}"/><text x="{x:.1f}" y="{y + 5:.1f}" '
                   f'text-anchor="middle" fill="white">{i + 1}</text>')
        label = names[i].replace("&", "&amp;").replace("<", "&lt;")
        out.append(f'<text x="0" y="{h + 28 + 22 * i:.0f}" fill="{c}">{i + 1}: {label}</text>')
    out.append(f'<text x="{w:.0f}" y="{h + 28:.0f}" text-anchor="end" fill="#666">Raster 1 m</text></svg>')
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(out))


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
