"""
Parser fuer das LDS-006-Frameformat (Ecovacs). Fuer den LDS-007
ist das Format NOCH NICHT VERIFIZIERT, nur vermutet.

22-Byte-Frame:
  [0]      0xFA                         Start                       (belegt LDS-006)
  [1]      Index 0xA0..0xF9             Winkel = (Index-0xA0)*4     (belegt LDS-006)
           0xFB                         Drehzahlfehler              (belegt LDS-006)
  [2..3]   Drehzahl Low/High            ~21500 im Normalbetrieb     (belegt LDS-006)
                                        RPM = Wert / 112.7          (LDS-007 gemessen 18.12.2026:
                                                                     ~30200 bei 268 U/min)
  [4..19]  4 x Messpunkt:
             Distanz Low/High (mm)                                  (belegt LDS-006 + LDS-007)
               ungueltig: Rohwert 0x9999 (LDS-007 gemessen), Bit 15 gesetzt
               Bit 14 = Signal schwach                              (VERMUTET, wie Neato XV11)
             Intensitaet Low/High                                   (belegt LDS-006, Einheit unbekannt)
  [20..21] Pruefsumme = Summe Byte 0..19, 16 Bit                    (belegt LDS-006)

Vor dem Anlaufen: Sync-Pakete 5A A5 xx xx                           (belegt LDS-006 + LDS-007)
Zusatzframes Index 0xFB/0xFC, 22 Byte, Inhalt "77 77 00 00 ..."     (LDS-007 gemessen, Bedeutung unbekannt)
LDS-007: Start mit "startlds$", Stopp mit "stoplds$", 115200 8N1    (gemessen)
"""

from dataclasses import dataclass, field
from typing import List

FRAME_LEN = 22
FRAME_START = 0xFA
INDEX_MIN = 0xA0
INDEX_MAX = 0xF9
INDEX_SPEED_ERR = 0xFB
SYNC = b"\x5A\xA5"
RPM_DIVISOR = 112.7  # LDS-007 gemessen (Rohwert ~30200 bei 4,47 U/s)
AUX_INDEXES = (0xFB, 0xFC)

FLAG_INVALID = 0x8000
FLAG_WEAK = 0x4000
DIST_MASK = 0x3FFF


@dataclass
class Point:
    angle: int          # Grad 0..359
    dist: int           # mm (ohne Flag-Bits)
    intensity: int
    invalid: bool
    weak: bool
    raw_dist: int       # 16-Bit-Rohwert inkl. Flags


@dataclass
class Frame:
    index: int
    start_angle: int
    speed_raw: int
    checksum: int
    checksum_ok: bool
    raw: bytes
    points: List[Point] = field(default_factory=list)

    @property
    def rpm(self):
        return self.speed_raw / RPM_DIVISOR


class LdsParser:
    """Sucht Frames im Bytestrom. feed() liefert eine Liste von Frame-Objekten."""

    def __init__(self, check_checksum=True):
        self.buf = bytearray()
        self.check_checksum = check_checksum
        self.frames_ok = 0
        self.frames_bad = 0
        self.speed_err = 0
        self.aux_frames = 0
        self.sync_packets = 0
        self.bytes_total = 0
        self.bytes_skipped = 0

    def feed(self, data):
        self.bytes_total += len(data)
        self.buf.extend(data)
        frames = []
        while True:
            start = self.buf.find(bytes([FRAME_START]))
            sync = self.buf.find(SYNC)
            if 0 <= sync < (start if start >= 0 else len(self.buf)):
                # Sync-Paket (4 Byte) vor dem naechsten Frame
                if len(self.buf) - sync < 4:
                    break
                self.bytes_skipped += sync
                self.sync_packets += 1
                del self.buf[:sync + 4]
                continue
            if start < 0:
                self.bytes_skipped += len(self.buf)
                self.buf.clear()
                break
            if start > 0:
                self.bytes_skipped += start
                del self.buf[:start]
            if len(self.buf) < 2:
                break
            idx = self.buf[1]
            if idx in AUX_INDEXES:
                # LDS-007: vollstaendige 22-Byte-Zusatzframes (z. B. 77 77 00 00)
                if len(self.buf) < FRAME_LEN:
                    break
                raw = bytes(self.buf[:FRAME_LEN])
                if (sum(raw[:20]) & 0xFFFF) == (raw[20] | (raw[21] << 8)):
                    self.aux_frames += 1
                    del self.buf[:FRAME_LEN]
                else:
                    # kein gueltiger Zusatzframe: wie beim LDS-006 als Drehzahlfehler werten
                    if idx == INDEX_SPEED_ERR:
                        self.speed_err += 1
                    del self.buf[:2]
                continue
            if not (INDEX_MIN <= idx <= INDEX_MAX):
                self.bytes_skipped += 1
                del self.buf[:1]
                continue
            if len(self.buf) < FRAME_LEN:
                break
            raw = bytes(self.buf[:FRAME_LEN])
            calc = sum(raw[:20]) & 0xFFFF
            got = raw[20] | (raw[21] << 8)
            ok = calc == got
            if self.check_checksum and not ok:
                self.frames_bad += 1
                self.bytes_skipped += 1
                del self.buf[:1]
                continue
            if not ok:
                self.frames_bad += 1
            self.frames_ok += 1
            f = Frame(index=idx, start_angle=(idx - INDEX_MIN) * 4,
                      speed_raw=raw[2] | (raw[3] << 8), checksum=got,
                      checksum_ok=ok, raw=raw)
            for i in range(4):
                o = 4 + i * 4
                rd = raw[o] | (raw[o + 1] << 8)
                inten = raw[o + 2] | (raw[o + 3] << 8)
                f.points.append(Point(
                    angle=(f.start_angle + i) % 360, dist=rd & DIST_MASK,
                    intensity=inten, invalid=bool(rd & FLAG_INVALID),
                    weak=bool(rd & FLAG_WEAK), raw_dist=rd))
            frames.append(f)
            del self.buf[:FRAME_LEN]
        return frames


def build_frame(index, speed_raw, points, corrupt=False):
    """Erzeugt einen Frame. points = 4 x (raw_dist_inkl_flags, intensitaet)."""
    f = bytearray([FRAME_START, INDEX_MIN + index,
                   speed_raw & 0xFF, (speed_raw >> 8) & 0xFF])
    for rd, inten in points:
        f += bytes([rd & 0xFF, (rd >> 8) & 0xFF, inten & 0xFF, (inten >> 8) & 0xFF])
    cs = sum(f) & 0xFFFF
    if corrupt:
        cs ^= 0x0101
    f += bytes([cs & 0xFF, cs >> 8])
    return bytes(f)
