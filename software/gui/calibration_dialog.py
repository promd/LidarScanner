"""Fenster zum Kalibrieren der Distanzwerte (Rechenteil: calibration.py)."""

import time

import numpy as np
from PyQt5 import QtCore, QtGui, QtWidgets

import calibration as cal

REVS = 20           # so viele Umdrehungen werden je Messpunkt gemittelt
TIMEOUT_S = 15.0


def mm(v, sign=False):
    return (f"{v:+.1f}" if sign else f"{v:.1f}").replace(".", ",")


class CalibrationDialog(QtWidgets.QDialog):
    """main ist das Hauptfenster: liefert Rohdaten (avg) und uebernimmt die Kalibrierung."""

    def __init__(self, main):
        super().__init__(main)
        self.main = main
        self.setWindowTitle("Lidar kalibrieren")
        self.points = []
        self.measuring = 0.0        # Startzeit der laufenden Messung, 0 = keine

        intro = QtWidgets.QLabel(
            "Lidar vor eine helle, matte Wand stellen, den Abstand ab der <b>Drehachse</b> messen, "
            "eintragen und <b>Messen</b> klicken. Dann den Lidar versetzen und wiederholen, "
            "am besten bei 0,5 m, 1 m, 2 m und 3 m. Ausführlich: KALIBRIERUNG.md")
        intro.setWordWrap(True)

        self.true_box = QtWidgets.QSpinBox()
        self.true_box.setRange(150, 8000)
        self.true_box.setValue(500)
        self.true_box.setSuffix(" mm")
        self.true_box.setToolTip("Mit dem Maßband gemessener Abstand Drehachse – Wand")
        self.dir_box = QtWidgets.QSpinBox()
        self.dir_box.setRange(0, 359)
        self.dir_box.setWrapping(True)
        self.dir_box.setSuffix(" °")
        self.dir_box.setToolTip("Winkel, unter dem die Wand im Radarbild liegt")
        self.find_btn = QtWidgets.QPushButton("Wand suchen")
        self.find_btn.setToolTip("Richtung der Wand suchen, die zum eingetragenen Abstand passt")
        self.meas_btn = QtWidgets.QPushButton("Messen")
        self.meas_btn.setObjectName("primary")
        row = QtWidgets.QHBoxLayout()
        for w in (QtWidgets.QLabel("Wahrer Abstand"), self.true_box, QtWidgets.QLabel("Richtung"),
                  self.dir_box, self.find_btn, self.meas_btn):
            row.addWidget(w)
        row.addStretch()

        self.live = QtWidgets.QLabel()
        self.live.setWordWrap(True)
        self.msg = QtWidgets.QLabel()
        self.msg.setWordWrap(True)

        self.table = QtWidgets.QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["Wahr (mm)", "Gemessen (mm)", "Fehler vorher (mm)", "Fehler nachher (mm)"])
        self.table.horizontalHeader().setSectionResizeMode(QtWidgets.QHeaderView.Stretch)
        self.table.verticalHeader().hide()
        self.table.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.table.setMinimumHeight(170)
        self.result = QtWidgets.QLabel()
        self.result.setWordWrap(True)

        self.del_btn = QtWidgets.QPushButton("Zeile löschen")
        self.save_btn = QtWidgets.QPushButton("Speichern")
        self.reset_btn = QtWidgets.QPushButton("Zurücksetzen")
        self.reset_btn.setToolTip("Korrektur abschalten (Datei bleibt als kalibrierung.alt.json erhalten)")
        dir_btn = QtWidgets.QPushButton("Ordner öffnen")
        dir_btn.setToolTip(str(cal.CAL_FILE))
        close_btn = QtWidgets.QPushButton("Schließen")
        low = QtWidgets.QHBoxLayout()
        for w in (self.del_btn, self.save_btn, self.reset_btn, dir_btn):
            low.addWidget(w)
        low.addStretch()
        low.addWidget(close_btn)
        for b in self.findChildren(QtWidgets.QPushButton):
            b.setAutoDefault(False)     # Enter im Zahlenfeld soll nichts ausloesen

        lay = QtWidgets.QVBoxLayout(self)
        for part in (intro, row, self.live, self.msg, self.table, self.result, low):
            (lay.addLayout if isinstance(part, QtWidgets.QLayout) else lay.addWidget)(part)
        self.resize(720, 460)

        self.find_btn.clicked.connect(self.find_wall)
        self.meas_btn.clicked.connect(self.start_measure)
        self.del_btn.clicked.connect(self.delete_row)
        self.save_btn.clicked.connect(self.save)
        self.reset_btn.clicked.connect(self.reset)
        dir_btn.clicked.connect(self.open_folder)
        close_btn.clicked.connect(self.close)
        self.timer = QtCore.QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.refresh()

    # ------------------------------------------------------------------
    def showEvent(self, ev):
        super().showEvent(ev)
        self.timer.start(250)
        self.tick()

    def hideEvent(self, ev):
        super().hideEvent(ev)
        self.timer.stop()
        self.measuring = 0.0
        self.main.radar.mark([], [])

    def raw(self):
        return self.main.avg.result(REVS)[0]

    def say(self, text, color=None):
        self.msg.setText(text)
        self.msg.setStyleSheet(f"color: {color};" if color else "")

    def tick(self):
        ready = self.main._live() and not self.main.pause.isChecked()
        for w in (self.find_btn, self.meas_btn):
            w.setEnabled(ready and not self.measuring)
        for w in (self.true_box, self.dir_box):
            w.setEnabled(not self.measuring)
        if not ready:
            if self.measuring:
                self.measuring = 0.0
                self.say("Messung abgebrochen: Es kommen keine Daten mehr.", "#ff5c6c")
            self.live.setText("Bitte zuerst verbinden, ▶ Start klicken und „Einfrieren“ ausschalten.")
            self.main.radar.mark([], [])
            return
        raw, angle = self.raw(), self.dir_box.value()
        wall = cal.fit_wall(raw, angle)
        self.show_live(wall, angle)
        if self.measuring:
            self.check_measure(wall, angle)

    def show_live(self, wall, angle):
        if wall is None:
            self.live.setText(f"Richtung {angle}°: zu wenige gültige Punkte.")
            self.main.radar.mark([], [])
            return
        c = self.main.active_cal()
        text = f"Richtung {angle}°: Wand bei {mm(wall.dist)} mm"
        if c.active:
            text += f", mit der gespeicherten Korrektur {mm(c.apply(wall.dist))} mm"
        text += f". Unebenheit {mm(wall.rms)} mm."
        self.live.setText(text)
        r = np.radians(wall.angles)
        d = self.main.dist[wall.angles]
        self.main.radar.mark(d * np.cos(r), d * np.sin(r))

    def find_wall(self):
        angle = cal.find_wall(self.raw(), self.true_box.value())
        if angle is None:
            self.say("Keine ebene Wand in diesem Abstand gefunden. Abstand prüfen oder Richtung von Hand einstellen.", "#ffb347")
            return
        self.dir_box.setValue(angle)
        self.say(f"Wand bei {angle}° gefunden. Im Radarbild ist sie weiß markiert, bitte kurz prüfen.")

    # ------------------------------------------------------------------
    def start_measure(self):
        self.main.avg.clear()       # nur Werte ab jetzt, der Lidar wurde evtl. gerade versetzt
        self.measuring = time.time()
        self.tick()

    def check_measure(self, wall, angle):
        around = np.arange(angle - cal.WALL_HALF_DEG, angle + cal.WALL_HALF_DEG + 1) % 360
        seen = int(np.median(self.main.avg.seen[around]))
        if seen < REVS:
            if time.time() - self.measuring > TIMEOUT_S:
                self.measuring = 0.0
                self.say("Messung abgebrochen: Es kommen zu wenige Daten.", "#ff5c6c")
            else:
                self.say(f"Messe … {seen} von {REVS} Umdrehungen. Bitte nicht bewegen.")
            return
        self.measuring = 0.0
        for w in (self.find_btn, self.meas_btn, self.true_box, self.dir_box):
            w.setEnabled(True)
        true = self.true_box.value()
        problem = None
        if wall is None:
            problem = "Zu wenige gültige Punkte. Ist die Wand hell und matt, und stimmt die Richtung?"
        elif not wall.flat:
            problem = f"Die Fläche ist nicht eben genug ({mm(wall.rms)} mm). Steht etwas vor der Wand?"
        elif abs(cal.tilt(wall, angle)) > cal.WALL_HALF_DEG:
            problem = "Die Wand steht zu schräg zur gewählten Richtung. „Wand suchen“ klicken oder den Lidar drehen."
        elif not cal.plausible(wall.dist, true):
            problem = f"Gemessen {mm(wall.dist)} mm, eingetragen {true} mm. Das passt nicht zusammen, bitte Abstand und Richtung prüfen."
        if problem:
            self.say("Nicht übernommen: " + problem, "#ff5c6c")
            return
        self.points.append((float(true), wall.dist))
        self.points.sort()
        self.say(f"Übernommen: {true} mm wahr, {mm(wall.dist)} mm gemessen. "
                 "Lidar versetzen und den nächsten Abstand eintragen.", "#28e0b0")
        self.refresh()

    def delete_row(self):
        for r in sorted({i.row() for i in self.table.selectedIndexes()}, reverse=True):
            del self.points[r]
        self.refresh()

    # ------------------------------------------------------------------
    def refresh(self):
        c = cal.fit(self.points)
        self.table.setRowCount(len(self.points))
        after = []
        for r, (t, m) in enumerate(self.points):
            after.append(c.apply(m) - t)
            for k, text in enumerate((mm(t), mm(m), mm(m - t, True), mm(after[-1], True))):
                it = QtWidgets.QTableWidgetItem(text)
                it.setTextAlignment(QtCore.Qt.AlignCenter)
                self.table.setItem(r, k, it)
        error = None
        try:
            c.check()
        except ValueError as e:
            error = str(e)
        demo = self.main.is_demo()
        if not self.points:
            now = self.main.cal
            text = "Noch keine Messpunkte. "
            text += (f"Gespeichert vom {now.day or '?'}: Versatz {mm(now.offset, True)} mm, Faktor {now.factor:.4f}."
                     if now.active else "Zurzeit ist keine Korrektur gespeichert.")
        else:
            before = max(abs(m - t) for t, m in self.points)
            text = f"Ergebnis: Versatz {mm(c.offset, True)} mm, Faktor {c.factor:.4f}. "
            if c.factor == 1.0:
                text += (f"Nur der Versatz wurde berechnet. Für den Faktor braucht es mindestens {cal.MIN_POINTS} "
                         f"Messpunkte, die zusammen über {cal.MIN_SPAN_MM} mm auseinander liegen. ")
            if len(self.points) > 1:
                text += f"Größter Fehler vorher {mm(before)} mm, nachher {mm(max(map(abs, after)))} mm."
            if error:
                text += f"<br>Speichern nicht möglich: {error}. Bitte die Messpunkte prüfen."
            elif demo:
                text += "<br>Im Demo-Modus wird nichts gespeichert."
        self.result.setText(text)
        self.save_btn.setEnabled(bool(self.points) and not error and not demo)
        self.del_btn.setEnabled(bool(self.points))
        self.reset_btn.setEnabled(cal.CAL_FILE.exists())

    def save(self):
        c = cal.fit(self.points)
        try:
            cal.save(c)
        except (OSError, ValueError) as e:
            self.say(f"Speichern fehlgeschlagen: {e}", "#ff5c6c")
            return
        self.main.set_calibration(c)
        self.say("Gespeichert und aktiv. Zur Kontrolle einen anderen Abstand einstellen "
                 "und oben den korrigierten Wert ablesen.", "#28e0b0")
        self.refresh()

    def reset(self):
        if QtWidgets.QMessageBox.question(
                self, "Zurücksetzen", "Korrektur abschalten?\n\nDie Werte bleiben in kalibrierung.alt.json erhalten."
        ) != QtWidgets.QMessageBox.Yes:
            return
        try:
            cal.reset()
        except OSError as e:
            self.say(f"Zurücksetzen fehlgeschlagen: {e}", "#ff5c6c")
            return
        self.main.set_calibration(cal.Calibration())
        self.say("Zurückgesetzt. Die Werte werden nicht mehr korrigiert.")
        self.refresh()

    def open_folder(self):
        folder = cal.CAL_FILE.parent
        try:
            folder.mkdir(parents=True, exist_ok=True)
        except OSError as e:
            self.say(f"Ordner nicht verfügbar: {e}", "#ff5c6c")
            return
        QtGui.QDesktopServices.openUrl(QtCore.QUrl.fromLocalFile(str(folder)))
