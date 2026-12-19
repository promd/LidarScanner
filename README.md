# LidarScanner

Den Laser-Distanzsensor **LDS-007** aus einem Ecovacs-Deebot-Saugroboter über ein ESP32-Trägerboard am PC betreiben und die 360°-Punktwolke in Echtzeit als Radar anzeigen.

![Radar im Betrieb](docs/images/radar_animation.gif)

*Radar im Betrieb (Demo-Gerät): Scan-Strahl mit Nachleucht-Fächer, Punkte blenden mit dem Alter aus.*

## Download

Die fertige Windows-Datei **LidarScanner.exe** (ohne Python lauffähig) liegt unter [Releases](../../releases). Doppelklick genügt; `LidarScanner.exe --demo` startet ohne Hardware.

Übersicht mit allen Bildern für den Browser: [docs/uebersicht.html](docs/uebersicht.html) (im Release als eigenständige Datei `LidarScanner_Uebersicht.html`).

## Oberfläche

![GUI läuft](docs/images/gui_laeuft.png)

*Lidar läuft: Radar, Kennzahlen, Drehzahlverlauf, Profil, dekodierter Frame und Hex-Rohdaten.*

![GUI gestoppt](docs/images/gui_gestoppt.png)

*Nach ■ Stop: Strahl aus, die Punkte verblassen.*

## Systembild

![Systembild](docs/images/systembild.png)

## Beschaltung

![Beschaltung ESP32 und LDS-007](docs/images/beschaltung_esp32.png)

| Lidar-Kabel | Funktion | ESP32-Trägerboard |
|---|---|---|
| rot | VCC 5 V | V-Pin (Jumper auf 5 V) |
| blau | GND | GND |
| gelb | TX (Daten raus) | GPIO16 (RX2) |
| grün | RX (Befehle rein) | GPIO17 (TX2) |

Versorgung extern über USB-C 5 V oder die DC-Buchse des Trägerboards (ESP32 + Lidar ≈ 0,5 A). Die ältere Variante mit USB-UART-Wandler steht in [hardware/README.md](hardware/README.md).

## Bedienung

Kurzanleitung Starten/Stoppen: [ANLEITUNG.md](ANLEITUNG.md)

1. Trägerboard extern versorgen, ESP32 per USB an den PC.
2. `LidarScanner.exe` starten → **LDS007 suchen** → **Verbinden**.
3. **▶ Start**: Motor läuft an, nach 1–2 s erscheinen die Punkte. **■ Stop** hält ihn an.

## Struktur

```
hardware/   Beschaltung, Schaltplan (SVG/PNG), Mechanik (3D-Druck-Träger, STL)
software/
  gui/      Python-GUI (Radar, Drehzahl, Rohdaten), Parser, Demo-Gerät
  firmware/ ESP32-Brücke „LDS007“ (Arduino)
packaging/  EXE bauen, Symbol, Screenshots/Animation und Diagramme erzeugen
docs/       Übersicht (HTML), Systembild, Recherche, Bilder, Mitschnitte
```

## Aus dem Quelltext starten

```bash
cd software/gui
pip install -r requirements.txt
python lidar_gui.py            # Demo-Gerät
python lidar_gui.py --serial   # echter Lidar
```

EXE neu bauen: `packaging\build_exe.bat`. Screenshots und Animation neu aufnehmen: `python packaging/capture_media.py`, Diagramme: `python packaging/svg_to_png.py`.

Details: [hardware/README.md](hardware/README.md), [software/README.md](software/README.md), [software/firmware/README.md](software/firmware/README.md), [docs/recherche.md](docs/recherche.md).

## Branch-Namen

Neue Branches nur zweistufig `<präfix>/<name>`, klein geschrieben, z. B. `feat/radar-zoom` oder `fix/stop-knopf`. Geprüft vom lokalen Hook `.githooks/pre-push`; einrichten mit `tools\git_hooks_einrichten.bat` (setzt `git config core.hooksPath .githooks`).
