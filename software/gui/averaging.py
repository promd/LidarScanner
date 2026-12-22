"""
Mittelung der Distanzwerte pro Winkel ueber mehrere Umdrehungen.

Zuerst wird der Median bestimmt, dann werden nur die Werte in seiner Naehe
gemittelt. Einzelne Ausreisser fallen so heraus, und an Kanten entsteht kein
Mittelwert zwischen Vorder- und Hintergrund. Das verringert die Streuung,
nicht aber einen festen Messfehler des Sensors.
"""

import numpy as np

DEPTH = 20          # so viele Umdrehungen werden hoechstens gemerkt
GATE_MM = 20.0      # Werte bis zu diesem Abstand vom Median zaehlen mit ...
GATE_REL = 0.02     # ... bei grossen Entfernungen bis 2 % des Medians


class ScanAverager:
    """Ringpuffer mit den letzten DEPTH Werten je Winkel (ungueltig = NaN)."""

    def __init__(self, angles=360, depth=DEPTH):
        self.buf = np.full((depth, angles), np.nan)
        self.pos = np.zeros(angles, int)    # naechster Schreibplatz
        self.seen = np.zeros(angles, int)   # bisher empfangene Werte, max. depth

    def clear(self):
        self.buf[:] = np.nan
        self.pos[:] = 0
        self.seen[:] = 0

    def push(self, angle, value):
        depth = len(self.buf)
        self.buf[self.pos[angle], angle] = value
        self.pos[angle] = (self.pos[angle] + 1) % depth
        self.seen[angle] = min(self.seen[angle] + 1, depth)

    def result(self, n):
        """Liefert (distanz, streuung, anzahl) je Winkel ueber die letzten n Umdrehungen.

        distanz:  NaN, wenn weniger als die Haelfte der Werte gueltig war
        streuung: Standardabweichung aller gueltigen Werte, auch der Ausreisser
                  (NaN bei weniger als zwei Werten)
        anzahl:   gueltige Werte im Fenster
        """
        depth, angles = self.buf.shape
        n = max(1, min(n, depth))
        cols = np.arange(angles)
        rows = (self.pos - 1 - np.arange(n)[:, None]) % depth
        win = np.sort(self.buf[rows, cols], axis=0)     # NaN landet am Ende
        ok = ~np.isnan(win)
        count = ok.sum(axis=0)
        # Unterer Median: immer ein echter Messwert, nie die Mitte zweier Flaechen
        med = win[np.maximum(count - 1, 0) // 2, cols]
        vals = np.where(ok, win, 0.0)
        near = ok & (np.abs(vals - med) <= np.maximum(GATE_MM, GATE_REL * med))
        dist = np.where(near, vals, 0.0).sum(axis=0) / np.maximum(near.sum(axis=0), 1)
        dist[(count == 0) | (2 * count < np.minimum(self.seen, n))] = np.nan
        mean = vals.sum(axis=0) / np.maximum(count, 1)
        var = np.where(ok, (vals - mean) ** 2, 0.0).sum(axis=0) / np.maximum(count - 1, 1)
        std = np.where(count >= 2, np.sqrt(var), np.nan)
        return dist, std, count
