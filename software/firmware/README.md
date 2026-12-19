# Firmware

## esp32_lidar_bridge/
ESP32 als Brücke zwischen Lidar und PC: Der Lidar hängt an UART2 (GPIO16/17), der ESP32 reicht alle Bytes 1:1 über USB an den PC weiter, und Befehle aus der GUI (`startlds$`) gehen zurück an den Lidar. Die GUI bleibt unverändert: `python lidar_gui.py --serial`, COM-Port des ESP32, 115200 Baud.

| Lidar-Kabel | ESP32 / Breakout |
|---|---|
| rot (+5 V) | 5V / VIN |
| blau (GND) | GND |
| gelb (TX) | GPIO16 (RX2) |
| grün (RX) | GPIO17 (TX2) |

Versorgung: ESP32 und Lidar zusammen brauchen etwa 0,5 A. Am PC-USB wird das knapp, deshalb besser über die DC-Buchse des Breakout-Boards einspeisen.

### Kennung und Steuerbefehle
Damit man den Lidar-ESP32 unter mehreren ESP32 am PC erkennt, meldet er sich als **LDS007**. Steuerbefehle sind Textzeilen mit `#` am Anfang, alles andere geht unverändert an den Lidar.

| Befehl | Antwort |
|---|---|
| `#ID?` | `#ID:LDS007` |
| `#PING` | `#PONG:LDS007` |
| `#VER?` | `#VER:1.1` |
| `#INFO?` | Kennung, Firmware, Baudraten, Weiterleitung an/aus, Laufzeit, empfangene Bytes |
| `#FWD=0` / `#FWD=1` | Weiterleitung Lidar → PC aus/an |
| `#HELP` | Befehlsliste |

Nach dem Start sendet der ESP32 einmal `#READY:LDS007,FW=1.1`. In der GUI fragt der Knopf **„LDS007 suchen“** alle COM-Ports mit `#ID?` ab, beschriftet sie mit ihrer Kennung und wählt den richtigen aus. Andere ESP32-Projekte können dieselben Befehle mit ihrem eigenen Namen bekommen.

Upload mit der Arduino-IDE (Board „ESP32 Dev Module“).

## Später möglich
Motordrehzahl per PWM/MOSFET regeln (GPIO25), Daten per WLAN senden.
