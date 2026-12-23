"""
Grundriss aus mehreren Standorten: findet heraus, wo der Lidar bei einem neuen
Scan stand, bezogen auf die bisher erfassten Waende (Scan-Matching).

Ablauf je neuem Scan:
  1. Grobsuche ueber alle Drehungen und Verschiebungen (FFT-Korrelation).
     Verglichen wird auch die Wandrichtung, so passt eine Wand nur zu einer
     Wand, die zur selben Seite zeigt.
  2. Feinausrichtung der besten Kandidaten (Punkt-zu-Linie-ICP)
  3. Bewertung: Laenge der deckungsgleichen Waende, abzueglich Widersprueche.
     Ein Widerspruch ist eine Wand dort, wo ein anderer Scan freie Sicht hatte.
  4. Urteil: "sicher", "mehrdeutig" oder "unsicher". Nur "sicher" darf ohne
     Rueckfrage uebernommen werden.

Einheiten: mm und Radiant. Eine Lage (Pose) ist (x, y, drehung) im
Koordinatensystem des ersten Scans.
"""

import math
from dataclasses import dataclass, field
from typing import List, Tuple

import numpy as np

CELL = 100.0            # Rasterweite der Grobsuche
ROT_STEP = 2            # Schrittweite der Grobsuche in Grad
CANDIDATES = 40         # so viele Kandidaten werden fein ausgerichtet
BLUR_GAIN = 6.0         # Gewicht der Deckung gegenueber Widerspruechen (Grobsuche)
THIN = 40.0             # Karte fuer die Feinausrichtung ausduennen
SIZES = (128, 160, 192, 256, 320, 384, 512, 640, 768, 1024, 1536, 2048)
DEG = np.radians(np.arange(360))


def transform(pose, p):
    c, s = math.cos(pose[2]), math.sin(pose[2])
    return p @ np.array([[c, s], [-s, c]]) + np.asarray(pose[:2])


def rotate(theta, n):
    return transform((0.0, 0.0, theta), n)


def wrap(a):
    return (a + math.pi) % (2 * math.pi) - math.pi


def pose_diff(a, b):
    """(Abstand in mm, Drehung in Grad) zwischen zwei Lagen."""
    return math.hypot(a[0] - b[0], a[1] - b[1]), abs(math.degrees(wrap(a[2] - b[2])))


class Scan:
    """Ein Scan mit Wandrichtungen. dist: 360 Distanzen in mm, NaN = ungueltig."""

    def __init__(self, dist):
        dist = np.nan_to_num(np.asarray(dist, float))
        ok = dist > 0
        self.dist = np.where(ok, dist, np.nan)
        r = np.where(ok, dist, 0.0)
        pts = np.column_stack((r * np.cos(DEG), r * np.sin(DEG)))
        # Wandrichtung aus den Nachbarpunkten (+-3 Grad), ueber Spruenge hinweg nicht
        off = np.arange(-3, 4)
        idx = (np.arange(360)[:, None] + off) % 360
        near = pts[idx] - pts[:, None]
        use = ok[idx] & ok[:, None] & (np.hypot(near[..., 0], near[..., 1])
                                       < np.abs(off) * r[:, None] * 0.0175 * 3 + 40)
        cnt = use.sum(axis=1)
        mean = (near * use[..., None]).sum(axis=1) / np.maximum(cnt, 1)[:, None]
        d = (near - mean[:, None]) * use[..., None]
        xx, yy, xy = (d[..., 0] ** 2).sum(1), (d[..., 1] ** 2).sum(1), (d[..., 0] * d[..., 1]).sum(1)
        ang = 0.5 * np.arctan2(2 * xy, xx - yy)
        normal = np.column_stack((-np.sin(ang), np.cos(ang)))
        normal[(normal * pts).sum(axis=1) > 0] *= -1        # zeigt immer zum Lidar
        small = (xx + yy) / 2 - np.hypot((xx - yy) / 2, xy)
        rough = np.sqrt(np.maximum(small, 0) / np.maximum(cnt, 1))
        cosi = np.abs((normal * pts).sum(axis=1)) / np.maximum(r, 1)
        wall = ok & (cnt >= 4) & (rough < 12 + 0.008 * r) & (cosi > 0.12)
        self.pts, self.normals = pts[wall], normal[wall]
        # Gehoert der Punkt mit dem naechsten zur selben Flaeche? (nur zum Zeichnen)
        k = np.flatnonzero(wall)
        gap = np.hypot(*np.diff(self.pts, axis=0).T)
        self.linked = (np.diff(k) <= 3) & (gap < np.diff(k) * r[k[:-1]] * 0.0175 * 3 + 40)
        # Wandlaenge, fuer die ein Punkt steht: sonst zaehlen nahe Waende zu viel
        self.weight = np.minimum(r[wall] * 0.0175 / cosi[wall], 200.0)
        # Kleinste Sichtweite im Nachbarbereich, 0 = unbekannt
        around = r[(np.arange(360)[:, None] + np.arange(-1, 2)) % 360]
        self.free = around.min(axis=1)

    def main_direction(self):
        """Vorherrschende Wandrichtung in Radiant (-45..45 Grad)."""
        a = 4 * np.arctan2(self.normals[:, 1], self.normals[:, 0])
        return math.atan2((self.weight * np.sin(a)).sum(), (self.weight * np.cos(a)).sum()) / 4

    def sees_through(self, p):
        """True je Punkt (im Koordinatensystem dieses Scans), an dem der Lidar freie Sicht hatte."""
        rho = np.hypot(p[:, 0], p[:, 1])
        k = np.rint(np.degrees(np.arctan2(p[:, 1], p[:, 0]))).astype(int) % 360
        return self.free[k] > rho * 1.04 + 150


@dataclass
class Match:
    pose: Tuple[float, float, float]
    status: str = "unsicher"        # "sicher", "mehrdeutig", "unsicher"
    reason: str = ""
    matched: float = 0.0            # deckungsgleiche Wand in mm
    conflict: float = 0.0           # widerspruechliche Wand in mm
    share: float = 0.0              # Anteil des neuen Scans, der zur Karte passt
    stiff: float = 0.0              # 0 = in einer Richtung verschiebbar (Flur), 0.5 = ideal
    others: List["Match"] = field(default_factory=list)

    @property
    def value(self):
        return self.matched - 1.5 * self.conflict


class FloorMap:
    def __init__(self):
        self.scans: List[Scan] = []
        self.poses: List[Tuple[float, float, float]] = []
        self._build()

    def add(self, scan, pose=(0.0, 0.0, 0.0)):
        self.scans.append(scan)
        self.poses.append(tuple(map(float, pose)))
        self._build()

    def remove_last(self):
        self.scans.pop()
        self.poses.pop()
        self._build()

    def points(self):
        """Alle Wandpunkte, Wandrichtungen und Wandlaengen in Kartenkoordinaten."""
        if not self.scans:
            return np.zeros((0, 2)), np.zeros((0, 2)), np.zeros(0)
        return (np.vstack([transform(p, s.pts) for s, p in zip(self.scans, self.poses)]),
                np.vstack([rotate(p[2], s.normals) for s, p in zip(self.scans, self.poses)]),
                np.concatenate([s.weight for s in self.scans]))

    def _build(self):
        """Ausgeduennte Karte, damit mehrfach gesehene Waende nicht mehrfach zaehlen."""
        p, n, w = self.points()
        if len(p):
            side = np.rint(np.arctan2(n[:, 1], n[:, 0]) / (math.pi / 4)) % 8
            key = np.column_stack((np.floor(p / THIN), side))
            _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
            inv = inv.ravel()
            top = np.zeros(len(first))
            np.maximum.at(top, inv, w)
            w = np.minimum(np.bincount(inv, w), np.maximum(top, THIN))
            p, n = p[first], n[first]
        self.mp, self.mn, self.mw = p, n, w

    # ------------------------------------------------------------------
    def _coarse(self, scan):
        """Grobsuche: Liste von Lagen, beste zuerst."""
        reach = np.hypot(*scan.pts.T).max() + 3 * CELL
        lo = self.mp.min(axis=0) - reach
        need = int(math.ceil((np.ptp(self.mp, axis=0).max() + 2 * reach) / CELL))
        size = next((n for n in SIZES if n >= need), need)

        def walls(p, n, w):
            """Wandraster: Betrag = Wandlaenge (hoechstens eine Zelle), Winkel = Wandrichtung."""
            k = np.rint(p / CELL).astype(int) % size
            flat = k[:, 0] * size + k[:, 1]
            g = np.bincount(flat, w * n[:, 0], size * size) + 1j * np.bincount(flat, w * n[:, 1], size * size)
            return (g / np.maximum(np.abs(g) / CELL, 1.0)).reshape(size, size)

        # Freie Flaechen: Dort darf der andere Scan keine Wand haben
        steps = np.arange(-int(reach / CELL), int(reach / CELL) + 1)
        rel = np.stack(np.meshgrid(steps, steps, indexing="ij"), axis=-1).reshape(-1, 2) * CELL
        rel = rel[np.hypot(*rel.T) < reach]
        axis = np.arange(size) * CELL
        world = np.stack(np.meshgrid(axis + lo[0], axis + lo[1], indexing="ij"), axis=-1).reshape(-1, 2)
        free_map = np.zeros(size * size, bool)
        for s, sp in zip(self.scans, self.poses):
            free_map |= s.sees_through(rotate(-sp[2], world - np.asarray(sp[:2])))

        f = np.fft.fftfreq(size)
        blur = np.exp(-2 * math.pi ** 2 * (f[:, None] ** 2 + f[None] ** 2))    # Gauss, 1 Zelle
        wm = walls(self.mp - lo, self.mn, self.mw)
        fm = np.fft.fft2(wm) * blur
        cm = np.fft.fft2(np.abs(wm) + 1j * free_map.reshape(size, size))
        found = []
        for deg in range(0, 360, ROT_STEP):
            t = math.radians(deg)
            ws = walls(rotate(t, scan.pts), rotate(t, scan.normals), scan.weight)
            k = np.rint(rel[scan.sees_through(rotate(-t, rel))] / CELL).astype(int) % size
            cs = 1j * np.abs(ws)
            cs[k[:, 0], k[:, 1]] += 1.0
            # Deckung (blur verteilt auf etwa 4 Zellen, daher Faktor) minus Widersprueche
            score = np.fft.ifft2(BLUR_GAIN * fm * np.conj(np.fft.fft2(ws)) / CELL
                                 - cm * np.conj(np.fft.fft2(cs))).real
            for _ in range(3):
                i, j = divmod(int(score.argmax()), size)
                found.append((score[i, j], i, j, t))
                score[np.ix_(np.arange(i - 4, i + 5) % size, np.arange(j - 4, j + 5) % size)] = -np.inf
        found.sort(key=lambda c: -c[0])
        out = []
        for _, i, j, t in found:
            pose = (i * CELL + lo[0], j * CELL + lo[1], t)
            if all(d > 350 or a > 9 for d, a in (pose_diff(pose, o) for o in out)):
                out.append(pose)
                if len(out) >= CANDIDATES:
                    break
        return out

    def _pairs(self, p, n, gate):
        """Naechster Kartenpunkt mit gleicher Wandrichtung: (Index, gueltig)."""
        d2 = ((p ** 2).sum(1)[:, None] + (self.mp ** 2).sum(1)[None] - 2 * p @ self.mp.T)
        d2[n @ self.mn.T < 0.8] = np.inf
        k = d2.argmin(axis=1)
        return k, d2[np.arange(len(p)), k] < gate * gate

    def _refine(self, scan, pose, gates=(400, 300, 200, 150, 120, 100, 100, 100)):
        x, y, t = pose
        for gate in gates:
            p, n = transform((x, y, t), scan.pts), rotate(t, scan.normals)
            k, ok = self._pairs(p, n, gate)
            if ok.sum() < 12:
                break
            q, m = self.mp[k[ok]], self.mn[k[ok]]
            r = ((p[ok] - q) * m).sum(axis=1)
            w = scan.weight[ok] / (1 + (r / (gate / 5)) ** 2)
            arm = p[ok] - (x, y)
            jac = np.column_stack((m, (arm[:, 0] * m[:, 1] - arm[:, 1] * m[:, 0]) / 1000))
            h = (jac * w[:, None]).T @ jac + np.eye(3) * 1e-3 * w.sum()
            dx, dy, dt = np.linalg.solve(h, -(jac * w[:, None]).T @ r)
            x, y, t = x + dx, y + dy, wrap(t + dt / 1000)
        return float(x), float(y), float(t)

    def judge(self, scan, pose):
        """Bewertet eine vorgegebene Lage (ohne Urteil ueber die Eindeutigkeit)."""
        p, n = transform(pose, scan.pts), rotate(pose[2], scan.normals)
        k, ok = self._pairs(p, n, 180)
        across = np.abs(((p - self.mp[k]) * self.mn[k]).sum(axis=1))
        ok &= across < 35 + 0.008 * np.hypot(*scan.pts.T)
        w = scan.weight
        bad = np.zeros(len(p), bool)
        for s, sp in zip(self.scans, self.poses):
            bad |= s.sees_through(rotate(-sp[2], p - np.asarray(sp[:2])))
        back = scan.sees_through(rotate(-pose[2], self.mp - np.asarray(pose[:2])))
        m = Match(pose, matched=float(w[ok].sum()), conflict=float(w[bad & ~ok].sum() + self.mw[back].sum()),
                  share=float(w[ok].sum() / max(w.sum(), 1)))
        if ok.any():
            nn = self.mn[k[ok]]
            m.stiff = float(np.linalg.eigvalsh((nn * w[ok, None]).T @ nn)[0] / w[ok].sum())
        return m

    def snap(self, scan, pose):
        """Legt den Scan aus einer grob richtigen Lage heraus an die Karte an."""
        return self.judge(scan, self._refine(scan, pose))

    def locate(self, scan):
        """Bestimmt die Lage eines neuen Scans in der Karte."""
        if not self.scans:
            return Match((0.0, 0.0, 0.0), "sicher", "Erster Standort")
        if len(scan.pts) < 30 or len(self.mp) < 30:
            return Match((0.0, 0.0, 0.0), reason="Zu wenige Wandpunkte")
        res = sorted((self.judge(scan, self._refine(scan, c)) for c in self._coarse(scan)),
                     key=lambda m: -m.value)
        best = res[0]
        for m in res[1:]:
            if all(d > 250 or a > 5 for d, a in (pose_diff(m.pose, o.pose) for o in [best] + best.others)):
                best.others.append(m)
        best.others = best.others[:4]
        self._verdict(best)
        return best

    @staticmethod
    def _verdict(m):
        second = m.others[0].value if m.others else 0.0
        if m.matched < 2000 or m.share < 0.3:
            m.reason = "Zu wenig Überlappung mit der bisherigen Karte"
        elif m.conflict > 0.12 * m.matched:
            m.reason = "Widersprüche zur bisherigen Karte"
        elif m.stiff < 0.06:
            m.reason = "Nur parallele Wände erkannt, Position entlang der Wand unklar"
        elif second > 0.7 * m.value:
            m.status, m.reason = "mehrdeutig", "Mehrere Positionen passen ähnlich gut"
        else:
            m.status, m.reason = "sicher", "Eindeutig erkannt"
