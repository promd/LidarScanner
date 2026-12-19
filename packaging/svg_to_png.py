"""Wandelt SVG-Zeichnungen in PNG (doppelte Auflösung) um.

Aufruf (im Ordner LidarScanner):  python packaging/svg_to_png.py
"""
import os
import sys

from PyQt5 import QtCore, QtGui, QtSvg, QtWidgets

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FILES = [
    ("docs/banner.svg", "docs/images/banner.png"),
    ("hardware/beschaltung_esp32.svg", "docs/images/beschaltung_esp32.png"),
    ("docs/systembild.svg", "docs/images/systembild.png"),
    ("hardware/schaltplan.svg", "hardware/schaltplan.png"),
]
SCALE = 2

app = QtWidgets.QApplication(sys.argv)
for src, dst in FILES:
    r = QtSvg.QSvgRenderer(os.path.join(ROOT, src))
    size = r.viewBox().size() * SCALE
    img = QtGui.QImage(size, QtGui.QImage.Format_ARGB32)
    img.fill(QtCore.Qt.white)
    p = QtGui.QPainter(img)
    p.setRenderHint(QtGui.QPainter.Antialiasing)
    p.setRenderHint(QtGui.QPainter.TextAntialiasing)
    r.render(p)
    p.end()
    img.save(os.path.join(ROOT, dst))
    print(dst, size.width(), "x", size.height())
