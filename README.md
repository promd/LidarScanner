<p align="center">
  <img src="docs/images/banner.png" alt="LidarScanner – ein Saugroboter-Lidar sieht deinen Raum, live auf dem PC" width="100%">
</p>

<p align="center">
  <a href="https://github.com/wikischwemler-ops/LidarScanner/releases/latest"><img src="https://img.shields.io/github/v/release/wikischwemler-ops/LidarScanner?label=Download&color=28e0b0&style=for-the-badge" alt="Download"></a>
  <img src="https://img.shields.io/badge/Windows-EXE_ohne_Python-0b1016?style=for-the-badge&logo=windows&logoColor=28e0b0" alt="Windows">
  <img src="https://img.shields.io/badge/ESP32-Firmware-0b1016?style=for-the-badge&logo=espressif&logoColor=ff6a4a" alt="ESP32">
  <img src="https://img.shields.io/badge/Python-PyQt5_·_pyqtgraph-0b1016?style=for-the-badge&logo=python&logoColor=ffcc60" alt="Python">
  <a href="LICENSE"><img src="https://img.shields.io/badge/Lizenz-MIT-0b1016?style=for-the-badge&labelColor=28e0b0&color=0b1016" alt="Lizenz MIT"></a>
</p>

<p align="center"><b>Aus einem ausgedienten Saugroboter wird ein 360°-Laserscanner.</b><br>
Der LDS-007 dreht sich gut 4-mal pro Sekunde, misst rund 1000 Punkte pro Sekunde – und dein Zimmer erscheint als leuchtendes Radar auf dem Bildschirm.</p>

<p align="center">
  <img src="docs/images/echt_radar.gif" alt="Echte Messung: der LDS-007 scannt ein Zimmer" width="560"><br>
  <sub><b>Echte Messung, keine Simulation:</b> der LDS-007 am ESP32 tastet ein Zimmer ab – Möbel, Wände, Tischbeine. Rote ✕ am Rand: dort kommt kein Echo zurück.</sub>
</p>

---

## 📡 Live am echten Sensor

<p align="center">
  <img src="docs/images/echt_gui.gif" alt="Die ganze Oberfläche mit echtem Lidar" width="100%"><br>
  <sub>Mitschnitt mit echter Hardware: ~4,9 Umdrehungen pro Sekunde, rund 1800 Punkte pro Sekunde, Drehzahlverlauf und Hex-Datenstrom laufen live mit.</sub>
</p>

## ✨ Was du siehst

<p align="center">
  <img src="docs/images/gui_animation.gif" alt="Die ganze Oberfläche in Bewegung" width="100%"><br>
  <sub>Eingebautes Demo-Gerät (<code>--demo</code>): simulierter Raum mit Säule, Glasfront, Schrank und einer Person, die im Kreis läuft.</sub>
</p>

| | |
|---|---|
| 🟢 **Echtzeit-Radar** | Scan-Strahl mit Nachleucht-Fächer, jeder Messpunkt glüht auf und verblasst mit dem Alter |
| 🎨 **Zwei Farbmodi** | nach Entfernung (nah = warm, fern = grün) oder nach Signalstärke |
| ❌ **Ehrliche Daten** | rotes ✕ = ungültig (z. B. Glas), oranger Ring = schwaches Signal (z. B. dunkler Schrank) |
| 📈 **12 Live-Kennzahlen** | Drehzahl, Scan-Frequenz, Punkte/s, Gültigkeit, Prüfsummenfehler, Datenrate … |
| 🔬 **Bis aufs Byte** | jeder 22-Byte-Frame dekodiert, dazu der rohe Hex-Strom |
| ▶ **Ein Klick** | „LDS007 suchen“ findet den richtigen COM-Port, ▶ Start / ■ Stop steuern den Motor |
| ⬆ **Updates** | meldet neue Versionen auf GitHub und installiert sie auf Wunsch |
| 💾 **Export** | Scan als CSV mit Winkel, Distanz, Intensität, Flags und Streuung (bei Mittelung) |
| 🧪 **Demo ohne Hardware** | `LidarScanner.exe --demo` simuliert einen Raum mit Säule, Glasfront, Schrank und einer laufenden Person |

<table>
  <tr>
    <td width="50%"><img src="docs/images/radar.png" alt="Farbe nach Entfernung"><p align="center"><sub>Farbe nach <b>Entfernung</b></sub></p></td>
    <td width="50%"><img src="docs/images/radar_intensitaet.png" alt="Farbe nach Intensität"><p align="center"><sub>Farbe nach <b>Signalstärke</b></sub></p></td>
  </tr>
</table>

## 🧭 So funktioniert's

<p align="center"><img src="docs/images/systembild.png" alt="Systembild" width="100%"></p>

```mermaid
sequenceDiagram
    participant G as LidarScanner.exe
    participant E as ESP32 „LDS007“
    participant L as LDS-007
    G->>E: #35;ID?
    E-->>G: #35;ID:LDS007 (richtiger COM-Port gefunden)
    G->>E: startlds$
    E->>L: startlds$
    Note over L: Motor läuft hoch (ca. 2 s)
    loop ca. 270 Frames pro Sekunde
        L-->>E: 0xFA, Index, Drehzahl, 4 x (Distanz, Intensität), Prüfsumme
        E-->>G: 1:1 durchgereicht
    end
    G->>E: stoplds$
    E->>L: stoplds$
```

Jeder Frame trägt **4 Messpunkte über 4°** – 90 Frames ergeben eine volle Umdrehung.

## 🔌 Beschaltung

<p align="center"><img src="docs/images/beschaltung_esp32.png" alt="Beschaltung ESP32-Trägerboard und LDS-007" width="100%"></p>

| Lidar-Kabel | Funktion | ESP32-Trägerboard |
|---|---|---|
| 🔴 rot | VCC 5 V | V-Pin (Jumper auf 5 V) |
| 🔵 blau | GND | GND |
| 🟡 gelb | TX (Daten raus) | GPIO16 (RX2) |
| 🟢 grün | RX (Befehle rein) | GPIO17 (TX2) |

Versorgung extern über USB-C 5 V oder die DC-Buchse (ESP32 + Lidar ≈ 0,5 A) – am PC-USB allein dreht der Motor kurz an und bleibt stehen.

## 🚀 Loslegen in 60 Sekunden

1. **[LidarScanner-Setup herunterladen](https://github.com/wikischwemler-ops/LidarScanner/releases/latest)** und installieren – ohne Python, ohne Administratorrechte. Der Installer zeigt in einer kleinen Animation, wie es geht. Ohne Installation: die portable EXE aus demselben Release.
2. Firmware [`esp32_lidar_bridge.ino`](software/firmware/esp32_lidar_bridge/esp32_lidar_bridge.ino) mit der Arduino-IDE auf den ESP32 laden (Board „ESP32 Dev Module“).
3. Lidar wie oben anschließen, Trägerboard extern versorgen, ESP32 per USB an den PC.
4. EXE starten → **LDS007 suchen** → **Verbinden** → **▶ Start**. Nach 1–2 s erscheint dein Raum.

Keine Hardware zur Hand? Startmenü → **LidarScanner Demo** (oder `LidarScanner.exe --demo`).

Neue Versionen meldet LidarScanner selbst: unten rechts erscheint **⬆ Update installieren**, ein Klick lädt den neuen Installer und startet ihn.

Alle Bilder auf einer Seite: **LidarScanner_Uebersicht.html** im [Release](https://github.com/wikischwemler-ops/LidarScanner/releases/latest) · Kurzanleitung: [ANLEITUNG.md](ANLEITUNG.md) · Genauer messen: [KALIBRIERUNG.md](KALIBRIERUNG.md) · Grundriss aufnehmen: [GRUNDRISS.md](GRUNDRISS.md)

## 🛠️ Selbst bauen

Mechanik: [Konzept für einen 3D-Druck-Träger](hardware/mechanik/konzept_traeger.html) – STL folgt nach Maßaufnahme.

<details>
<summary><b>Aus dem Quelltext starten</b></summary>

```bash
cd software/gui
pip install -r requirements.txt
python lidar_gui.py            # Demo-Gerät
python lidar_gui.py --serial   # echter Lidar
```

Installer und portable EXE bauen: `tools\build_installer.ps1` (braucht Inno Setup 6) · Screenshots und Animationen neu aufnehmen: `python packaging/capture_media.py` · Diagramme: `python packaging/svg_to_png.py`
</details>

<details>
<summary><b>Datenformat (22-Byte-Frame)</b></summary>

| Byte | Inhalt |
|---|---|
| 0 | Start `0xFA` |
| 1 | Index `0xA0..0xF9` → Winkel = (Index − 0xA0) · 4° |
| 2–3 | Drehzahl-Rohwert, ÷ 112,7 = U/min (am LDS-007 gemessen) |
| 4–19 | 4 × Distanz (mm, Bit 15 ungültig, Bit 14 schwach) + Intensität |
| 20–21 | 16-Bit-Prüfsumme |

Mehr in [software/README.md](software/README.md) und der [Recherche](docs/recherche.md).
</details>

<details>
<summary><b>Projektstruktur</b></summary>

```
hardware/   Beschaltung, Schaltplan (SVG/PNG), Mechanik (Konzept 3D-Druck-Träger)
software/
  gui/      Python-GUI (Radar, Drehzahl, Rohdaten), Parser, Demo-Gerät
  firmware/ ESP32-Brücke „LDS007“ (Arduino)
packaging/  Installer (Inno Setup), Grafiken, Screenshots/Animationen und Diagramme erzeugen
tools/      Build-Skript, Git-Hook-Einrichtung
docs/       Übersicht (HTML), Systembild, Banner, Recherche, Bilder, Mitschnitte
```
</details>

## Lizenz

[MIT](LICENSE) – Code, Firmware, Zeichnungen und 3D-Modelle dürfen frei genutzt, verändert und nachgebaut werden, solange der Lizenzhinweis erhalten bleibt.

## Branch-Namen

Neue Branches nur zweistufig `<präfix>/<name>`, klein geschrieben, z. B. `feat/radar-zoom` oder `fix/stop-knopf`. Geprüft vom lokalen Hook `.githooks/pre-push`; einrichten mit `tools\git_hooks_einrichten.bat` (setzt `git config core.hooksPath .githooks`).
