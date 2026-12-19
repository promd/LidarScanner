# LidarScanner – Lidar LDS-007

Ziel: Den rotierenden Laser-Distanzsensor (LDS) LDS-007 aus einem Ecovacs-Deebot-Saugroboter ausbauen, eigenständig betreiben und die Messdaten (Winkel + Distanz) mit einem ESP32 oder Raspberry Pi auslesen.

Stand der Recherche: 14.12.2026. Legende: **[belegt]** = aus einer Quelle, **[vermutet]** = Schluss aus verwandtem Modell, **[prüfen]** = muss am eigenen Gerät gemessen werden.

---

## 1. Welcher Sensor ist es?

| Punkt | Ergebnis | Status |
|---|---|---|
| Sensorbezeichnung | **LDS-007** (Ersatzteil-Listings: „LDS-007 für DX55 / DX93 / DX96 / T5 / N5 / N8“) | [belegt durch Händlerangaben, nicht durch Ecovacs] |
| Ecovacs-Teilenummer | 10002650 („Lasereinheit“, eBay) | [belegt durch Händlerangabe] |
| Öffentliche Doku zum LDS-007 | **Keine gefunden.** Kein Datenblatt, kein Reverse-Engineering-Projekt speziell zum LDS-007. | [belegt: Suche ohne Treffer] |
| Nächster Verwandter | **LDS-006** (ebenfalls Ecovacs Deebot), gut dokumentiert durch Hobby-Projekte | [belegt] |
| Ähnlichkeit LDS-007 ↔ LDS-006 | Gleicher Hersteller, gleiche Namensreihe, vermutlich gleiches Grundprotokoll | **[vermutet]** |

**Fazit:** Ausbauen und ansteuern ist sehr wahrscheinlich machbar. Das Protokoll des LDS-007 ist aber nicht offen dokumentiert. Plan: zuerst Pins messen, dann den Datenstrom mitschneiden und mit dem bekannten LDS-006-Format vergleichen.

---

## 2. Bekanntes vom LDS-006 (Referenz)

Alles in diesem Abschnitt gilt für den **LDS-006** und ist von Hobbyisten per Mitschnitt ermittelt, nicht offiziell.

### Pinbelegung / Spannungen (LDS-006)
| Leitung | Farbe (je nach Quelle) | Funktion |
|---|---|---|
| VCC | rot | **+5 V** Versorgung |
| GND | schwarz | Masse |
| TX (vom Lidar) | blau / grau | UART, **3,3 V-Pegel** |
| RX (zum Lidar) | grün | UART, **3,3 V-Pegel** |
| M+ / M− | (eigener Stecker) | Motor, bei manchen Einheiten separat |

- UART-Pins laut Datenblatt des MCU **nicht 5-V-tolerant** (je 100 Ω Serienwiderstand verbaut). → ESP32 / Raspberry Pi passen direkt, ein 5-V-Arduino braucht Pegelwandler.
- Stromaufnahme ca. **400 mA** im Betrieb.
- MCUs: GD32F130 auf der Bodenplatine, weiterer GD32 im Rotor. SWD-Pads vorhanden (GND, SWCLK, SWDIO, 3V3).
- Farbangaben widersprechen sich je nach Quelle → **am eigenen Kabel durchmessen**.

### UART
- **115200 Baud**, eine Quelle nennt **8N2** (ESP32-Bibliothek), eine andere einfach 115200.

### Befehle
| Befehl | Wirkung |
|---|---|
| `startlds$` (ASCII) | Startet Messung mit **interner** Motordrehzahlregelung (funktioniert nicht bei allen Einheiten) |
| `0x24` (`$`) | Startet Messung, Motor muss **extern** per PWM geregelt werden |
| `stoplds$` | Stopp (in Code-Beispielen verwendet) [vermutet, nicht in allen Quellen] |

### Datenformat (LDS-006, 22-Byte-Frame)
```
Byte  0      : 0xFA               Frame-Start
Byte  1      : Index 0xA0..0xF9   Winkel = (Index - 0xA0) * 4 °   (0xFB = Drehzahlfehler)
Byte  2..3   : Drehzahl, Low/High (normal ca. 21500)
Byte  4..19  : 4 Messpunkte à 4 Byte:
                 Distanz  Low, High  (mm)
                 Reflexion Low, High (Einheit unbekannt)
Byte 20..21  : Prüfsumme Low/High = arithmetische Summe aller vorherigen Bytes
```
- 90 Frames × 4 Punkte = 360 Punkte pro Umdrehung (1° Auflösung).
- Vor dem Anlaufen sendet der Sensor ein Sync-Muster `5A A5 00 CB` (bzw. `5A A5` + 2 Byte Distanz).
- Ähnlich dem bekannten Neato-XV11-Format (ebenfalls `0xFA`, Index ab `0xA0`).

### Motor
- Der Sensor ist **sehr empfindlich auf die Drehzahl**. Ohne korrekte Drehzahl keine gültigen Daten.
- Bewährt: externer MOSFET + PWM (Arduino: Wert ≈ 71–74 von 255; Sweep 64–128 empfohlen), Pull-up 4,7–10 kΩ am Gate.
- Alternative: Motor über Step-Down-Wandler mit fester Spannung.
- Regelung per PID auf das Drehzahlfeld (Byte 2..3) ist die saubere Lösung.

---

## 3. Verdrahtungsplan (Vorschlag)

**Zuerst [prüfen]: Pinbelegung des LDS-007-Steckers mit Multimeter bestimmen** (GND = Durchgang zu Gehäuse/Masseflächen, VCC = Leitung zu Elko/Spannungsregler, TX/RX = Leitungen zu den Serienwiderständen am MCU). Am besten den Stecker im eingebauten Zustand bei laufendem Robot messen und den Datenstrom mit einem USB-UART-Adapter mitschneiden.

### Variante A: ESP32 (empfohlen für den Anfang)
```
 LDS-007                     ESP32 DevKit
 ---------                   ------------
 VCC (+5 V)  <-------------  5V / VIN   (USB liefert genug für ~400 mA? -> besser eigenes 5-V-Netzteil, GND verbinden)
 GND         <------------>  GND
 TX  (3,3 V) ------------->  GPIO16 (RX2)
 RX  (3,3 V) <-------------  GPIO17 (TX2)

 Motor (falls separat):
 +5 V ---- Motor+ 
           Motor- ---- Drain  N-MOSFET (Logic-Level, z. B. IRLZ44N / AO3400)
                       Source ---- GND
                       Gate  ---- 220 Ω ---- GPIO25 (PWM)   + 10 kΩ Pull-down nach GND
           Freilaufdiode ist auf der Lidar-Platine laut Quelle schon vorhanden [prüfen]
```

### Variante B: Raspberry Pi
- Einfachster Weg: **USB-UART-Adapter (3,3 V, z. B. CP2102)** an den Lidar, Pi liest `/dev/ttyUSB0`.
- Oder direkt an GPIO14/15 (UART0), Pegel passt (3,3 V). 5 V vom Pi-Pin 2/4 reicht knapp; externes Netzteil sicherer.
- Motor-PWM über GPIO18 (Hardware-PWM) + MOSFET wie oben.

---

## 4. Plan Firmware / Auslese

1. **Ausbau** (Deckel/Lidar-Kappe oben, Topcover abschrauben, Lidar-Modul mit Kabel abziehen). Fotos von Stecker und Kabelfarben machen.
2. **Pins bestimmen** (Multimeter, siehe oben). Ergebnis hier eintragen.
3. **Erstes Lebenszeichen:** Lidar mit 5 V versorgen, TX an USB-UART-Adapter, Terminal mit 115200 Baud (8N1 und 8N2 probieren) im Hex-Modus. Erwartung: Sync-Muster `5A A5 …` oder `FA …`-Frames.
4. **Starten:** `startlds$` senden. Läuft der Motor nicht oder sind Daten ungültig → `$` (0x24) senden und Motor extern per PWM regeln.
5. **Protokoll verifizieren:** Mitschnitt mit Python-Skript gegen das LDS-006-Format prüfen (Header `0xFA`, Index `0xA0..0xF9`, Prüfsumme). Weicht es ab → Länge/Header empirisch bestimmen.
6. **ESP32-Firmware** (PlatformIO / Arduino):
   - UART2 lesen, Frame-Parser mit Prüfsumme, 360-Punkte-Puffer.
   - PID-Regler: Drehzahlfeld → PWM.
   - Ausgabe: CSV über USB (`winkel,distanz,intensität`) oder per WLAN (UDP/WebSocket).
7. **Visualisierung am PC:** Python + matplotlib (Polarplot, live), später ROS2 `LaserScan`.
8. Optional: Web-Oberfläche direkt vom ESP32 (Canvas-Radarbild).

### Offene Punkte
- [ ] Ist der LDS-007-Stecker 4-polig oder mit separatem Motorstecker (6-polig)?
- [ ] Baudrate und Frameformat des LDS-007 bestätigen.
- [ ] Startbefehl `startlds$` beim LDS-007 gültig?
- [ ] Nenn-Drehzahl / PWM-Wert ermitteln.

---

## 5. Quellen

- LDS-007 Kompatibilität: [Fruugo](https://www.fruugo.us/distance-sensor-lds007-replacement-for-robot-vacuum-models-dx55-dx93-dx96-ozmo-950-920-t5/p-444102266), [AliExpress](https://www.aliexpress.us/item/3256806963911881.html), [Walmart](https://business.walmart.com/ip/HAGSYCT-LDS-007-Laser-Distance-Sensor-LDS-Compatible-for-ECOVACS-for-DEEBOT-for-OZMO-DX55-DX93-DX96-OZMO-T5-N5-N8-950-920-Robot-Sensors/19380165081)
- Teilenummer 10002650: [eBay](https://www.ebay.de/p/7047852994)
- Übersicht 2D-Lidars (LDS-006 = Ecovacs): [awesome-2d-lidars](https://www.github.com/kaiaai/awesome-2d-lidars)
- LDS-006 Hardware/Pinout: [0x416c6578 Overview](https://0x416c6578.github.io/lds-006/overview.html), [LDS-006 Hacking](https://0x416c6578.github.io/posts/005-LDS-006-Hacking.html), [Decoding Serial Data](https://0x416c6578.github.io/posts/010-Decoding-Serial-Data.html)
- LDS-006 Protokoll & Motor (STM32): [Aluminum-z/Laser-Radar-LDS-006-Drive-Test](https://github.com/Aluminum-z/Laser-Radar-LDS-006-Drive-Test)
- Arduino + Python, `startlds$`, PWM-Werte: [opravdin/lds-006-reverse-engineering](https://github.com/opravdin/lds-006-reverse-engineering)
- ESP32-Bibliothek (115200 8N2, GPIO16/17): [lemarsienvoyageur/LDS-006-ESP32](https://github.com/lemarsienvoyageur/LDS-006-ESP32)
- ROS-Treiber: [manuelilg/lds006_lidar_driver](https://github.com/manuelilg/lds006_lidar_driver)
