# Hardware

## Aktueller Aufbau: ESP32-Trägerboard

![Beschaltung ESP32 und LDS-007](../docs/images/beschaltung_esp32.png)

Quelle: [beschaltung_esp32.svg](beschaltung_esp32.svg). Firmware und Befehle: [../software/firmware/README.md](../software/firmware/README.md).

## Erste Variante: USB-UART-Wandler

![Schaltplan](schaltplan.png)

Quelle des Bildes: [schaltplan.svg](schaltplan.svg) (mit jedem Browser/Inkscape editierbar).

## Versorgung: 5 V oder 3,3 V?

| Was | Wert | Status |
|---|---|---|
| Versorgung VCC | **5 V**, ca. 400 mA | belegt für LDS-006, für LDS-007 vermutet |
| UART-Pegel TX/RX | **3,3 V**, nicht 5-V-tolerant | belegt für LDS-006 (GD32-MCU), für LDS-007 vermutet |
| UART | 115200 Baud, 8N1 (eine Quelle nennt 8N2) | belegt für LDS-006 |

Also: **Lidar an 5 V versorgen, den USB-UART-Wandler auf 3,3 V-Pegel stellen.** Der 3V3-Ausgang eines CP2102/CH340 liefert nur 50 bis 100 mA und reicht nicht für den Lidar.

Vor dem ersten Einschalten am eigenen LDS-007 prüfen: Die Leitung, die zum Elko / Spannungsregler auf der Lidar-Platine geht, ist VCC. Liegt dort ein 3,3-V-Regler (z. B. AMS1117-3.3) dahinter, bestätigt das die 5-V-Versorgung.

## Module

| Modul | Inhalt | Pflicht |
|---|---|---|
| M1 Versorgung | 5-V-Netzteil ≥ 1 A, 470 µF + 100 nF nahe am Lidar, optional PTC 750 mA | ja |
| M2 USB-UART | vorhandener Wandler, Pegel 3,3 V, nur TXD, RXD, GND verbinden | ja |
| M3 Lidar | LDS-007 | ja |
| M4 Motor | a) nichts, wenn `startlds$` die Drehzahl selbst regelt; b) fertiges PWM-Motorregler-Modul mit Poti; c) MOSFET + PWM von ESP32/Arduino | nur falls nötig |

## Verdrahtung (Netzliste)

| Von | Nach | Hinweis |
|---|---|---|
| Netzteil +5 V | Lidar VCC | |
| Netzteil GND | Lidar GND | |
| Wandler GND | Lidar GND | gemeinsame Masse, sonst keine Daten |
| Wandler TXD | Lidar RX | 3,3 V |
| Wandler RXD | Lidar TX | 3,3 V |
| Wandler VCC | – | nicht verbinden |
| (M4) Motorregler-Ausgang | Lidar M+ / M− | nur falls separater Motorstecker |

Kabelfarben laut LDS-006-Quellen (beim LDS-007 unbedingt durchmessen): rot = 5 V, schwarz = GND, blau oder grau = TX, grün = RX.

## Ausbau aus dem Saugroboter (grob)

1. Akku abklemmen.
2. Lidar-Kappe abnehmen, Topcover abschrauben.
3. Lidar-Modul lösen, Stecker abziehen, Steckertyp und Farben fotografieren.
4. Optional vorher im eingebauten Zustand den Datenstrom mitschneiden (nur RX des Wandlers an TX des Lidars plus GND), das zeigt Baudrate und Format ohne Risiko.

## Offene Punkte
- [ ] Pinbelegung LDS-007 gemessen
- [ ] Separater Motorstecker vorhanden?
- [ ] Startet der Motor mit `startlds$` von selbst?
