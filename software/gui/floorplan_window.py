"""Fenster "Grundriss": setzt Scans von mehreren Standorten zusammen (Rechenteil: mapping.py)."""

import math
import os
import threading
import time
from pathlib import Path

import numpy as np
import pyqtgraph as pg
from PyQt5 import QtCore, QtGui, QtWidgets

import floorplan_io as fio
from mapping import FloorMap, Match, Scan, transform, wrap

AUTOSAVE = Path.home() / "LidarScanner" / "grundriss_autosave.json"
REVS = 20               # Umdrehungen je Standort
TIMEOUT_S = 15.0
HANDLE_MM = 900         # Abstand des Drehgriffs vom Standort
PALETTE = ("#4fa3ff", "#ff6b6b", "#5fd38a", "#ffb347", "#c58bff", "#35d0d8", "#ff8ac0", "#c9a28a")
STATE_COLOR = {"sicher": "#28e0b0", "mehrdeutig": "#ffb347", "unsicher": "#ff5c6c"}


def curve(scan, pose):
    """Punkte und Verbindungen fuer PlotCurveItem."""
    p = transform(pose, scan.pts)
    return p[:, 0], p[:, 1], np.append(scan.linked, False).astype(np.int32)


class FloorplanWindow(QtWidgets.QWidget):
    located = QtCore.pyqtSignal(int, object)      # (Auftragsnummer, Match oder Fehler)

    def __init__(self, main):
        super().__init__(main, QtCore.Qt.Window)
        self.main = main
        self.setWindowTitle("Grundriss")
        self.floor, self.names = FloorMap(), []
        self.items = []             # Zeichnung der uebernommenen Standorte
        self.queue = []             # noch zu bearbeitende CSV-Dateien
        self.scan = None            # neuer Scan, der gerade geprueft wird
        self.scan_name = ""
        self.pose = (0.0, 0.0, 0.0)
        self.match = None
        self.measuring = 0.0        # Startzeit der Messung, 0 = keine
        self.job = 0
        self.busy = False           # Positionssuche laeuft
        self.dirty = False
        self.ruler = []

        # ---------- Karte ----------
        self.plot = pg.PlotWidget(background="#0b0f14")
        self.plot.setAspectLocked(True)
        self.plot.setMenuEnabled(False)
        self.plot.hideButtons()
        for side in ("bottom", "left"):
            ax = self.plot.getAxis(side)
            ax.setScale(0.001)
            ax.enableAutoSIPrefix(False)
            ax.setLabel("m")
        self.plot.showGrid(x=True, y=True, alpha=0.25)
        self.new_curve = pg.PlotCurveItem(pen=pg.mkPen("w", width=2))
        self.new_pts = pg.ScatterPlotItem(size=5, pen=None, brush=pg.mkBrush("w"))
        self.move_h = pg.TargetItem(size=18, symbol="o", pen=pg.mkPen("w", width=2), brush=pg.mkBrush("#ffffff50"))
        self.turn_h = pg.TargetItem(size=14, symbol="s", pen=pg.mkPen("#ffb347", width=2), brush=pg.mkBrush("#ffb34780"))
        self.turn_line = pg.PlotCurveItem(pen=pg.mkPen("#ffb347", width=1, style=QtCore.Qt.DashLine))
        self.ruler_line = pg.PlotCurveItem(pen=pg.mkPen("#ffe066", width=2))
        self.ruler_text = pg.TextItem(color="#ffe066", anchor=(0.5, 1.2), fill=pg.mkBrush("#0b0f14c0"))
        for it in (self.new_curve, self.new_pts, self.turn_line, self.move_h, self.turn_h, self.ruler_line):
            it.setZValue(50)
            self.plot.addItem(it)
        self.ruler_text.setZValue(60)
        self.plot.addItem(self.ruler_text)

        # ---------- Bedienung ----------
        self.take_btn = self._button("Standort aufnehmen", self.start_measure, "primary")
        self.csv_btn = self._button("CSV-Scans hinzufügen …", self.pick_csv)
        self.info = QtWidgets.QLabel()
        self.info.setWordWrap(True)
        self.info.setMinimumHeight(85)
        self.info.setAlignment(QtCore.Qt.AlignTop | QtCore.Qt.AlignLeft)

        self.review = QtWidgets.QGroupBox("Neuer Standort")
        self.choice = QtWidgets.QComboBox()
        self.choice.setToolTip("Weitere Positionen, die auch passen könnten")
        self.choice.activated.connect(self.choose)
        hint = QtWidgets.QLabel("Weißen Kreis ziehen = verschieben,\noranges Quadrat ziehen = drehen.")
        self.snap_btn = self._button("Einrasten", self.snap)
        self.snap_btn.setToolTip("Aus der eingestellten Lage heraus an die Wände der Karte anlegen")
        self.ok_btn = self._button("Übernehmen", self.accept, "run")
        self.no_btn = self._button("Verwerfen", self.discard, "halt")
        lay = QtWidgets.QVBoxLayout(self.review)
        for w in (self.choice, hint, self.snap_btn, self.ok_btn, self.no_btn):
            lay.addWidget(w)

        self.list = QtWidgets.QListWidget()
        self.list.setSelectionMode(QtWidgets.QAbstractItemView.NoSelection)
        self.undo_btn = self._button("Letzten Standort entfernen", self.undo)
        self.rule_chk = QtWidgets.QCheckBox("Strecke messen (zwei Punkte anklicken)")
        self.rule_chk.toggled.connect(self.clear_ruler)
        self.fit_btn = self._button("Alles zeigen", self.show_all)
        self.new_btn = self._button("Neu", self.new)
        self.open_btn = self._button("Öffnen …", self.open)
        self.save_btn = self._button("Speichern …", self.save)
        self.svg_btn = self._button("SVG exportieren …", self.export)
        files = QtWidgets.QGridLayout()
        for k, b in enumerate((self.new_btn, self.open_btn, self.save_btn, self.svg_btn)):
            files.addWidget(b, k // 2, k % 2)
        side = QtWidgets.QVBoxLayout()
        for w in (self.take_btn, self.csv_btn, self.info, self.review, QtWidgets.QLabel("Standorte"), self.list,
                  self.undo_btn, self.rule_chk, self.fit_btn):
            side.addWidget(w)
        side.addLayout(files)
        panel = QtWidgets.QWidget()
        panel.setLayout(side)
        panel.setFixedWidth(310)
        root = QtWidgets.QHBoxLayout(self)
        root.addWidget(self.plot, 1)
        root.addWidget(panel)
        self.resize(1150, 780)

        self.located.connect(self.on_located)
        self.move_h.sigPositionChanged.connect(self.moved)
        self.turn_h.sigPositionChanged.connect(self.turned)
        for h in (self.move_h, self.turn_h):
            h.sigPositionChangeFinished.connect(self.moved_done)
        self.plot.scene().sigMouseClicked.connect(self.clicked)
        self.timer = QtCore.QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(200)
        self.say("Lidar aufstellen und „Standort aufnehmen“ klicken. Ausführlich: GRUNDRISS.md")
        self.show_scan()
        self.redraw()

    def _button(self, text, slot, name=None):
        b = QtWidgets.QPushButton(text)
        if name:
            b.setObjectName(name)
        b.clicked.connect(lambda: slot())
        return b

    def say(self, text, color=None):
        self.info.setText(text)
        self.info.setStyleSheet(f"color: {color};" if color else "")

    # ------------------------------------------------------------------ Aufnahme
    def tick(self):
        ready = self.main._live() and not self.main.pause.isChecked()
        if self.measuring:
            self.check_measure(ready)
        idle = not (self.measuring or self.busy or self.scan)
        self.take_btn.setEnabled(idle and ready)
        self.take_btn.setToolTip("" if ready else "Zuerst im Hauptfenster verbinden, ▶ Start klicken und „Einfrieren“ ausschalten")
        self.review.setEnabled(self.scan is not None and not self.busy)
        for b in (self.csv_btn, self.open_btn):
            b.setEnabled(idle)
        for b in (self.undo_btn, self.new_btn, self.save_btn, self.svg_btn):
            b.setEnabled(idle and bool(self.names))

    def start_measure(self):
        self.main.avg.clear()       # nur Werte vom neuen Standort
        self.measuring = time.time()
        self.tick()

    def check_measure(self, ready):
        avg = self.main.avg
        if not ready:
            self.measuring = 0.0
            self.say("Messung abgebrochen: Es kommen keine Daten.", STATE_COLOR["unsicher"])
        elif (avg.seen >= REVS).mean() > 0.9:
            self.measuring = 0.0
            dist = self.main.active_cal().apply(avg.result(REVS)[0])
            self.begin(Scan(dist), time.strftime("%H:%M:%S"))
        elif time.time() - self.measuring > TIMEOUT_S:
            self.measuring = 0.0
            self.say("Messung abgebrochen: Es kommen zu wenige Daten.", STATE_COLOR["unsicher"])
        else:
            self.say(f"Messe … {int(np.median(avg.seen))} von {REVS} Umdrehungen. Bitte aus dem Bild bleiben.")

    def pick_csv(self):
        files, _ = QtWidgets.QFileDialog.getOpenFileNames(
            self, "CSV-Scans in der Reihenfolge der Standorte", "", "CSV (*.csv)")
        self.add_csv(files)

    def add_csv(self, files):
        self.queue = list(files)
        self.next_csv()

    def next_csv(self):
        while self.queue and self.scan is None:
            path = self.queue.pop(0)
            try:
                scan = Scan(fio.read_csv(path))
            except (OSError, ValueError) as e:
                self.queue = []
                self.say(str(e), STATE_COLOR["unsicher"])
                return
            self.begin(scan, os.path.splitext(os.path.basename(path))[0])

    def begin(self, scan, name):
        """Neuer Scan: Position suchen, danach pruefen lassen."""
        if len(scan.pts) < 30:
            self.say(f"{name}: zu wenige Wandpunkte erkannt. Anderen Standort wählen.", STATE_COLOR["unsicher"])
            return
        if not self.names:          # erster Standort: Waende parallel zum Raster ausrichten
            self.add_scan(scan, name, (0.0, 0.0, -scan.main_direction()))
            self.say(f"Erster Standort „{name}“ gesetzt. Lidar 1 bis 2 m weiter aufstellen, "
                     "sodass er bekannte Wände noch sieht.", STATE_COLOR["sicher"])
            self.show_all()
            return
        self.scan, self.scan_name, self.match = scan, name, None
        self.busy = True
        self.job += 1
        self.say(f"„{name}“: Position wird gesucht …")
        self.tick()
        job, floor = self.job, self.floor       # die Karte bleibt waehrend der Suche unveraendert

        def work():
            try:
                result = floor.locate(scan)
            except Exception as e:  # noqa: BLE001
                result = e
            try:
                self.located.emit(job, result)
            except RuntimeError:    # Fenster inzwischen geschlossen
                pass
        threading.Thread(target=work, daemon=True).start()

    def on_located(self, job, result):
        if job != self.job or self.scan is None:
            return
        self.busy = False
        if isinstance(result, Exception):
            self.say(f"Fehler bei der Suche: {result}", STATE_COLOR["unsicher"])
            result = Match(self.floor.poses[-1], reason="Bitte von Hand einpassen")
        self.match = result
        self.options = [result] + result.others
        self.choice.clear()
        for k, m in enumerate(self.options):
            self.choice.addItem(f"Position {k + 1}: {max(m.value, 0) / 1000:.1f} m passende Wand".replace(".", ","))
        self.choice.setEnabled(len(self.options) > 1)
        self.set_pose(result.pose)
        self.describe(result)
        self.show_all()
        self.tick()

    def describe(self, m, by_hand=False):
        good, wrong = (f"{v / 1000:.1f} m".replace(".", ",") for v in (m.matched, m.conflict))
        fit = f"{good} Wand passen ({m.share:.0%} des Scans), {wrong} widersprechen."
        if by_hand:
            self.say(f"„{self.scan_name}“ von Hand eingestellt. {fit}", STATE_COLOR["mehrdeutig"])
            return
        advice = {"sicher": "Kurz prüfen und übernehmen.",
                  "mehrdeutig": "Unten die richtige Position auswählen.",
                  "unsicher": "Von Hand einpassen oder verwerfen und näher am letzten Standort messen."}[m.status]
        self.say(f"„{self.scan_name}“: {m.status}. {m.reason}. {fit} {advice}", STATE_COLOR[m.status])

    # ------------------------------------------------------------------ Einpassen
    def choose(self, k):
        self.set_pose(self.options[k].pose)
        if k:
            self.describe(self.options[k], by_hand=True)
        else:
            self.describe(self.options[0])

    def set_pose(self, pose):
        self.pose = (float(pose[0]), float(pose[1]), float(wrap(pose[2])))
        self.show_scan()

    def show_scan(self):
        on = self.scan is not None
        for it in (self.new_curve, self.new_pts, self.move_h, self.turn_h, self.turn_line):
            it.setVisible(on)
        if not on:
            return
        x, y, link = curve(self.scan, self.pose)
        self.new_curve.setData(x, y, connect=link)
        self.new_pts.setData(x, y)
        px, py, t = self.pose
        hx, hy = px + HANDLE_MM * math.cos(t), py + HANDLE_MM * math.sin(t)
        self.turn_line.setData([px, hx], [py, hy])
        for h, pos in ((self.move_h, (px, py)), (self.turn_h, (hx, hy))):
            h.blockSignals(True)
            h.setPos(*pos)
            h.blockSignals(False)

    def moved(self, *_):
        if self.scan and not self.busy:
            p = self.move_h.pos()
            self.set_pose((p.x(), p.y(), self.pose[2]))

    def turned(self, *_):
        if self.scan and not self.busy:
            p = self.turn_h.pos()
            self.set_pose((self.pose[0], self.pose[1], math.atan2(p.y() - self.pose[1], p.x() - self.pose[0])))

    def moved_done(self, *_):
        if self.scan and not self.busy:
            self.describe(self.floor.judge(self.scan, self.pose), by_hand=True)

    def snap(self):
        m = self.floor.snap(self.scan, self.pose)
        self.set_pose(m.pose)
        self.describe(m, by_hand=True)

    def accept(self):
        name = self.scan_name
        self.add_scan(self.scan, name, self.pose)
        self.end_review()
        self.say(f"„{name}“ übernommen. Nächsten Standort höchstens 2 m weiter wählen, in Türen immer einen setzen.",
                 STATE_COLOR["sicher"])
        self.next_csv()

    def discard(self):
        name = self.scan_name
        self.end_review()
        self.say(f"„{name}“ verworfen.")
        self.next_csv()

    def end_review(self):
        self.scan = self.match = None
        self.choice.clear()
        self.show_scan()
        self.tick()

    # ------------------------------------------------------------------ Karte
    def add_scan(self, scan, name, pose):
        self.floor.add(scan, pose)
        self.names.append(name)
        self.changed()

    def changed(self):
        """Nach jeder Aenderung zeichnen und zwischenspeichern."""
        self.dirty = True
        self.redraw()
        try:
            if self.names:
                fio.save_project(AUTOSAVE, self.floor, self.names)
            else:
                self.drop_autosave()
        except OSError:
            pass    # Zwischenspeichern ist nur eine Hilfe

    @staticmethod
    def drop_autosave():
        try:
            AUTOSAVE.unlink()
        except OSError:
            pass

    def redraw(self):
        for it in self.items:
            self.plot.removeItem(it)
        self.items = []
        self.list.clear()
        for i, (scan, pose, name) in enumerate(zip(self.floor.scans, self.floor.poses, self.names)):
            c = PALETTE[i % len(PALETTE)]
            x, y, link = curve(scan, pose)
            label = pg.TextItem(str(i + 1), color="#0b0f14", anchor=(0.5, 0.5), fill=pg.mkBrush(c))
            label.setPos(pose[0], pose[1])
            self.items += [pg.PlotCurveItem(x, y, connect=link, pen=pg.mkPen(c, width=2)),
                           pg.ScatterPlotItem(x, y, size=4, pen=None, brush=pg.mkBrush(c)), label]
            entry = QtWidgets.QListWidgetItem(f"{i + 1}: {name}")
            entry.setForeground(QtGui.QColor(c))
            self.list.addItem(entry)
        for it in self.items:
            self.plot.addItem(it)
        self.setWindowTitle("Grundriss" + (" (nicht gespeichert)" if self.dirty and self.names else ""))
        self.tick()

    def show_all(self):
        pts = [self.floor.points()[0]]
        if self.scan is not None:
            pts.append(transform(self.pose, self.scan.pts))
        pts = np.vstack(pts)
        if len(pts):
            lo, hi = pts.min(axis=0), pts.max(axis=0)
            self.plot.setRange(xRange=(lo[0], hi[0]), yRange=(lo[1], hi[1]), padding=0.06)

    def undo(self):
        name = self.names.pop()
        self.floor.remove_last()
        self.clear_ruler()
        self.changed()
        self.say(f"„{name}“ entfernt.")

    # ------------------------------------------------------------------ Messen
    def clear_ruler(self, *_):
        self.ruler = []
        self.draw_ruler()

    def clicked(self, ev):
        if not self.rule_chk.isChecked() or ev.button() != QtCore.Qt.LeftButton:
            return
        vb = self.plot.getViewBox()
        p = vb.mapSceneToView(ev.scenePos())
        self.add_ruler((p.x(), p.y()), 15 * vb.viewPixelSize()[0])

    def add_ruler(self, p, reach):
        """Messpunkt setzen. Liegt ein Wandpunkt in der Naehe, wird er genommen."""
        p = np.array(p, float)
        walls = self.floor.points()[0]
        if len(walls):
            d = np.hypot(*(walls - p).T)
            if d.min() <= reach:
                p = walls[d.argmin()]
        if len(self.ruler) >= 2:
            self.ruler = []
        self.ruler.append(p)
        self.draw_ruler()

    def draw_ruler(self):
        r = self.ruler
        self.ruler_line.setData([p[0] for p in r], [p[1] for p in r])
        if len(r) == 2:
            self.ruler_text.setText(f"{np.hypot(*(r[1] - r[0])) / 1000:.2f} m".replace(".", ","))
            self.ruler_text.setPos(*((r[0] + r[1]) / 2))
        elif r:
            self.ruler_text.setText("●")
            self.ruler_text.setPos(*r[0])
        else:
            self.ruler_text.setText("")
        self.ruler_text.setVisible(bool(r))

    # ------------------------------------------------------------------ Dateien
    def ask(self, title, text):
        return QtWidgets.QMessageBox.question(self, title, text) == QtWidgets.QMessageBox.Yes

    def may_drop(self):
        return not (self.dirty and self.names) or self.ask(
            "Grundriss", "Der aktuelle Grundriss ist nicht gespeichert. Trotzdem verwerfen?")

    def set_plan(self, floor, names, dirty):
        self.floor, self.names, self.dirty = floor, names, dirty
        self.clear_ruler()
        self.redraw()
        self.show_all()

    def new(self):
        if self.may_drop():
            self.set_plan(FloorMap(), [], False)
            self.drop_autosave()
            self.say("Neuer Grundriss. Der erste Standort legt den Nullpunkt fest.")

    def open(self):
        if not self.may_drop():
            return
        fn, _ = QtWidgets.QFileDialog.getOpenFileName(self, "Grundriss öffnen", "", "Grundriss (*.json)")
        if fn:
            self.load(fn)

    def load(self, fn):
        try:
            floor, names = fio.load_project(fn)
        except ValueError as e:
            self.say(str(e), STATE_COLOR["unsicher"])
            return False
        recovered = Path(fn) == AUTOSAVE
        self.set_plan(floor, names, recovered)
        if not recovered:
            self.drop_autosave()
        self.say(f"{len(names)} Standorte geladen.")
        return True

    def save(self):
        fn, _ = QtWidgets.QFileDialog.getSaveFileName(self, "Grundriss speichern", "grundriss.json", "Grundriss (*.json)")
        if not fn:
            return
        try:
            fio.save_project(fn, self.floor, self.names)
        except OSError as e:
            self.say(f"Speichern fehlgeschlagen: {e}", STATE_COLOR["unsicher"])
            return
        self.dirty = False
        self.drop_autosave()
        self.redraw()
        self.say(f"Gespeichert: {fn}")

    def export(self):
        fn, _ = QtWidgets.QFileDialog.getSaveFileName(self, "Als SVG exportieren", "grundriss.svg", "SVG (*.svg)")
        if not fn:
            return
        try:
            fio.write_svg(fn, self.floor, self.names)
        except OSError as e:
            self.say(f"Export fehlgeschlagen: {e}", STATE_COLOR["unsicher"])
            return
        self.say(f"Exportiert: {fn}")

    def offer_recovery(self):
        """Beim ersten Oeffnen: nicht gespeicherten Grundriss anbieten."""
        if not self.names and AUTOSAVE.exists():
            if self.ask("Grundriss", "Es gibt einen nicht gespeicherten Grundriss vom letzten Mal. Wiederherstellen?"):
                self.load(AUTOSAVE)
            else:
                self.drop_autosave()
