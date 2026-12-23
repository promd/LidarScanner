#!/usr/bin/env python3
"""
LidarScanner GUI – Echtzeit-Radar fuer den Lidar LDS-007.

Start:
    pip install -r requirements.txt
    python lidar_gui.py            # Demo-Geraet (Standard)
    python lidar_gui.py --serial   # echte Hardware ueber USB-UART
    python lidar_gui.py --wlan     # echte Hardware ueber WLAN (lds007.local)

Das Datenformat stammt vom LDS-006 und ist fuer den LDS-007 noch nicht
verifiziert (siehe lds_protocol.py).
"""

import argparse
import math
import socket
import sys
import time
from collections import deque

import numpy as np
from PyQt5 import QtCore, QtGui, QtWidgets
import pyqtgraph as pg

import calibration
from averaging import ScanAverager
from calibration_dialog import CalibrationDialog
from floorplan_window import FloorplanWindow
from lds_protocol import LdsParser
from version import __version__
import update
from demo_device import DemoLidar

try:
    import serial
    import serial.tools.list_ports
except ImportError:
    serial = None

# ----------------------------------------------------------------------------
# Farben / Stil
# ----------------------------------------------------------------------------
BG = "#0b0f14"
PANEL = "#121820"
GRID = "#1d2a33"
ACCENT = "#28e0b0"
TEXT = "#c8d6e0"
DIM = "#6b7f8c"
WARN = "#ffb347"
ERR = "#ff5c6c"

CMAP = pg.ColorMap(
    [0.0, 0.25, 0.5, 0.75, 1.0],
    [(255, 70, 110), (255, 170, 60), (240, 240, 90), (60, 230, 170), (60, 140, 255)])

STYLE = f"""
QWidget {{ background: {BG}; color: {TEXT}; font-family: 'Segoe UI', 'Inter', sans-serif; font-size: 10pt; }}
QFrame#panel {{ background: {PANEL}; border: 1px solid {GRID}; border-radius: 10px; }}
QLabel#title {{ color: {DIM}; font-size: 8pt; letter-spacing: 1px; }}
QLabel#value {{ color: {TEXT}; font-size: 17pt; font-weight: 600; }}
QLabel#unit  {{ color: {DIM}; font-size: 8pt; }}
QLabel#h {{ color: {ACCENT}; font-size: 9pt; font-weight: 600; letter-spacing: 1px; }}
QPushButton {{ background: #1a2530; border: 1px solid #27404d; border-radius: 6px; padding: 5px 12px; }}
QPushButton:hover {{ border-color: {ACCENT}; }}
QPushButton#primary {{ background: {ACCENT}; color: #04140f; font-weight: 600; border: none; }}
QPushButton#primary[connected="true"] {{ background: {ERR}; color: white; }}
QPushButton#run {{ background: #1f6f4a; color: white; font-weight: 600; border: none; padding: 5px 16px; }}
QPushButton#run[active="true"] {{ background: #2fd08a; color: #04140f; }}
QPushButton#halt {{ background: #7a2630; color: white; font-weight: 600; border: none; padding: 5px 16px; }}
QPushButton#halt[active="true"] {{ background: {ERR}; }}
QPushButton:disabled {{ color: #50606c; }}
QGroupBox {{ border: 1px solid {GRID}; border-radius: 6px; margin-top: 10px; padding-top: 6px; }}
QGroupBox::title {{ subcontrol-origin: margin; left: 8px; color: {DIM}; }}
QPushButton#primary:disabled, QPushButton#run:disabled, QPushButton#halt:disabled {{ background: #1a2530; color: #50606c; }}
QPushButton#update {{ background: #ffb020; color: #1a1205; font-weight: 600; border: none; padding: 3px 14px; }}
QComboBox, QLineEdit, QSpinBox, QDoubleSpinBox {{ background: #0f161d; border: 1px solid #27404d; border-radius: 6px; padding: 3px 6px; }}
QCheckBox::indicator {{ width: 14px; height: 14px; }}
QPlainTextEdit, QTableWidget {{ background: #0a0e12; border: 1px solid {GRID}; border-radius: 6px;
    font-family: Consolas, 'JetBrains Mono', monospace; font-size: 9pt; }}
QHeaderView::section {{ background: {PANEL}; color: {DIM}; border: none; padding: 3px; }}
QTableWidget {{ gridline-color: {GRID}; }}
QSplitter::handle {{ background: {BG}; }}
"""


DEVICE_ID = "LDS007"
WLAN_HOST = "lds007.local"
WLAN_PORT = 3333
MODE_DEMO, MODE_SERIAL, MODE_WLAN = range(3)


def parse_ident(buf):
    """Sucht die Kennung in einer Antwort wie '#ID:LDS007'. None, wenn keine vollstaendige da ist."""
    for key in (b"#ID:", b"#READY:", b"#PONG:"):
        i = buf.rfind(key)
        if i >= 0:
            end = buf.find(b"\r", i)
            if end < 0:
                end = buf.find(b"\n", i)
            if end > 0:
                return buf[i + len(key):end].split(b",")[0].decode(errors="replace").strip()
    return None


def probe_port(port, baud=115200, timeout=2.5):
    """Fragt einen COM-Port mit #ID? ab. Gibt die Kennung zurueck (z. B. 'LDS007') oder None.
    Viele ESP32-Boards starten beim Oeffnen des Ports neu, deshalb wird mehrfach gefragt."""
    if serial is None:
        return None
    try:
        s = serial.Serial()
        s.port, s.baudrate, s.timeout = port, baud, 0.1
        s.dtr = False
        s.rts = False
        s.open()
    except Exception:  # noqa: BLE001
        return None
    found = None
    try:
        buf = b""
        t_end = time.time() + timeout
        next_ask = 0.0
        while time.time() < t_end and not found:
            if time.time() >= next_ask:
                s.write(b"#ID?\n")
                next_ask = time.time() + 0.4
            buf = (buf + s.read(512))[-4096:]
            found = parse_ident(buf)
    finally:
        s.close()
    return found


def split_host(text):
    """'host' oder 'host:port' -> (host, port)."""
    host, _, port = text.strip().partition(":")
    if not host:
        raise ValueError("Keine WLAN-Adresse angegeben")
    if port and not (port.isdigit() and 0 < int(port) < 65536):
        raise ValueError(f"Ungültiger Port: {port}")
    return host, int(port) if port else WLAN_PORT


def probe_host(host, port, timeout=2.5):
    """Wie probe_port, aber ueber WLAN. Wirft OSError, wenn keine Verbindung zustande kommt."""
    with socket.create_connection((host, port), timeout=3) as s:
        s.settimeout(0.2)
        s.sendall(b"#ID?\n")
        buf = b""
        t_end = time.time() + timeout
        while time.time() < t_end:
            try:
                data = s.recv(4096)
            except socket.timeout:
                continue
            if not data:
                break
            buf = (buf + data)[-8192:]
            found = parse_ident(buf)
            if found:
                return found
    return None


# ----------------------------------------------------------------------------
# Datenquellen
# ----------------------------------------------------------------------------
class SerialSource:
    def __init__(self, port, baud, stopbits):
        self.ser = serial.Serial(port, baud, timeout=0, stopbits=stopbits)

    def read(self):
        n = self.ser.in_waiting
        return self.ser.read(n) if n else b""

    def write(self, b):
        self.ser.write(b)

    def close(self):
        self.ser.close()


class TcpSource:
    """ESP32 ueber WLAN. Liefert denselben Bytestrom wie der COM-Port."""

    def __init__(self, host, port):
        self.sock = socket.create_connection((host, port), timeout=3)
        self.sock.settimeout(1)

    def read(self):
        self.sock.setblocking(False)
        try:
            data = self.sock.recv(65536)
        except BlockingIOError:
            return b""
        finally:
            self.sock.settimeout(1)
        if not data:
            raise ConnectionError("Verbindung vom ESP32 beendet")
        return data

    def write(self, b):
        self.sock.sendall(b)

    def close(self):
        self.sock.close()


class DemoSource:
    """Simuliertes Gerät. Läuft wie der echte LDS-007 erst nach startlds$."""

    def __init__(self):
        self.dev = DemoLidar()
        self.running = False

    def read(self):
        data = self.dev.read()  # Zeit läuft weiter, auch wenn gestoppt
        return data if self.running else b""

    def write(self, b):
        if b"startlds$" in b:
            self.running = True
        elif b"stoplds$" in b:
            self.running = False

    def close(self):
        pass


# ----------------------------------------------------------------------------
# Kleine Widgets
# ----------------------------------------------------------------------------
class Tile(QtWidgets.QFrame):
    def __init__(self, title, unit="", hint=""):
        super().__init__()
        self.setObjectName("panel")
        lay = QtWidgets.QVBoxLayout(self)
        lay.setContentsMargins(12, 8, 12, 8)
        lay.setSpacing(0)
        t = QtWidgets.QLabel(title.upper())
        t.setObjectName("title")
        self.v = QtWidgets.QLabel("–")
        self.v.setObjectName("value")
        u = QtWidgets.QLabel(unit)
        u.setObjectName("unit")
        lay.addWidget(t)
        lay.addWidget(self.v)
        lay.addWidget(u)
        if hint:
            self.setToolTip(hint)

    def set(self, text, color=None):
        self.v.setText(text)
        self.v.setStyleSheet(f"color: {color};" if color else "")


def panel(title, widget):
    f = QtWidgets.QFrame()
    f.setObjectName("panel")
    lay = QtWidgets.QVBoxLayout(f)
    lay.setContentsMargins(10, 8, 10, 10)
    h = QtWidgets.QLabel(title.upper())
    h.setObjectName("h")
    lay.addWidget(h)
    lay.addWidget(widget)
    return f


# ----------------------------------------------------------------------------
# Radar-Ansicht
# ----------------------------------------------------------------------------
class Radar(pg.PlotWidget):
    TRAIL = 18          # Linien im Nachleucht-Faecher des Strahls
    TRAIL_DEG = 40

    def __init__(self):
        super().__init__(background=BG)
        self.setAspectLocked(True)
        self.hideAxis("bottom")
        self.hideAxis("left")
        self.setMenuEnabled(False)
        self.max_r = 4000
        self.static = []
        # Strahl + Faecher
        self.trail = []
        for i in range(self.TRAIL):
            a = int(45 * (1 - i / self.TRAIL) ** 2)
            c = pg.PlotCurveItem(pen=pg.mkPen(QtGui.QColor(40, 224, 176, a), width=2))
            self.addItem(c)
            self.trail.append(c)
        self.beam = pg.PlotCurveItem(pen=pg.mkPen(QtGui.QColor(120, 255, 210, 140), width=1.5))
        self.addItem(self.beam)
        # Punkte
        self.glow = pg.ScatterPlotItem(size=11, pen=None, pxMode=True)
        self.pts = pg.ScatterPlotItem(size=4, pen=None, pxMode=True)
        self.weak = pg.ScatterPlotItem(size=7, brush=None, pxMode=True, symbol="o")
        self.inv = pg.ScatterPlotItem(size=7, pen=pg.mkPen(ERR, width=1.5), brush=None,
                                      pxMode=True, symbol="x")
        self.marked = pg.ScatterPlotItem(size=9, pen=pg.mkPen("w", width=1.5), brush=None, pxMode=True)
        for it in (self.glow, self.pts, self.weak, self.inv, self.marked):
            self.addItem(it)
        self.addItem(pg.ScatterPlotItem([0], [0], size=14, symbol="t1",
                                        brush=pg.mkBrush(ACCENT), pen=None))
        self.set_range(4000)

    def set_range(self, max_r):
        self.max_r = max_r
        for it in self.static:
            self.removeItem(it)
        self.static = []
        step = 500 if max_r <= 3000 else 1000
        t = np.linspace(0, 2 * np.pi, 180)
        for r in range(step, max_r + 1, step):
            c = pg.PlotCurveItem(r * np.cos(t), r * np.sin(t),
                                 pen=pg.mkPen(GRID, width=1))
            lbl = pg.TextItem(f"{r / 1000:g} m", color=DIM, anchor=(0, 1))
            lbl.setPos(r * math.cos(math.radians(80)), r * math.sin(math.radians(80)))
            self.static += [c, lbl]
        for deg in range(0, 360, 30):
            a = math.radians(deg)
            ln = pg.PlotCurveItem([0, max_r * math.cos(a)], [0, max_r * math.sin(a)],
                                  pen=pg.mkPen(GRID, width=1, style=QtCore.Qt.DotLine))
            lbl = pg.TextItem(f"{deg}°", color=DIM, anchor=(0.5, 0.5))
            lbl.setPos(max_r * 1.07 * math.cos(a), max_r * 1.07 * math.sin(a))
            self.static += [ln, lbl]
        for it in self.static:
            it.setZValue(-10)
            self.addItem(it)
        m = max_r * 1.15
        self.setRange(xRange=(-m, m), yRange=(-m, m), padding=0)

    def mark(self, x, y):
        """Punkte weiss umranden (Wand beim Kalibrieren)."""
        self.marked.setData(x, y)

    def show_beam(self, on):
        self.beam.setVisible(on)
        for c in self.trail:
            c.setVisible(on)

    def set_beam(self, deg):
        r = self.max_r
        a = math.radians(deg)
        self.beam.setData([0, r * math.cos(a)], [0, r * math.sin(a)])
        for i, c in enumerate(self.trail):
            b = math.radians(deg - i * self.TRAIL_DEG / self.TRAIL)
            c.setData([0, r * math.cos(b)], [0, r * math.sin(b)])


# ----------------------------------------------------------------------------
# Hauptfenster
# ----------------------------------------------------------------------------
class MainWindow(QtWidgets.QMainWindow):
    def __init__(self, mode=MODE_DEMO, host=WLAN_HOST):
        super().__init__()
        self.setWindowTitle(f"LidarScanner {__version__} · LDS-007")
        self.resize(1500, 900)
        self.src = None
        self.parser = LdsParser()
        self.reset_data()

        # ---------- Bedienleiste ----------
        self.mode = QtWidgets.QComboBox()
        self.mode.addItems(["Demo-Gerät", "Seriell (USB-UART)", "WLAN (TCP)"])
        self.mode.setCurrentIndex(mode)
        self.host = QtWidgets.QLineEdit(host)
        self.host.setMinimumWidth(110)
        self.host.setToolTip("Adresse des ESP32: Name oder IP, bei Bedarf mit :Port")
        self.port = QtWidgets.QComboBox()
        self.port.setMinimumWidth(110)
        refresh = self.refresh_btn = QtWidgets.QPushButton("⟳")
        refresh.setToolTip("Ports neu suchen")
        self.find_btn = QtWidgets.QPushButton("LDS007 suchen")
        self.find_btn.setToolTip("LDS007-ESP32 mit #ID? suchen: an allen COM-Ports oder unter der WLAN-Adresse")
        self.baud = QtWidgets.QComboBox()
        self.baud.addItems(["115200", "230400", "153600", "128000", "57600"])
        self.fmt = QtWidgets.QComboBox()
        self.fmt.addItems(["8N1", "8N2"])
        self.conn = QtWidgets.QPushButton("Verbinden")
        self.conn.setObjectName("primary")
        self.cmd = QtWidgets.QLineEdit("#ID?")
        self.cmd.setMaximumWidth(120)
        self.cmd.setMinimumWidth(90)
        b_send = QtWidgets.QPushButton("Senden")
        self.cmd.setToolTip("Freies Kommando, z. B. #ID?, #INFO?, #PING")
        self.run_btn = QtWidgets.QPushButton("▶ Start")
        self.run_btn.setObjectName("run")
        self.run_btn.setToolTip("Lidar starten (sendet startlds$)")
        self.stop_btn = QtWidgets.QPushButton("■ Stop")
        self.stop_btn.setObjectName("halt")
        self.stop_btn.setToolTip("Lidar stoppen (sendet stoplds$)")
        self.run_btn.setEnabled(False)
        self.stop_btn.setEnabled(False)
        self.color_by = QtWidgets.QComboBox()
        self.color_by.addItems(["Farbe: Entfernung", "Farbe: Intensität"])
        self.persist = QtWidgets.QDoubleSpinBox()
        self.persist.setRange(0.2, 10)
        self.persist.setValue(1.5)
        self.persist.setSuffix(" s")
        self.persist.setToolTip("Nachleuchtdauer der Punkte")
        self.avg_box = QtWidgets.QComboBox()
        self.avg_box.addItem("Mittelung: aus", 1)
        for n in (3, 5, 10, 20):
            self.avg_box.addItem(f"Mittelung: {n} U", n)
        self.avg_box.setToolTip("Distanz pro Winkel über mehrere Umdrehungen mitteln (Ausreißer\n"
                                "werden verworfen). Ruhigeres Bild, folgt Bewegungen aber\n"
                                "langsamer: 10 Umdrehungen dauern gut 2 s.")
        self.rng = QtWidgets.QSpinBox()
        self.rng.setRange(1000, 12000)
        self.rng.setSingleStep(1000)
        self.rng.setValue(4000)
        self.rng.setSuffix(" mm")
        self.cs = QtWidgets.QCheckBox("Prüfsumme")
        self.cs.setChecked(True)
        self.show_inv = QtWidgets.QCheckBox("Ungültige")
        self.show_inv.setChecked(True)
        self.pause = QtWidgets.QCheckBox("Einfrieren")
        self.beam_chk = QtWidgets.QCheckBox("Strahl")
        self.beam_chk.setChecked(True)
        self.beam_chk.setToolTip("Animierten Scan-Strahl ein- oder ausblenden")
        self.beam_slider = QtWidgets.QSlider(QtCore.Qt.Horizontal)
        self.beam_slider.setRange(10, 100)        # Zehntelsekunden: 1,0 .. 10,0 s
        self.beam_slider.setValue(40)
        self.beam_slider.setFixedWidth(110)
        self.beam_slider.setToolTip("Dauer einer Strahl-Umdrehung (nur Anzeige, "
                                    "der Lidar dreht unverändert schnell)")
        self.beam_lbl = QtWidgets.QLabel("4,0 s/U")
        self.beam_lbl.setMinimumWidth(52)
        b_csv = QtWidgets.QPushButton("CSV")
        b_csv.setToolTip("Aktuellen Scan speichern")

        bar = QtWidgets.QHBoxLayout()
        for w in (self.mode, self.host, self.port, refresh, self.find_btn, self.baud, self.fmt, self.conn,
                  self.run_btn, self.stop_btn,
                  self._sep(), self.cmd, b_send, self._sep(),
                  self.color_by, self.persist, self.rng, self.cs, self.show_inv,
                  self.pause, self._sep(), self.beam_chk, self.beam_slider,
                  self.beam_lbl, b_csv):
            bar.addWidget(w)
        bar.addStretch()

        # ---------- Radar ----------
        self.radar = Radar()
        self.hud = QtWidgets.QLabel(self.radar)
        self.hud.setStyleSheet(f"background: transparent; color: {ACCENT};"
                               "font-family: Consolas, monospace; font-size: 10pt;")
        self.hud.move(16, 12)
        self.badge = QtWidgets.QLabel("LDS-007 · Format am 18.12. bestätigt", self.radar)
        self.badge.setStyleSheet(f"background: rgba(40,224,176,25); color: {ACCENT};"
                                 "border: 1px solid rgba(40,224,176,90); border-radius: 8px; padding: 3px 8px;")
        self.badge.adjustSize()

        # ---------- Kacheln ----------
        self.t_rpm = Tile("Drehzahl (Header)", "U/min · Rohwert/112,7 (gemessen)",
                          "Aus Byte 2..3 jedes Frames. Teiler 112,7 am LDS-007 gemessen.")
        self.t_rps = Tile("Scan-Frequenz", "Hz · gemessen", "Gemessen aus den Umläufen des Winkelindex")
        self.t_raw = Tile("Drehzahl-Rohwert", "Byte 2..3", "LDS-007: ~30200 im Dauerbetrieb")
        self.t_fps = Tile("Pakete", "pro Sekunde")
        self.t_pps = Tile("Punkte", "pro Sekunde")
        self.t_valid = Tile("Gültig", "% des letzten Umlaufs")
        self.t_inv = Tile("Ungültig", "Bit 15 · vermutet")
        self.t_weak = Tile("Signal schwach", "Bit 14 · vermutet")
        self.t_cs = Tile("Prüfsummenfehler", "gesamt")
        self.t_spd = Tile("Zusatzframes", "Index FB/FC")
        self.t_sync = Tile("Sync-Pakete", "5A A5 (Hochlauf)")
        self.t_bps = Tile("Datenrate", "Byte/s")
        tiles = QtWidgets.QGridLayout()
        tiles.setSpacing(8)
        for i, t in enumerate((self.t_rpm, self.t_rps, self.t_raw, self.t_fps,
                               self.t_pps, self.t_valid, self.t_inv, self.t_weak,
                               self.t_cs, self.t_spd, self.t_sync, self.t_bps)):
            tiles.addWidget(t, i // 4, i % 4)
        tiles_w = QtWidgets.QWidget()
        tiles_w.setLayout(tiles)

        # ---------- Drehzahlverlauf ----------
        self.rpm_plot = pg.PlotWidget(background=PANEL)
        self.rpm_plot.setMinimumHeight(140)
        self.rpm_plot.showGrid(x=False, y=True, alpha=0.15)
        self.rpm_plot.setLabel("left", "U/min")
        self.rpm_plot.setLabel("bottom", "s")
        self.rpm_plot.addLegend(offset=(-10, 5), labelTextColor=DIM)
        self.c_rpm = self.rpm_plot.plot(pen=pg.mkPen(ACCENT, width=2), name="Header ÷112,7")
        self.c_meas = self.rpm_plot.plot(pen=pg.mkPen(WARN, width=1.5, style=QtCore.Qt.DashLine),
                                         name="gemessen")

        # ---------- Profil (Distanz + Intensitaet ueber Winkel) ----------
        self.prof = pg.PlotWidget(background=PANEL)
        self.prof.setMinimumHeight(150)
        self.prof.setLabel("bottom", "Winkel", units="°")
        self.prof.setLabel("left", "Distanz [mm]")
        self.prof.setXRange(0, 360, padding=0)
        self.prof.getAxis("left").enableAutoSIPrefix(False)
        self.c_dist = self.prof.plot(pen=pg.mkPen(ACCENT, width=1.5), connect="finite")
        self.int_vb = pg.ViewBox()
        self.prof.showAxis("right")
        self.prof.scene().addItem(self.int_vb)
        self.prof.getAxis("right").linkToView(self.int_vb)
        self.prof.getAxis("right").setLabel("Intensität")
        self.int_vb.setXLink(self.prof)
        self.bars = pg.BarGraphItem(x=np.arange(360), height=np.zeros(360), width=1,
                                    brush=pg.mkBrush(90, 140, 255, 90), pen=None)
        self.int_vb.addItem(self.bars)
        self.prof.getViewBox().sigResized.connect(
            lambda: self.int_vb.setGeometry(self.prof.getViewBox().sceneBoundingRect()))

        # ---------- Letzter Frame ----------
        self.table = QtWidgets.QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["Feld", "Bytes", "Rohwert", "Bedeutung"])
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.table.setMinimumHeight(230)

        self.hex = QtWidgets.QPlainTextEdit()
        self.hex.setReadOnly(True)
        self.hex.setMaximumBlockCount(200)

        # ---------- Layout ----------
        right = QtWidgets.QVBoxLayout()
        right.setSpacing(8)
        right.addWidget(tiles_w)
        right.addWidget(panel("Drehzahlverlauf", self.rpm_plot), 2)
        right.addWidget(panel("Profil: Distanz und Intensität je Winkel", self.prof), 2)
        lower = QtWidgets.QHBoxLayout()
        lower.addWidget(panel("Letzter Frame dekodiert", self.table), 3)
        lower.addWidget(panel("Rohdaten (Hex)", self.hex), 2)
        right.addLayout(lower, 3)
        right_w = QtWidgets.QWidget()
        right_w.setLayout(right)

        split = QtWidgets.QSplitter()
        split.addWidget(self.radar)
        split.addWidget(right_w)
        split.setSizes([800, 700])

        self.status = QtWidgets.QLabel("Bereit")
        self.status.setStyleSheet(f"color: {DIM};")
        root = QtWidgets.QWidget()
        rl = QtWidgets.QVBoxLayout(root)
        rl.addLayout(bar)
        rl.addWidget(split, 1)
        foot = QtWidgets.QHBoxLayout()
        foot.addWidget(self.status, 1)
        foot.addWidget(self.avg_box)
        self.cal_btn = QtWidgets.QPushButton()
        self.cal_btn.clicked.connect(self.open_calibration)
        foot.addWidget(self.cal_btn)
        self.plan_btn = QtWidgets.QPushButton("Grundriss")
        self.plan_btn.setToolTip("Scans von mehreren Standorten zu einem Grundriss zusammensetzen")
        self.plan_btn.clicked.connect(self.open_floorplan)
        foot.addWidget(self.plan_btn)
        self.plan_win = None
        self.update_btn = QtWidgets.QPushButton()
        self.update_btn.setObjectName("update")
        self.update_btn.hide()
        self.update_btn.clicked.connect(self.install_update)
        foot.addWidget(self.update_btn)
        ver = QtWidgets.QLabel(f"v{__version__}")
        ver.setStyleSheet(f"color: {DIM};")
        foot.addWidget(ver)
        rl.addLayout(foot)
        self.setCentralWidget(root)
        self.setStyleSheet(STYLE)

        # ---------- Signale ----------
        refresh.clicked.connect(self.refresh_ports)
        self.find_btn.clicked.connect(self.find_device)
        self.conn.clicked.connect(self.toggle)
        b_send.clicked.connect(self.send_cmd)
        self.run_btn.clicked.connect(self.start_lidar)
        self.stop_btn.clicked.connect(self.stop_lidar)
        self.cs.toggled.connect(lambda v: setattr(self.parser, "check_checksum", v))
        self.rng.valueChanged.connect(self.radar.set_range)
        self.mode.currentIndexChanged.connect(self._mode_changed)
        self.avg_box.currentIndexChanged.connect(self._update_dist)
        self.pause.toggled.connect(self._pause_toggled)
        b_csv.clicked.connect(self.save_csv)
        self.beam_chk.toggled.connect(self._beam_toggled)
        self.beam_slider.valueChanged.connect(
            lambda v: self.beam_lbl.setText(f"{v / 10:.1f} s/U".replace(".", ",")))

        self.io_timer = QtCore.QTimer(self)
        self.io_timer.timeout.connect(self.poll)
        self.io_timer.start(10)
        self.anim = QtCore.QTimer(self)
        self.anim.timeout.connect(self.animate)
        self.anim.start(33)    # ~30 fps
        self.stat_timer = QtCore.QTimer(self)
        self.stat_timer.timeout.connect(self.update_stats)
        self.stat_timer.start(250)

        self.refresh_ports()
        self.cal_dialog = None
        self.cal = calibration.Calibration()
        cal_error = None
        try:
            self.cal = calibration.load()
        except ValueError as e:
            cal_error = str(e)
        self._mode_changed()
        if cal_error:
            self.cal_btn.setText("Kalibrierung: Datei fehlerhaft")
            self.cal_btn.setToolTip(f"{cal_error}\nEs wird nichts korrigiert.")
            self.status.setText(f"Kalibrierung nicht geladen, es wird nichts korrigiert. {cal_error}")

        # ---------- Update-Prüfung (GitHub-Releases, im Hintergrund) ----------
        self._update_found = None
        update.im_hintergrund(lambda gefunden: setattr(self, "_update_found", gefunden))
        self._update_timer = QtCore.QTimer(self)
        self._update_timer.timeout.connect(self._check_update_result)
        self._update_timer.start(500)
        self._update_polls = 0
        if mode == MODE_DEMO:
            self.toggle()
            self.start_lidar()

    # ------------------------------------------------------------------
    @staticmethod
    def _sep():
        s = QtWidgets.QFrame()
        s.setFrameShape(QtWidgets.QFrame.VLine)
        s.setStyleSheet(f"color: {GRID};")
        return s

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        QtCore.QTimer.singleShot(0, self._place_badge)

    def _place_badge(self):
        self.badge.adjustSize()  # erst nach dem Stylesheet die volle Breite
        self.badge.move(14, 38)

    LIVE_TIMEOUT = 0.6  # s ohne gültige Frames = Lidar steht

    def _live(self):
        return self.src is not None and (time.time() - getattr(self, "last_rx_t", 0.0)) < self.LIVE_TIMEOUT

    def reset_data(self):
        self.last_rx_t = 0.0
        self.avg = ScanAverager()
        self.dist = np.full(360, np.nan)       # angezeigte Distanz (ggf. gemittelt und korrigiert)
        self.dist_raw = np.full(360, np.nan)
        self.spread = np.full(360, np.nan)     # Streuung in mm, nur mit Mittelung
        self.samples = np.zeros(360, int)      # gueltige Werte im Mittelungsfenster
        self.inv_raw = np.zeros(360, bool)     # letzter Einzelwert ungueltig (Statistik)
        self.inten = np.zeros(360)
        self.stamp = np.zeros(360)
        self.inv_mask = np.zeros(360, bool)
        self.weak_mask = np.zeros(360, bool)
        self.t_start = time.time()
        self.rpm_hist = deque(maxlen=600)
        self.meas_hist = deque(maxlen=600)
        self.rev_times = deque(maxlen=10)
        self.last_idx = None
        self.vis_deg = 0.0
        self.vis_t = time.time()
        self.last_frame = None
        self.cnt = dict(frames=0, points=0, bytes=0)
        self.cnt_prev = dict(frames=0, points=0, bytes=0, t=time.time())
        self.rates = dict(frames=0, points=0, bytes=0)

    def _update_dist(self, *_):
        raw, spread, self.samples = self.avg.result(self.avg_box.currentData())
        cal = self.active_cal()
        self.dist_raw = raw                    # ohne Kalibrierung
        self.dist = np.maximum(cal.apply(raw), 0)
        self.spread = spread * cal.factor
        self.inv_mask = np.isnan(self.dist) & (self.avg.seen > 0)

    def is_demo(self):
        return self.mode.currentIndex() == MODE_DEMO

    def active_cal(self):
        """Gespeicherte Kalibrierung, im Demo-Modus eine neutrale."""
        return calibration.Calibration() if self.is_demo() else self.cal

    def set_calibration(self, cal):
        self.cal = cal
        self._show_cal()
        self._update_dist()

    def _show_cal(self):
        c = self.cal
        self.cal_btn.setText("Kalibrierung: aktiv" if self.active_cal().active else "Kalibrierung: aus")
        self.cal_btn.setToolTip(
            f"Versatz {c.offset:+.1f} mm, Faktor {c.factor:.4f} ({c.day or 'ohne Datum'})\n{calibration.CAL_FILE}"
            if c.active else "Festen Messfehler des Lidars bestimmen und herausrechnen")

    def open_calibration(self):
        if self.cal_dialog is None:
            self.cal_dialog = CalibrationDialog(self)
        self.cal_dialog.refresh()
        self.cal_dialog.show()
        self.cal_dialog.raise_()
        self.cal_dialog.activateWindow()

    def open_floorplan(self):
        first = self.plan_win is None
        if first:
            self.plan_win = FloorplanWindow(self)
        self.plan_win.show()
        self.plan_win.raise_()
        self.plan_win.activateWindow()
        if first:
            self.plan_win.offer_recovery()

    def _pause_toggled(self, on):
        if not on:
            self.avg.clear()  # Werte von vor dem Einfrieren nicht mitmitteln

    def _beam_toggled(self, on):
        self._beam_vis = None
        self.radar.show_beam(on and self._scan_hz() > 0)
        self.beam_slider.setEnabled(on)

    def _mode_changed(self):
        self._show_cal()
        self._update_dist()
        if self.cal_dialog:
            self.cal_dialog.refresh()
        mode = self.mode.currentIndex()
        for w in (self.port, self.baud, self.fmt):
            w.setEnabled(mode == MODE_SERIAL)
        for w in (self.port, self.refresh_btn, self.baud, self.fmt):
            w.setVisible(mode != MODE_WLAN)
        self.host.setVisible(mode == MODE_WLAN)
        self.find_btn.setEnabled(True)

    def refresh_ports(self):
        self.port.clear()
        if serial is None:
            self.port.addItem("pyserial fehlt")
            return
        for p in serial.tools.list_ports.comports():
            self.port.addItem(p.device, p.device)
            self.port.setItemData(self.port.count() - 1, p.description,
                                  QtCore.Qt.ToolTipRole)

    def find_wlan(self):
        if self.src:
            self.toggle()
        try:
            host, port = split_host(self.host.text())
            self.status.setText(f"Frage {host} ab …")
            QtWidgets.QApplication.processEvents()
            ident = probe_host(host, port)
        except (OSError, ValueError) as e:
            self.status.setText(f"Nicht erreichbar: {e}")
            return
        if ident and ident.upper() == DEVICE_ID:
            self.status.setText(f"{DEVICE_ID} gefunden unter {host}. „Verbinden“ klicken.")
        else:
            self.status.setText(f"Unter {host} antwortet kein {DEVICE_ID}.")

    def find_device(self):
        if self.mode.currentIndex() == MODE_WLAN:
            self.find_wlan()
            return
        if serial is None:
            self.status.setText("pyserial ist nicht installiert")
            return
        if self.src and self.mode.currentIndex() == MODE_SERIAL:
            self.toggle()
        self.refresh_ports()
        baud = int(self.baud.currentText())
        hit = None
        for i in range(self.port.count()):
            port = self.port.itemData(i) or self.port.itemText(i)
            self.status.setText(f"Frage {port} ab …")
            QtWidgets.QApplication.processEvents()
            ident = probe_port(port, baud)
            if ident:
                self.port.setItemText(i, f"{port} · {ident}")
                if ident.upper() == DEVICE_ID and hit is None:
                    hit = i
        if hit is not None:
            self.port.setCurrentIndex(hit)
            self.mode.setCurrentIndex(MODE_SERIAL)
            self.status.setText(f"{DEVICE_ID} gefunden an {self.port.itemData(hit)}. „Verbinden“ klicken.")
        else:
            self.status.setText(f"Kein {DEVICE_ID} gefunden. Firmware geflasht und Baudrate richtig?")

    def start_lidar(self):
        if not self.src:
            return
        self.send(b"startlds$")
        self.avg.clear()  # keine Werte aus dem vorigen Lauf mitmitteln
        self._set_running(True)
        self.status.setText("Lidar gestartet. Der Motor läuft in etwa 2 s hoch.")

    def stop_lidar(self):
        if not self.src:
            return
        self.send(b"stoplds$")
        self._set_running(False)
        self.status.setText("Lidar gestoppt.")

    def _set_running(self, on):
        self.running = on
        for btn, act in ((self.run_btn, on), (self.stop_btn, not on and self.src is not None)):
            btn.setProperty("active", "true" if act else "false")
            btn.style().unpolish(btn)
            btn.style().polish(btn)

    def toggle(self):
        if self.src:
            if getattr(self, "running", False):
                self.send(b"stoplds$")  # Motor beim Trennen anhalten
            self.src.close()
            self.src = None
            self._set_connected(False)
            self.status.setText("Getrennt")
            return
        self.parser = LdsParser(self.cs.isChecked())
        self.reset_data()
        try:
            if self.mode.currentIndex() == MODE_DEMO:
                self.src = DemoSource()
                self.status.setText("Demo-Gerät verbunden. Mit ▶ Start loslegen (simulierter Raum, Person, Glasfront, Schrank).")
            elif self.mode.currentIndex() == MODE_WLAN:
                host, port = split_host(self.host.text())
                self.status.setText(f"Verbinde mit {host} …")
                QtWidgets.QApplication.processEvents()
                self.src = TcpSource(host, port)
                self.status.setText(f"Verbunden mit {host}. Mit ▶ Start den Lidar starten.")
            else:
                if serial is None:
                    raise RuntimeError("pyserial ist nicht installiert")
                port = self.port.currentData() or self.port.currentText()
                if not port:
                    raise RuntimeError("Kein Port gewählt")
                sb = 2 if self.fmt.currentText() == "8N2" else 1
                self.src = SerialSource(port, int(self.baud.currentText()), sb)
                self.status.setText(f"Verbunden mit {port}. Mit ▶ Start den Lidar starten.")
        except Exception as e:  # noqa: BLE001
            self.status.setText(f"Fehler: {e}")
            self.src = None
            return
        self._set_connected(True)

    def _set_connected(self, on):
        self.conn.setText("Trennen" if on else "Verbinden")
        self.conn.setProperty("connected", "true" if on else "false")
        self.conn.style().unpolish(self.conn)
        self.conn.style().polish(self.conn)
        self.mode.setEnabled(not on)
        self.host.setEnabled(not on)
        self.run_btn.setEnabled(on)
        self.stop_btn.setEnabled(on)
        self._set_running(False)

    def send_cmd(self):
        text = self.cmd.text()
        if text.startswith("#"):
            text += "\n"  # Steuerbefehle an den ESP32 enden mit einem Zeilenende
        self.send(text.encode())

    def send(self, b):
        if self.src:
            try:
                self.src.write(b)
            except OSError:  # Verbindung weg: poll() meldet das und trennt
                return
            self.hex.appendPlainText(f">> {b.decode(errors='replace')}")

    # ------------------------------------------------------------------
    def poll(self):
        if not self.src:
            return
        try:
            data = self.src.read()
        except Exception as e:  # noqa: BLE001
            self.toggle()
            self.status.setText(f"Lesefehler: {e}")
            return
        if not data:
            return
        self.cnt["bytes"] += len(data)
        if self.hex.isVisible() and not self.pause.isChecked():
            self.hex.appendPlainText(data[:44].hex(" ").upper())
        now = time.time()
        fresh = False
        for f in self.parser.feed(data):
            self.cnt["frames"] += 1
            self.last_rx_t = now
            if self.last_idx is not None and f.index < self.last_idx:
                self.rev_times.append(now)
            self.last_idx = f.index
            self.last_frame = f
            self.rpm_hist.append((now - self.t_start, f.rpm))
            if self.pause.isChecked():
                continue
            for p in f.points:
                self.cnt["points"] += 1
                a = p.angle
                self.stamp[a] = now
                self.inv_raw[a] = p.invalid or p.dist == 0
                self.weak_mask[a] = p.weak
                self.avg.push(a, np.nan if self.inv_raw[a] else p.dist)
                self.inten[a] = p.intensity
            fresh = True
        if fresh:
            self._update_dist()

    def _scan_hz(self):
        if not self._live() or len(self.rev_times) < 2:
            return 0.0
        span = self.rev_times[-1] - self.rev_times[0]
        return (len(self.rev_times) - 1) / span if span > 0 else 0.0

    def animate(self):
        now = time.time()
        hz = self._scan_hz()
        # Strahl: eigene, ruhige Anzeigegeschwindigkeit (unabhaengig von der echten Drehzahl)
        dt = now - self.vis_t
        self.vis_t = now
        live = hz > 0
        if self.beam_chk.isChecked() and live != getattr(self, "_beam_vis", None):
            self.radar.show_beam(live)  # Strahl nur zeigen, solange Daten kommen
            self._beam_vis = live
        if live and self.beam_chk.isChecked():
            period = self.beam_slider.value() / 10.0
            self.vis_deg = (self.vis_deg + dt * 360.0 / period) % 360
            self.radar.set_beam(self.vis_deg)
        if self.pause.isChecked():
            age = np.zeros(360)
        else:
            age = now - self.stamp
        persist = self.persist.value()
        alpha = np.clip(1 - age / persist, 0, 1)
        ang = np.radians(np.arange(360))
        valid = ~np.isnan(self.dist) & (alpha > 0.02)
        d = self.dist[valid]
        x, y = d * np.cos(ang[valid]), d * np.sin(ang[valid])
        if self.color_by.currentIndex() == 0:
            v = np.clip(d / self.radar.max_r, 0, 1)
        else:
            iv = self.inten[valid]
            v = 1 - np.clip(iv / max(np.percentile(iv, 95) if len(iv) else 1, 1), 0, 1)
        cols = CMAP.map(v, mode="byte") if len(v) else np.zeros((0, 4), np.uint8)
        a = alpha[valid]
        br = [QtGui.QColor(int(c[0]), int(c[1]), int(c[2]), int(255 * k)) for c, k in zip(cols, a)]
        gl = [QtGui.QColor(int(c[0]), int(c[1]), int(c[2]), int(60 * k)) for c, k in zip(cols, a)]
        self.radar.pts.setData(x, y, brush=br)
        self.radar.glow.setData(x, y, brush=gl)
        wm = valid & self.weak_mask
        self.radar.weak.setData(self.dist[wm] * np.cos(ang[wm]), self.dist[wm] * np.sin(ang[wm]),
                          pen=pg.mkPen(WARN, width=1))
        if self.show_inv.isChecked():
            im = self.inv_mask & (alpha > 0.02)
            r = self.radar.max_r * 0.97
            self.radar.inv.setData(r * np.cos(ang[im]), r * np.sin(ang[im]))
        else:
            self.radar.inv.setData([], [])

    def update_stats(self):
        now = time.time()
        dt = now - self.cnt_prev["t"]
        for k in ("frames", "points", "bytes"):
            self.rates[k] = (self.cnt[k] - self.cnt_prev[k]) / dt if dt > 0 else 0
            self.cnt_prev[k] = self.cnt[k]
        self.cnt_prev["t"] = now
        p = self.parser
        hz = self._scan_hz()
        f = self.last_frame
        if not self._live():
            f = None
            if self.src and self.rev_times:
                self.rev_times.clear()
        self.t_rpm.set(f"{f.rpm:.0f}" if f else ("0" if self.src else "–"), ACCENT if f else DIM)
        self.t_rps.set(f"{hz:.2f}", None)
        self.t_raw.set(f"{f.speed_raw}" if f else "–")
        self.t_fps.set(f"{self.rates['frames']:.0f}")
        self.t_pps.set(f"{self.rates['points']:.0f}")
        recent = (now - self.stamp) < max(1.5 / hz, 0.3) if hz > 0 else np.zeros(360, bool)
        n = recent.sum()
        if n:
            good = (recent & ~self.inv_raw).sum()
            pct = 100 * good / n
            self.t_valid.set(f"{pct:.0f} %", ACCENT if pct > 90 else WARN)
            self.t_inv.set(f"{(recent & self.inv_raw).sum()}", ERR if (recent & self.inv_raw).any() else None)
            self.t_weak.set(f"{(recent & self.weak_mask).sum()}", WARN if (recent & self.weak_mask).any() else None)
        self.t_cs.set(f"{p.frames_bad}", ERR if p.frames_bad else None)
        self.t_spd.set(f"{p.aux_frames + p.speed_err}")
        self.t_sync.set(f"{p.sync_packets}")
        self.t_bps.set(f"{self.rates['bytes']:.0f}")
        if hz > 0:
            self.meas_hist.append((now - self.t_start, hz * 60))
        if self.rpm_hist:
            h = np.array(self.rpm_hist)
            self.c_rpm.setData(h[:, 0], h[:, 1])
        if self.meas_hist:
            m = np.array(self.meas_hist)
            self.c_meas.setData(m[:, 0], m[:, 1])
        # Profil
        self.c_dist.setData(np.arange(360), self.dist)
        self.bars.setOpts(height=self.inten)
        self.int_vb.setYRange(0, max(self.inten.max(), 1) * 1.1)
        # Tabelle
        if f:
            self.fill_table(f)
        self.hud.setText(
            f"◉ {('DEMO', 'SERIELL', 'WLAN')[self.mode.currentIndex()]}   "
            f"{(f.rpm if f else 0):.0f} U/min   {hz:.1f} Hz   "
            f"{int((~np.isnan(self.dist) & ((now - self.stamp) < self.persist.value())).sum())} Punkte"
            + (f"   Ø {self.avg_box.currentData()} U" if self.avg_box.currentData() > 1 else "")
            + ("   kalibriert" if self.active_cal().active else ""))
        self.hud.adjustSize()
        self._place_badge()
        if self._live():  # sonst Meldungen (Fehler, Suchergebnis) stehen lassen
            self.status.setText(
                f"Bytes gesamt {p.bytes_total}   übersprungen {p.bytes_skipped}   "
                f"Frames ok {p.frames_ok}")

    def fill_table(self, f):
        raw = f.raw
        rows = [
            ("Start", "0", f"0x{raw[0]:02X}", "Frame-Beginn"),
            ("Index", "1", f"0x{raw[1]:02X}", f"Winkel {f.start_angle}°..{f.start_angle + 3}°"),
            ("Drehzahl", "2–3", f"{f.speed_raw}", f"{f.rpm:.1f} U/min (÷112,7)"),
        ]
        for i, pt in enumerate(f.points):
            o = 4 + i * 4
            flags = []
            if pt.invalid:
                flags.append("UNGÜLTIG")
            if pt.weak:
                flags.append("schwach")
            rows.append((f"P{i} Distanz", f"{o}–{o + 1}", f"0x{pt.raw_dist:04X}",
                         f"{pt.angle}°: {pt.dist} mm {' '.join(flags)}"))
            rows.append((f"P{i} Intensität", f"{o + 2}–{o + 3}", f"{pt.intensity}", ""))
        rows.append(("Prüfsumme", "20–21", f"0x{f.checksum:04X}",
                     "ok" if f.checksum_ok else "FALSCH"))
        self.table.setRowCount(len(rows))
        for r, row in enumerate(rows):
            for c, val in enumerate(row):
                it = QtWidgets.QTableWidgetItem(val)
                if "UNGÜLTIG" in val or val == "FALSCH":
                    it.setForeground(QtGui.QColor(ERR))
                elif "schwach" in val:
                    it.setForeground(QtGui.QColor(WARN))
                self.table.setItem(r, c, it)
        self.table.resizeColumnsToContents()

    def save_csv(self):
        fn, _ = QtWidgets.QFileDialog.getSaveFileName(self, "Scan speichern", "scan.csv",
                                                      "CSV (*.csv)")
        if not fn:
            return
        with open(fn, "w", encoding="utf-8") as fh:
            fh.write("winkel_grad;distanz_mm;intensitaet;ungueltig;schwach;x_mm;y_mm;"
                     "streuung_mm;messwerte;distanz_roh_mm;kalibriert\n")
            kal = int(self.active_cal().active)
            for a in range(360):
                d = self.dist[a]
                dd = 0 if np.isnan(d) else round(d)
                rw = 0 if np.isnan(self.dist_raw[a]) else round(self.dist_raw[a])
                sp = "" if np.isnan(self.spread[a]) else f"{self.spread[a]:.1f}".replace(".", ",")
                r = math.radians(a)
                fh.write(f"{a};{dd};{int(self.inten[a])};{int(self.inv_mask[a])};"
                         f"{int(self.weak_mask[a])};{dd * math.cos(r):.0f};{dd * math.sin(r):.0f};"
                         f"{sp};{self.samples[a]};{rw};{kal}\n")
        self.status.setText(f"Gespeichert: {fn}")

    def _check_update_result(self):
        self._update_polls += 1
        if self._update_found:
            ver, _url = self._update_found
            self.update_btn.setText(f"⬆ Update {ver} installieren")
            self.update_btn.setToolTip("Neue Version auf GitHub gefunden")
            self.update_btn.show()
            self._update_timer.stop()
        elif self._update_polls > 30:  # 15 s, danach nicht mehr nachsehen
            self._update_timer.stop()

    def install_update(self):
        if not self._update_found:
            return
        ver, url = self._update_found
        antwort = QtWidgets.QMessageBox.question(
            self, "Update installieren",
            f"LidarScanner {ver} ist verfügbar (installiert: {__version__}).\n\n"
            "Jetzt herunterladen und den Installer starten?\n"
            "LidarScanner wird dafür beendet.")
        if antwort != QtWidgets.QMessageBox.Yes:
            return
        self.update_btn.setEnabled(False)
        self.update_btn.setText("Lade Update …")
        QtWidgets.QApplication.setOverrideCursor(QtCore.Qt.WaitCursor)
        QtWidgets.QApplication.processEvents()
        pfad = update.herunterladen(url)
        QtWidgets.QApplication.restoreOverrideCursor()
        if pfad and update.installer_starten(pfad):
            self.close()
            return
        self.update_btn.setEnabled(True)
        self.update_btn.setText(f"⬆ Update {ver} installieren")
        QtWidgets.QMessageBox.warning(self, "Update", "Das Update konnte nicht geladen werden.\n"
                                      "Bitte später erneut versuchen oder von GitHub laden.")

    def closeEvent(self, ev):
        if self.src:
            if getattr(self, "running", False):
                try:
                    self.src.write(b"stoplds$")
                except Exception:  # noqa: BLE001
                    pass
            self.src.close()
        ev.accept()


def main():
    ap = argparse.ArgumentParser(description="LidarScanner GUI")
    ap.add_argument("--serial", action="store_true", help="echte Hardware statt Demo-Gerät")
    ap.add_argument("--wlan", nargs="?", const=WLAN_HOST, metavar="ADRESSE",
                    help=f"echte Hardware über WLAN (Standard: {WLAN_HOST})")
    args = ap.parse_args()
    pg.setConfigOptions(antialias=True)
    app = QtWidgets.QApplication(sys.argv)
    if args.wlan:
        w = MainWindow(MODE_WLAN, args.wlan)
    else:
        w = MainWindow(MODE_SERIAL if args.serial else MODE_DEMO)
    w.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
