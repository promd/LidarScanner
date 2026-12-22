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
| `#VER?` | `#VER:1.2` |
| `#INFO?` | Kennung, Firmware, Baudraten, Weiterleitung an/aus, Laufzeit, empfangene Bytes |
| `#FWD=0` / `#FWD=1` | Weiterleitung Lidar → PC aus/an |
| `#WIFI?` | WLAN-Zustand, z. B. `#WIFI:CONNECTED,IP=192.168.1.50,PORT=3333,RSSI=-55` |
| `#WIFI=SETUP` | Einrichtungs-WLAN starten (nur über USB) |
| `#WIFI=OFF` | WLAN aus und Zugangsdaten löschen (nur über USB) |
| `#HELP` | Befehlsliste |

Nach dem Start sendet der ESP32 einmal `#READY:LDS007,FW=1.2`. In der GUI fragt der Knopf **„LDS007 suchen“** alle COM-Ports mit `#ID?` ab, beschriftet sie mit ihrer Kennung und wählt den richtigen aus. Andere ESP32-Projekte können dieselben Befehle mit ihrem eigenen Namen bekommen.

### WLAN (optional)
Ab Werk ist WLAN aus, die Brücke arbeitet dann nur über USB. Einrichten:

1. BOOT-Taste am ESP32 3 Sekunden halten oder über USB `#WIFI=SETUP` senden.
2. Mit Handy oder PC das WLAN **`LDS007-Setup`** wählen, Passwort `lds007setup`.
3. Auf `http://192.168.4.1` das eigene Netz (nur 2,4 GHz) und dessen Passwort eintragen. Nach 5 Minuten schaltet sich das Einrichtungs-WLAN von selbst ab.

Danach ist der ESP32 als `lds007.local` erreichbar. TCP-Port **3333** liefert denselben Bytestrom wie USB und nimmt dieselben Befehle an; USB läuft parallel weiter. Es ist ein Client gleichzeitig verbunden, ein neuer ersetzt den alten.

- **Versorgung:** WLAN braucht zusätzlich Strom, deshalb ein externes 5-V-Netzteil verwenden.
- **Sicherheit:** Die Verbindung ist weder verschlüsselt noch mit Passwort geschützt. Jeder im selben Netz kann den Lidar auslesen und steuern. Die WLAN-Zugangsdaten liegen unverschlüsselt im Flash des ESP32; `#WIFI=OFF` löscht sie.

Upload mit der Arduino-IDE (Board „ESP32 Dev Module“). Zusätzliche Bibliotheken sind nicht nötig.

## Später möglich
Motordrehzahl per PWM/MOSFET regeln (GPIO25).
