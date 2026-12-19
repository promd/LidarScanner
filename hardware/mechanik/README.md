# Mechanik – Trägerplatte für ESP32-Board und LDS-007

![Vorschau](vorschau.png)

Zwei Druckteile, verschraubt mit M3 in eingeschmolzenen Gewindeeinsätzen:

| Datei | Teil | Maße |
|---|---|---|
| `grundplatte.stl` | Grundplatte mit 4 Abständen für das ESP32-Trägerboard und 4 Bossen für den Turm | 190 × 105 × 12 mm |
| `lidar_turm.stl` | Turm, hebt den Lidar ca. 49 mm über den Tisch, mit O-Ring-Sitzen | 100 × 76 × 41 mm |
| `traeger.py` | Parametrisches Modell, erzeugt die STL neu | – |

## Vor dem Druck nachmessen
Folgende Werte in `traeger.py` sind **geschätzt** und müssen an deinen Teilen gemessen werden:
- `ESP_HOLES`: Lochabstand des ESP32-Trägerboards (X, Y, Mitte zu Mitte), jetzt 58 × 50 mm
- `ESP_BOARD`: Außenmaß des Boards, jetzt 66 × 58 mm
- `LIDAR_HOLES`: Lochbild der Lidar-Befestigung relativ zur Lidar-Mitte, jetzt 85 × 55 mm (4 Löcher)
- `LIDAR_FOOT`: Außenmaß der Lidar-Unterseite, jetzt 100 × 75 mm

Neu erzeugen: `pip install manifold3d trimesh numpy` und `python traeger.py`.

## Teile
- 12 × Gewindeeinsatz M3 (z. B. M3 × 5,7, Bohrung 4,0 mm)
- 4 × M3 × 6 (ESP-Board), 4 × M3 × 45 Zylinderkopf (Turm → Grundplatte, Schraube von oben durch die Säule)
- 4 × M3 × 12 + 4 Unterlegscheiben (Lidar)
- 8 × O-Ring 4 × 2 mm (NBR, Shore 70), 2 pro Lidar-Schraube
- 4 × Gummifüße bis Ø 10 mm (Mulden unten)

## O-Ring-Dämpfung
Aufbau je Lidar-Schraube von oben: Schraube, Scheibe, O-Ring, Lidar-Lasche, O-Ring (im Sitz der Turmplatte), Gewindeeinsatz.
Nur so weit anziehen, dass die O-Ringe leicht gequetscht sind. Der Lidar darf sich minimal bewegen. Mit mittelfester Schraubensicherung sichern.

## Druck
- PETG oder PLA+, 0,2 mm Schicht, 4 Wände, 30 % Infill
- Grundplatte flach drucken
- Turm **kopfüber** drucken (Lidar-Plattform auf dem Druckbett), Stützen nur für den Flansch
- Einsätze mit dem Lötkolben bei ca. 220 °C (PLA) / 245 °C (PETG) senkrecht einschmelzen
