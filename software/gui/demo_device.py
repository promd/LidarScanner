"""
Demo-Geraet: simuliert einen LDS-006/LDS-007-Lidar im Bytestrom-Format.

Simuliert werden:
  - Raum 5 x 3,6 m mit Saeule, Schrank und einer Person, die sich bewegt
  - Glasfront (rechte Wand teilweise): ungueltige Punkte (Bit 15)
  - dunkler Schrank: schwaches Signal (Bit 14), geringe Intensitaet
  - Intensitaet faellt mit der Entfernung
  - Drehzahl schwankt um ~330 RPM, Hochlauf mit Sync-Paketen und Drehzahlfehlern
  - gelegentlich Pruefsummenfehler (~0,5 %)
"""

import math
import random
import time

from lds_protocol import build_frame, FLAG_INVALID, FLAG_WEAK, SYNC, RPM_DIVISOR

ROOM = (-2000, 3000, -1400, 2200)   # xmin, xmax, ymin, ymax in mm (Sensor bei 0,0)


def _ray_box(dx, dy, x0, x1, y0, y1):
    """Abstand vom Ursprung zur Innenseite eines Rechtecks."""
    best = 1e9
    if dx > 1e-9:
        best = min(best, x1 / dx)
    if dx < -1e-9:
        best = min(best, x0 / dx)
    if dy > 1e-9:
        best = min(best, y1 / dy)
    if dy < -1e-9:
        best = min(best, y0 / dy)
    return best


def _ray_circle(dx, dy, cx, cy, r):
    b = dx * cx + dy * cy
    c = cx * cx + cy * cy - r * r
    disc = b * b - c
    if disc <= 0 or b <= 0:
        return None
    t = b - math.sqrt(disc)
    return t if t > 0 else None


def _ray_rect_outside(dx, dy, x0, x1, y0, y1):
    """Strahl trifft ein Rechteck von aussen (Slab-Methode)."""
    tmin, tmax = 0.0, 1e9
    for d, lo, hi in ((dx, x0, x1), (dy, y0, y1)):
        if abs(d) < 1e-9:
            if not (lo <= 0 <= hi):
                return None
        else:
            t1, t2 = lo / d, hi / d
            if t1 > t2:
                t1, t2 = t2, t1
            tmin, tmax = max(tmin, t1), min(tmax, t2)
            if tmin > tmax:
                return None
    return tmin if tmin > 0 else None


class DemoLidar:
    def __init__(self):
        self.t0 = time.time()
        self.idx = 0
        self.angle_acc = 0.0
        self.last = time.time()

    def scene(self, deg, t):
        """Liefert (distanz_mm, material) fuer einen Winkel."""
        a = math.radians(deg)
        dx, dy = math.cos(a), math.sin(a)
        d = _ray_box(dx, dy, *ROOM)
        mat = "wall"
        # Glasfront rechts zwischen y = -600 .. 1200
        if dx > 0 and abs(d - ROOM[1] / dx) < 1 and -600 < d * dy < 1200:
            mat = "glass"
        hits = [
            (_ray_circle(dx, dy, 1200, 900, 180), "pillar"),
            (_ray_rect_outside(dx, dy, -1900, -1300, -1300, -200), "cabinet"),
        ]
        # Person geht im Kreis
        px = 900 * math.cos(t * 0.4) - 300
        py = 700 * math.sin(t * 0.4) - 200
        hits.append((_ray_circle(dx, dy, px, py, 160), "person"))
        for h, m in hits:
            if h is not None and h < d:
                d, mat = h, m
        return d, mat

    def rpm_raw(self, t):
        if t < 1.5:   # Hochlauf
            rpm = 268 * t / 1.5
        else:
            rpm = 268 + 8 * math.sin(t * 0.7) + random.gauss(0, 1.5)
        return max(0, int(rpm * RPM_DIVISOR))

    def read(self):
        """Gibt die seit dem letzten Aufruf angefallenen Bytes zurueck."""
        now = time.time()
        dt = now - self.last
        self.last = now
        t = now - self.t0
        raw = self.rpm_raw(t)
        rpm = raw / RPM_DIVISOR
        if t < 0.8:
            return SYNC + bytes([random.randint(0, 255), 0xCB])
        out = bytearray()
        if t < 1.5:
            out += bytes([0xFA, 0xFB])          # Drehzahlfehler im Hochlauf
            return bytes(out)
        frames_per_s = rpm / 60 * 90
        self.angle_acc += frames_per_s * dt
        n = int(self.angle_acc)
        self.angle_acc -= n
        for _ in range(min(n, 90)):
            pts = []
            for i in range(4):
                deg = self.idx * 4 + i
                d, mat = self.scene(deg, t)
                d = d + random.gauss(0, 6)
                inten = 2800 * math.exp(-d / 2500) + random.gauss(0, 40)
                flags = 0
                if mat == "glass":
                    if random.random() < 0.85:
                        flags = 0
                        d, inten = 0x9999, 0
                elif mat == "cabinet":
                    inten *= 0.18
                    flags = FLAG_WEAK
                elif mat == "person":
                    inten *= 0.6
                if d > 8000:
                    flags, d, inten = FLAG_INVALID, 0, 0
                rd = 0x9999 if d == 0x9999 else (int(max(d, 0)) & 0x3FFF) | flags
                pts.append((rd, int(max(inten, 0))))
            out += build_frame(self.idx, raw, pts, corrupt=random.random() < 0.005)
            self.idx = (self.idx + 1) % 90
        return bytes(out)
