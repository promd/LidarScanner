# Software

![GUI mit Demo-Gerät](../docs/images/gui_laeuft.png)

## gui/ – Echtzeit-Radar (Python, PyQt5 + pyqtgraph)

```bash
cd software/gui
pip install -r requirements.txt
python lidar_gui.py            # Demo-Gerät (Standard)
python lidar_gui.py --serial   # echter Lidar über USB-UART
python lidar_gui.py --wlan     # echter Lidar über WLAN (lds007.local, oder Adresse anhängen)
```

Links oben wählst du **Demo-Gerät**, **Seriell (USB-UART)** oder **WLAN (TCP)**. Danach auf „Verbinden“ klicken.

| Datei | Inhalt |
|---|---|
| `lidar_gui.py` | Oberfläche |
| `lds_protocol.py` | Frame-Parser (eigenständig nutzbar, z. B. für eigene Skripte) |
| `demo_device.py` | Simulierter Lidar, liefert denselben Bytestrom wie die Hardware |

### Was angezeigt wird
- **Radar:** rotierender Scan-Strahl mit Nachleucht-Fächer, Punkte mit Glow, die je nach Alter ausblenden. Die Farbe zeigt wahlweise die Entfernung oder die Intensität. Ringe im Meter-Abstand, Winkelskala.
  - rotes ✕ am Rand = ungültiger Messpunkt (Bit 15)
  - oranger Kreis = schwaches Signal (Bit 14)
- **Kacheln:** Drehzahl aus dem Header (U/min), Scan-Frequenz gemessen (Hz), Drehzahl-Rohwert, Pakete/s, Punkte/s, Anteil gültiger Punkte, Zahl der ungültigen und schwachen Punkte, Prüfsummenfehler, Drehzahlfehler-Frames (0xFB), Sync-Pakete (5A A5), Datenrate
- **Drehzahlverlauf:** Header-RPM und gemessene RPM im Vergleich. Liegen beide Kurven übereinander, stimmt der Teiler 64.
- **Profil:** Distanz (Linie) und Intensität (Balken) über dem Winkel
- **Letzter Frame dekodiert:** jedes Feld mit Byte-Position, Rohwert und Bedeutung
- **Rohdaten (Hex):** der empfangene Bytestrom, zum Entschlüsseln, falls der LDS-007 anders sendet
- **Strahl:** Haken blendet den Scan-Strahl aus, der Schieber stellt die Dauer einer Strahl-Umdrehung ein (1 bis 10 s, Standard 4 s). Das betrifft nur die Anzeige, der Lidar dreht weiter mit ca. 5,5 U/s.
- **Mittelung** (unten rechts): Distanz pro Winkel über 3, 5, 10 oder 20 Umdrehungen, ab Werk aus. Ausreißer werden verworfen (Median, dann Mittelwert der Werte in seiner Nähe). Das verringert die Streuung, aber keinen festen Messfehler. Der Lidar muss dabei stillstehen, Bewegungen erscheinen verzögert (10 Umdrehungen dauern gut 2 s).
- **Kalibrierung** (unten rechts): bestimmt den festen Messfehler deines Lidars an einer Wand und rechnet ihn heraus. Die Werte stehen in `LidarScanner/kalibrierung.json` im Benutzerordner, siehe [KALIBRIERUNG.md](../KALIBRIERUNG.md).
- **Grundriss** (unten rechts): setzt Scans von mehreren Standorten zusammen und erkennt dabei selbst, wo der Lidar steht. Mit Projektdatei, Streckenmessung und SVG-Export, siehe [GRUNDRISS.md](../GRUNDRISS.md).
- Prüfsumme abschaltbar, „Einfrieren“, Scan als CSV speichern (inkl. Flags). Mit Mittelung enthält die Spalte `streuung_mm` die Standardabweichung je Winkel und `messwerte` die Zahl der gültigen Werte. Eine große Streuung deutet auf Kanten, Ausreißer oder Bewegung hin. `distanz_roh_mm` ist die Distanz ohne Kalibrierung, `kalibriert` ist 1, wenn `distanz_mm` korrigiert wurde.

### Das Demo-Gerät simuliert
Einen Raum (5 × 3,6 m) mit Säule, dunklem Schrank (schwaches Signal), einer Glasfront (ungültige Punkte) und einer Person, die im Kreis läuft. Dazu den Hochlauf mit Sync-Paketen und Drehzahlfehlern, eine schwankende Drehzahl um 330 U/min, die Intensität fällt mit der Entfernung, und etwa 0,5 % der Frames haben Prüfsummenfehler.

## Datenformat und Rohdaten

Quelle: LDS-006-Reverse-Engineering. **Für den LDS-007 nicht verifiziert.**

| Byte | Feld | Inhalt | Status |
|---|---|---|---|
| 0 | Start | `0xFA` | belegt (LDS-006) |
| 1 | Index | `0xA0..0xF9`, Winkel = (Index − 0xA0) · 4° | belegt (LDS-006) |
| 1 | Drehzahlfehler | `0xFB` statt Index | belegt (LDS-006) |
| 2–3 | Drehzahl | Low/High, normal ≈ 21500 | belegt (LDS-006) |
| | → U/min | Rohwert / 64 (≈ 336 U/min ≈ 5,6 Hz) | **vermutet** (wie Neato XV11) |
| 4–19 | 4 Messpunkte | je Distanz Low/High (mm) + Intensität Low/High | belegt (LDS-006), Einheit der Intensität unbekannt |
| | Bit 15 Distanz | ungültige Messung | **vermutet** (wie Neato XV11) |
| | Bit 14 Distanz | Signal schwach | **vermutet** (wie Neato XV11) |
| 20–21 | Prüfsumme | 16-Bit-Summe von Byte 0..19 | belegt (LDS-006) |
| – | Sync | `5A A5 xx xx` beim Anlaufen | belegt (LDS-006) |

Abgeleitete Werte in der GUI: Scan-Frequenz (aus den Umläufen des Index), Pakete/s, Punkte/s, Datenrate, Anteil gültiger Punkte.

**So prüfst du am echten LDS-007, ob das Format passt:** Prüfsummenfehler sollten nahe 0 sein, die beiden Kurven im Drehzahlverlauf sollten übereinanderliegen, und die Punkte sollten einen geschlossenen Raum ergeben. Wenn nicht, zeigt die Hex-Ansicht, was tatsächlich ankommt.

## firmware/ – ESP32-Brücke
Der ESP32 reicht den Lidar-Bytestrom über USB oder WLAN an die GUI durch und meldet sich als `LDS007`. Details: [firmware/README.md](firmware/README.md).
