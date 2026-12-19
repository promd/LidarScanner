"""Nimmt Screenshots und die Radar-Animation mit dem Demo-Gerät auf.

Aufruf (im Ordner LidarScanner):  python packaging/capture_media.py
Ergebnis in docs/images/: gui_laeuft.png, gui_gestoppt.png, radar.png, radar_animation.gif,
gui_animation.gif, radar_intensitaet.png
"""
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "software", "gui"))
OUT = os.path.join(ROOT, "docs", "images")
os.makedirs(OUT, exist_ok=True)

from PIL import Image  # noqa: E402
from PyQt5 import QtCore, QtGui, QtWidgets  # noqa: E402
import pyqtgraph as pg  # noqa: E402

import lidar_gui  # noqa: E402

FPS = 15
GIF_SECONDS = 6
GIF_WIDTH = 520

pg.setConfigOptions(antialias=True)
app = QtWidgets.QApplication(sys.argv)
w = lidar_gui.MainWindow(demo=True)
w.resize(1600, 920)
w.show()


def qimg_to_pil(qimg):
    qimg = qimg.convertToFormat(QtGui.QImage.Format_RGBA8888)
    ptr = qimg.bits()
    ptr.setsize(qimg.byteCount())
    return Image.frombuffer("RGBA", (qimg.width(), qimg.height()), bytes(ptr), "raw", "RGBA", 0, 1).convert("RGB")


def grab(widget, name):
    widget.grab().save(os.path.join(OUT, name))


def wait(sec):
    end = time.time() + sec
    while time.time() < end:
        app.processEvents(QtCore.QEventLoop.AllEvents, 20)
        time.sleep(0.005)


wait(7.0)           # Demo-Modus verbindet und startet von selbst
print("Status:", w.status.text(), "| Bytes:", w.cnt["bytes"], "| Punkte:", w.cnt["points"])
grab(w, "gui_laeuft.png")
grab(w.radar, "radar.png")

frames = []
for _ in range(FPS * GIF_SECONDS):
    t0 = time.time()
    img = qimg_to_pil(w.radar.grab().toImage())
    h = int(img.height * GIF_WIDTH / img.width)
    frames.append(img.resize((GIF_WIDTH, h), Image.LANCZOS))
    wait(max(0.0, 1.0 / FPS - (time.time() - t0)))
pal = [f.quantize(colors=128, method=Image.MEDIANCUT, dither=Image.NONE) for f in frames]
pal[0].save(os.path.join(OUT, "radar_animation.gif"), save_all=True,
            append_images=pal[1:], duration=int(1000 / FPS), loop=0, optimize=True)



def record(widget, name, seconds, fps, width, colors):
    shots = []
    for _ in range(int(seconds * fps)):
        t0 = time.time()
        img = qimg_to_pil(widget.grab().toImage())
        h = int(img.height * width / img.width)
        shots.append(img.resize((width, h), Image.LANCZOS))
        wait(max(0.0, 1.0 / fps - (time.time() - t0)))
    pal = [f.quantize(colors=colors, method=Image.MEDIANCUT, dither=Image.NONE) for f in shots]
    pal[0].save(os.path.join(OUT, name), save_all=True, append_images=pal[1:],
                duration=int(1000 / fps), loop=0, optimize=True)


record(w, "gui_animation.gif", 6, 10, 960, 160)   # ganze Oberflaeche

w.color_by.setCurrentIndex(1)                     # Farbe: Intensitaet
wait(3.0)
grab(w.radar, "radar_intensitaet.png")
w.color_by.setCurrentIndex(0)

w.stop_lidar()      # ■ Stop
wait(3.0)
grab(w, "gui_gestoppt.png")
w.toggle()
print("Fertig:", OUT)
