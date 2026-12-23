# LidarScanner – Starten und Stoppen

## Aufbau prüfen
1. Lidar LDS-007 am ESP32-Trägerboard: rot → 5V (V-Pin, Jumper auf 5V), blau → GND, gelb → GPIO16, grün → GPIO17.
2. Trägerboard extern versorgen (am besten 5 V über USB-C, sonst DC-Buchse).
3. ESP32 per USB mit dem PC verbinden (Datenkabel). Er meldet sich als **LDS007** (zuletzt COM14).

## Starten
1. Doppelklick auf **`start_lidar_gui.bat`** im Ordner LidarScanner
   (oder im Terminal: `cd software\gui` und `python lidar_gui.py --serial`).
2. In der GUI auf **„LDS007 suchen“** klicken. Der richtige COM-Port wird ausgewählt.
3. **„Verbinden“** klicken.
4. Den grünen Knopf **„▶ Start“** klicken. Der Motor läuft an, nach etwa 1–2 s erscheinen die Punkte.

## Über WLAN statt USB
1. WLAN einmalig einrichten: BOOT-Taste am ESP32 3 s halten, dann mit dem WLAN **LDS007-Setup** (Passwort `lds007setup`) verbinden und auf `http://192.168.4.1` das eigene 2,4-GHz-Netz eintragen.
2. GUI mit `start_lidar_gui.bat wlan` starten oder links oben **WLAN (TCP)** wählen. Die Adresse ist `lds007.local`; klappt der Name nicht, die IP-Adresse eintragen (steht im Router).
3. **„Verbinden“** und **„▶ Start“** klicken.

## Stoppen
1. Den roten Knopf **„■ Stop“** klicken. Der Motor hält an.
2. **„Trennen“** klicken. (Läuft der Lidar noch, hält „Trennen“ oder Fenster-Schließen ihn automatisch an.)
3. Fenster schließen. Danach kann die externe Versorgung ab.

## Genauer messen
Unten rechts lässt sich die **Mittelung** einschalten (ruhigeres Bild) und die **Kalibrierung** öffnen (festen Messfehler herausrechnen). Schritt für Schritt: [KALIBRIERUNG.md](KALIBRIERUNG.md).

## Grundriss aufnehmen
Unten rechts auf **Grundriss** klicken, den Lidar nacheinander an mehreren Stellen aufstellen und jeweils **Standort aufnehmen** klicken. Schritt für Schritt: [GRUNDRISS.md](GRUNDRISS.md).

## Ohne Hardware (Demo)
`start_lidar_gui.bat demo` oder `python lidar_gui.py`: Die GUI zeigt einen simulierten Raum.

## Wenn etwas nicht geht
| Problem | Lösung |
|---|---|
| „Kein LDS007 gefunden“ | USB-Kabel prüfen (Datenkabel, direkt am Laptop, nicht am Dock). Anderes Programm (Arduino-IDE, Terminal) auf dem Port schließen. |
| Motor dreht kurz und bleibt stehen | Versorgung zu schwach: externes 5-V-Netzteil verwenden. |
| Keine Punkte, aber Bytes kommen | Nochmal „▶ Start“ klicken. Baudrate 115200, 8N1. |
| WLAN: „Nicht erreichbar“ | PC und ESP32 im selben Netz? IP-Adresse statt `lds007.local` probieren. Kein Gast-WLAN verwenden. |
| Port belegt | GUI zuerst „Trennen“, dann neu verbinden. |

Steuerbefehle an den ESP32 (im Feld „Befehl“ eingeben, „Senden“): `#ID?`, `#INFO?`, `#FWD=0`/`#FWD=1`, `#HELP`.

## Das Kommando-Feld
Rechts neben Start/Stop steht ein freies Textfeld mit „Senden“. Das brauchst du normal nicht.
Es ist für Prüfbefehle an den ESP32, z. B. `#ID?` (antwortet `#ID:LDS007`), `#INFO?` oder `#PING`.
Start und Stop schicken intern `startlds$` und `stoplds$`. Das `$` ist nur das Endezeichen dieser Lidar-Befehle.

## Standalone-Programm (ohne Python)

- Installer `LidarScanner-Setup-<Version>.exe` aus dem GitHub-Release: installiert ohne Administratorrechte, legt Startmenü- und auf Wunsch Desktop-Verknüpfung an. Deinstallieren über Windows-Einstellungen → Apps.
- Ohne Installation: `LidarScanner-<Version>-portable.exe` – Doppelklick genügt, startet direkt im Hardware-Modus.
- Updates: Gibt es eine neue Version, erscheint unten rechts **⬆ Update installieren**.
- Demo ohne Hardware: `LidarScanner.exe --demo`
- Neu bauen nach Code-Änderungen: `packaging\build_exe.bat` (Installer und portable EXE unter `artifacts\`)
