"""Grundriss speichern, laden und als SVG ausgeben, CSV-Scans der GUI lesen."""

import csv
import json
import math
import os
from pathlib import Path

import numpy as np

from mapping import FloorMap, Scan, transform

FORMAT = "lidarscanner-grundriss"
COLORS = ("#1565c0", "#c62828", "#2e7d32", "#ef6c00", "#6a1b9a", "#00838f", "#ad1457", "#5d4037")


def read_csv(path, mirror=False):
    """Liest einen mit "CSV" gespeicherten Scan: 360 Distanzen in mm, NaN = ungueltig."""
    dist = np.full(360, np.nan)
    try:
        with open(path, encoding="utf-8-sig", newline="") as fh:
            for row in csv.DictReader(fh, delimiter=";"):
                d = float(row["distanz_mm"])
                if 0 < d < 1e5 and row.get("ungueltig", "0") != "1":
                    dist[int(row["winkel_grad"]) % 360] = d
    except (KeyError, TypeError, ValueError) as e:
        raise ValueError(f"{os.path.basename(path)} ist kein Scan aus LidarScanner") from e
    if np.isnan(dist).all():
        raise ValueError(f"{os.path.basename(path)} enthält keine gültigen Messwerte")
    return dist[-np.arange(360) % 360] if mirror else dist


def save_project(path, floor, names):
    data = {"format": FORMAT, "version": 1, "standorte": [
        {"name": n, "x_mm": round(p[0], 1), "y_mm": round(p[1], 1), "drehung_grad": round(math.degrees(p[2]), 3),
         "distanz_mm": [None if np.isnan(d) else round(float(d), 1) for d in s.dist]}
        for n, s, p in zip(names, floor.scans, floor.poses)]}
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, path)       # nie eine halb geschriebene Datei hinterlassen


def load_project(path):
    """Liefert (FloorMap, Namen). Bei fehlerhaftem Inhalt: ValueError."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8-sig"))
        if data["format"] != FORMAT or data["version"] != 1:
            raise ValueError("unbekanntes Format")
        floor, names = FloorMap(), []
        for s in data["standorte"]:
            dist = np.array([np.nan if d is None else float(d) for d in s["distanz_mm"]])
            pose = (float(s["x_mm"]), float(s["y_mm"]), math.radians(float(s["drehung_grad"])))
            if len(dist) != 360 or not all(map(math.isfinite, pose)):
                raise ValueError("Standort unvollständig")
            floor.add(Scan(dist), pose)
            names.append(str(s["name"]))
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise ValueError(f"{Path(path).name} lässt sich nicht laden: {e}") from e
    return floor, names


def write_svg(path, floor, names):
    """Grundriss als SVG in Originalgroesse (1 Einheit = 1 mm), Raster 1 m."""
    pts = [transform(p, s.pts) for s, p in zip(floor.scans, floor.poses)]
    everything = np.vstack(pts + [np.array([p[:2] for p in floor.poses])])
    lo = np.floor(everything.min(axis=0) / 1000) * 1000
    hi = np.ceil(everything.max(axis=0) / 1000) * 1000
    w, h = np.maximum(hi - lo, 1000)

    def xy(p):
        return p[0] - lo[0], hi[1] - p[1]       # SVG zaehlt y nach unten

    full_w, full_h = w + 400, h + 500 + 220 * len(names)
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{full_w:.0f}mm" height="{full_h:.0f}mm" '
           f'viewBox="-200 -200 {full_w:.0f} {full_h:.0f}" font-family="sans-serif" font-size="160">'
           f'<rect x="-200" y="-200" width="{full_w:.0f}" height="{full_h:.0f}" fill="white"/>'
           '<g stroke="#ddd" stroke-width="8">']
    out += [f'<path d="M{x:.0f} 0V{h:.0f}"/>' for x in np.arange(0, w + 1, 1000)]
    out += [f'<path d="M0 {y:.0f}H{w:.0f}"/>' for y in np.arange(0, h + 1, 1000)]
    out.append("</g>")
    for i, (scan, p, pose) in enumerate(zip(floor.scans, pts, floor.poses)):
        c = COLORS[i % len(COLORS)]
        d = []
        for k, (x, y) in enumerate(map(xy, p)):
            d.append(f"{'L' if k and scan.linked[k - 1] else 'M'}{x:.0f} {y:.0f}")
        out.append(f'<path d="{"".join(d)}" fill="none" stroke="{c}" stroke-width="20" stroke-linecap="round"/>')
        out += [f'<circle cx="{x:.0f}" cy="{y:.0f}" r="18" fill="{c}"/>' for x, y in map(xy, p)]
    for i, pose in enumerate(floor.poses):      # Standorte zuletzt, damit sie oben liegen
        c = COLORS[i % len(COLORS)]
        x, y = xy(pose)
        label = names[i].replace("&", "&amp;").replace("<", "&lt;")
        out.append(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="110" fill="{c}"/><text x="{x:.0f}" y="{y + 55:.0f}" '
                   f'text-anchor="middle" fill="white">{i + 1}</text>'
                   f'<text x="0" y="{h + 280 + 220 * i:.0f}" fill="{c}">{i + 1}: {label}</text>')
    out.append(f'<text x="{w:.0f}" y="{h + 280:.0f}" text-anchor="end" fill="#666">Raster 1 m</text></svg>')
    Path(path).write_text("\n".join(out), encoding="utf-8")
