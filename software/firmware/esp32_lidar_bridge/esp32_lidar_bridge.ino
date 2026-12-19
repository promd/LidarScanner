/*
  ESP32 Lidar-Bruecke "LDS007": Lidar LDS-007 -> ESP32 -> USB -> PC-GUI
  Reicht den Bytestrom 1:1 durch. Zusaetzlich Steuerbefehle, damit man den
  COM-Port eindeutig erkennt, wenn mehrere ESP32 am PC haengen.

  Verdrahtung (Kabelfarben am eigenen Stecker gemessen):
    rot   (VCC +5 V)  -> 5V / VIN des Breakout-Boards
    blau  (GND)       -> GND
    gelb  (TX Lidar)  -> GPIO16 (RX2)
    gruen (RX Lidar)  -> GPIO17 (TX2)

  Steuerbefehle vom PC (Zeile beginnt mit '#', endet mit \n oder \r).
  Alles andere (z. B. "startlds$") geht unveraendert an den Lidar.
    #ID?      -> #ID:LDS007
    #PING     -> #PONG:LDS007
    #VER?     -> #VER:1.1
    #INFO?    -> #INFO:LDS007,FW=1.1,LIDAR_BAUD=115200,PC_BAUD=115200,FWD=1,UP=123s,RX=4567
    #FWD=0    -> Weiterleitung Lidar->PC aus (ruhige Leitung)   -> #OK:FWD=0
    #FWD=1    -> Weiterleitung an                               -> #OK:FWD=1
    #HELP     -> Liste der Befehle
  Antworten sind Textzeilen mit '#' am Anfang. Die GUI ueberspringt sie im
  Datenstrom automatisch.
*/

#define DEVICE_ID  "LDS007"
#define FW_VERSION "1.1"
#define LIDAR_RX   16
#define LIDAR_TX   17
#define LIDAR_BAUD 115200      // LDS-006-Wert, fuer LDS-007 vermutet
#define PC_BAUD    115200      // in der GUI denselben Wert waehlen

uint8_t buf[512];
char cmd[48];
uint8_t cmdLen = 0;
bool inCmd = false;
bool forward = true;
uint32_t rxBytes = 0;

void reply(const String &s) {
  Serial.print("\r\n");      // eigene Zeile, auch mitten im Binaerstrom
  Serial.print(s);
  Serial.print("\r\n");
}

void handleCommand(const char *c) {
  String s(c);
  s.trim();
  s.toUpperCase();
  if (s == "#ID?")        reply("#ID:" DEVICE_ID);
  else if (s == "#PING")  reply("#PONG:" DEVICE_ID);
  else if (s == "#VER?")  reply("#VER:" FW_VERSION);
  else if (s == "#INFO?") reply(String("#INFO:" DEVICE_ID ",FW=" FW_VERSION ",LIDAR_BAUD=") + LIDAR_BAUD +
                                ",PC_BAUD=" + PC_BAUD + ",FWD=" + (forward ? 1 : 0) +
                                ",UP=" + (millis() / 1000) + "s,RX=" + rxBytes);
  else if (s == "#FWD=0") { forward = false; reply("#OK:FWD=0"); }
  else if (s == "#FWD=1") { forward = true;  reply("#OK:FWD=1"); }
  else if (s == "#HELP")  reply("#HELP:#ID? #PING #VER? #INFO? #FWD=0 #FWD=1");
  else                    reply("#ERR:UNKNOWN " + s);
}

void setup() {
  Serial.begin(PC_BAUD);
  Serial2.setRxBufferSize(4096);
  Serial2.begin(LIDAR_BAUD, SERIAL_8N1, LIDAR_RX, LIDAR_TX);
  delay(50);
  reply("#READY:" DEVICE_ID ",FW=" FW_VERSION);
}

void loop() {
  // Lidar -> PC
  int n = Serial2.available();
  if (n > 0) {
    n = Serial2.readBytes(buf, min(n, (int)sizeof(buf)));
    rxBytes += n;
    if (forward) Serial.write(buf, n);
  }

  // PC -> Lidar bzw. Steuerbefehl
  while (Serial.available()) {
    char ch = (char)Serial.read();
    if (!inCmd && ch == '#') {
      inCmd = true;
      cmdLen = 0;
    }
    if (inCmd) {
      if (ch == '\n' || ch == '\r') {
        cmd[cmdLen] = 0;
        if (cmdLen > 1) handleCommand(cmd);
        inCmd = false;
      } else if (cmdLen < sizeof(cmd) - 1) {
        cmd[cmdLen++] = ch;
      } else {
        inCmd = false;       // zu lang, verwerfen
      }
    } else {
      Serial2.write((uint8_t)ch);
    }
  }
}
