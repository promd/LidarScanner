"""
Kalibrierung der Distanzwerte: Abstand = Messwert * Faktor + Versatz.

Die Werte stehen NICHT hier im Code, sondern in einer Datei im Benutzerordner:

    Windows:  C:\\Users\\<Name>\\LidarScanner\\kalibrierung.json
    sonst:    ~/LidarScanner/kalibrierung.json

So gehen sie bei einem Update nicht verloren, und auch die EXE kann sie nutzen.
Ohne Datei wird nichts korrigiert. Anleitung: KALIBRIERUNG.md
"""

import json
import math
import os
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import List, Tuple

import numpy as np

CAL_FILE = Path.home() / "LidarScanner" / "kalibrierung.json"

MIN_POINTS = 3          # ab so vielen Messpunkten wird auch der Faktor berechnet ...
MIN_SPAN_MM = 500       # ... wenn sie mindestens so weit auseinander liegen
MAX_OFFSET_MM = 300     # groessere Korrekturen deuten auf einen Messfehler hin
FACTOR_RANGE = (0.8, 1.2)

WALL_HALF_DEG = 10      # Wand wird ueber +-10 Grad ausgewertet
WALL_MIN_POINTS = 15


@dataclass
class Calibration:
    offset: float = 0.0
    factor: float = 1.0
    day: str = ""
    points: List[Tuple[float, float]] = field(default_factory=list)  # (wahr, gemessen) in mm

    @property
    def active(self):
        return self.offset != 0.0 or self.factor != 1.0

    def apply(self, dist):
        return dist * self.factor + self.offset

    def check(self):
        """Loest ValueError aus, wenn die Werte nicht plausibel sind."""
        if not (math.isfinite(self.offset) and math.isfinite(self.factor)):
            raise ValueError("Versatz oder Faktor ist keine Zahl")
        if abs(self.offset) > MAX_OFFSET_MM:
            raise ValueError(f"Versatz {self.offset:.0f} mm ist unplausibel (höchstens ±{MAX_OFFSET_MM} mm)")
        if not FACTOR_RANGE[0] <= self.factor <= FACTOR_RANGE[1]:
            raise ValueError(f"Faktor {self.factor:.3f} ist unplausibel (erlaubt {FACTOR_RANGE[0]} bis {FACTOR_RANGE[1]})")


def load(path=None):
    """Liest die Datei. Fehlt sie, kommt eine neutrale Kalibrierung zurueck.
    Bei fehlerhaftem Inhalt: ValueError."""
    path = Path(path or CAL_FILE)
    try:
        text = path.read_text(encoding="utf-8-sig")
    except FileNotFoundError:
        return Calibration()
    except (OSError, UnicodeDecodeError) as e:
        raise ValueError(f"{path.name} nicht lesbar: {e}") from e
    try:
        d = json.loads(text)
        cal = Calibration(float(d["versatz_mm"]), float(d["faktor"]), str(d.get("datum", "")),
                          [(float(p["wahr_mm"]), float(p["gemessen_mm"])) for p in d.get("messpunkte", [])])
    except (ValueError, KeyError, TypeError, AttributeError) as e:
        raise ValueError(f"{path.name} ist fehlerhaft: {e}") from e
    cal.check()
    return cal


def _keep_old(path):
    if path.exists():
        os.replace(path, path.with_name("kalibrierung.alt.json"))


def save(cal, path=None):
    """Schreibt die Datei. Eine vorhandene bleibt als kalibrierung.alt.json erhalten."""
    cal.check()
    path = Path(path or CAL_FILE)
    path.parent.mkdir(parents=True, exist_ok=True)
    data = {
        "versatz_mm": round(cal.offset, 2),
        "faktor": round(cal.factor, 6),
        "datum": cal.day or date.today().isoformat(),
        "messpunkte": [{"wahr_mm": round(t, 1), "gemessen_mm": round(m, 1)} for t, m in cal.points],
    }
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    _keep_old(path)
    os.replace(tmp, path)


def reset(path=None):
    """Schaltet die Korrektur ab, die Datei bleibt als kalibrierung.alt.json erhalten."""
    _keep_old(Path(path or CAL_FILE))


def fit(points):
    """Berechnet Versatz und Faktor aus [(wahr, gemessen), ...].

    Bei zu wenigen oder zu eng liegenden Punkten nur den Versatz."""
    if not points:
        return Calibration()
    t, m = np.array(points, float).T
    if len(points) >= MIN_POINTS and np.ptp(m) >= MIN_SPAN_MM:
        factor, offset = np.polyfit(m, t, 1)
    else:
        factor, offset = 1.0, (t - m).mean()
    return Calibration(float(offset), float(factor), date.today().isoformat(), list(points))


@dataclass
class Wall:
    dist: float     # senkrechter Abstand zur Wand in mm (unkorrigiert)
    foot: float     # Winkel, unter dem die Wand senkrecht getroffen wird
    rms: float      # Unebenheit in mm
    angles: np.ndarray

    @property
    def flat(self):
        return self.rms <= max(12.0, 0.01 * self.dist)


def fit_wall(dist, angle):
    """Legt eine Gerade durch die Punkte um `angle` und liefert den senkrechten Abstand.

    Der Lidar muss so nicht exakt ausgerichtet sein, und es zaehlen rund 20
    Winkel statt nur einem. Liefert None, wenn zu wenige Punkte gueltig sind."""
    a = np.arange(angle - WALL_HALF_DEG, angle + WALL_HALF_DEG + 1) % 360
    a = a[~np.isnan(dist[a])]
    if len(a) < WALL_MIN_POINTS:
        return None
    r = np.radians(a)
    p = np.column_stack((dist[a] * np.cos(r), dist[a] * np.sin(r)))
    # Startgerade: von allen Punktpaaren das mit dem kleinsten mittleren Abstand.
    # So koennen einzelne Ausreisser die Gerade nicht verziehen.
    i, k = np.triu_indices(len(p), 1)
    v = p[k] - p[i]
    normal = np.column_stack((-v[:, 1], v[:, 0])) / np.maximum(np.hypot(*v.T), 1e-9)[:, None]
    res = np.abs(normal @ p.T - (normal * p[i]).sum(axis=1)[:, None])
    res = res[np.median(res, axis=1).argmin()]
    keep = res <= max(10.0, 4 * np.median(res))
    if keep.sum() >= WALL_MIN_POINTS:       # sonst keine Wand: alle behalten, gilt als uneben
        a, p = a[keep], p[keep]
    c = p.mean(axis=0)
    n = np.linalg.svd(p - c)[2][1]          # Normale der Ausgleichsgeraden
    res = (p - c) @ n
    d = float(c @ n)
    if d < 0:
        d, n = -d, -n
    return Wall(d, math.degrees(math.atan2(n[1], n[0])) % 360, float(np.sqrt((res ** 2).mean())), a)


def tilt(wall, angle):
    """Abweichung der Wandsenkrechten von der gewaehlten Richtung in Grad (-180..180)."""
    return (wall.foot - angle + 180) % 360 - 180


def plausible(measured, true):
    return abs(measured - true) <= max(150.0, 0.15 * true)


def find_wall(dist, true):
    """Sucht die Richtung einer ebenen Wand, deren Abstand am besten zu `true` passt."""
    best = None
    for angle in range(360):
        w = fit_wall(dist, angle)
        if w and w.flat and abs(tilt(w, angle)) <= 1 and plausible(w.dist, true):
            if best is None or abs(w.dist - true) < best[0]:
                best = (abs(w.dist - true), angle)
    return None if best is None else best[1]
