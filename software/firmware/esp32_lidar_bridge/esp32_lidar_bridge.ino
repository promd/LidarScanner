/*
  ESP32 Lidar-Bruecke "LDS007": Lidar LDS-007 -> ESP32 -> USB oder WLAN -> PC-GUI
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
    #VER?     -> #VER:1.2
    #INFO?    -> #INFO:LDS007,FW=1.2,LIDAR_BAUD=115200,PC_BAUD=115200,FWD=1,UP=123s,RX=4567
    #FWD=0    -> Weiterleitung Lidar->PC aus (ruhige Leitung)   -> #OK:FWD=0
    #FWD=1    -> Weiterleitung an                               -> #OK:FWD=1
    #WIFI?    -> #WIFI:OFF | SETUP,... | CONNECTING | CONNECTED,IP=...,PORT=3333,RSSI=...
    #WIFI=SETUP -> Einrichtungs-WLAN starten (nur ueber USB)
    #WIFI=OFF   -> WLAN aus, Zugangsdaten loeschen (nur ueber USB)
    #HELP     -> Liste der Befehle
  Antworten sind Textzeilen mit '#' am Anfang. Die GUI ueberspringt sie im
  Datenstrom automatisch.

  WLAN (optional, ab Werk aus): BOOT-Taste 3 s halten oder #WIFI=SETUP senden,
  mit dem WLAN "LDS007-Setup" verbinden (Passwort siehe AP_PASS) und auf
  http://192.168.4.1 das Heimnetz eintragen. Danach liefert TCP-Port 3333
  denselben Bytestrom wie USB und nimmt dieselben Befehle an.
*/

#include <WiFi.h>
#include <WebServer.h>
#include <DNSServer.h>
#include <ESPmDNS.h>
#include <Preferences.h>
#include <lwip/sockets.h>

#define DEVICE_ID  "LDS007"
#define FW_VERSION "1.2"
#define LIDAR_RX   16
#define LIDAR_TX   17
#define LIDAR_BAUD 115200      // LDS-006-Wert, fuer LDS-007 vermutet
#define PC_BAUD    115200      // in der GUI denselben Wert waehlen

#define TCP_PORT   3333
#define HOSTNAME   "lds007"         // im Netz erreichbar als lds007.local
#define AP_SSID    "LDS007-Setup"
#define AP_PASS    "lds007setup"    // nur fuer das Einrichtungs-WLAN
#define BOOT_PIN   0
#define SETUP_TIMEOUT_MS 300000UL   // Einrichtungs-WLAN nach 5 min wieder aus
#define RETRY_MS         15000UL

enum WifiMode { W_OFF, W_SETUP, W_STATION };

// Eine Befehlszeile je Quelle, damit sich USB und TCP nicht vermischen
struct CmdParser {
  char cmd[48];
  uint8_t len = 0;
  bool active = false;
};

uint8_t buf[512];
CmdParser usbCmd, tcpCmd;
bool forward = true;
uint32_t rxBytes = 0;

Preferences prefs;
WebServer web(80);
DNSServer dns;
WiFiServer tcpServer(TCP_PORT);
WiFiClient tcpClient;
WifiMode wifiMode = W_OFF;
bool netUp = false;
bool applyWifi = false;
uint32_t wifiTimer = 0;
String ssid, pass;

// Sendepuffer fuer TCP: ein stockendes WLAN darf USB und Lidar nicht aufhalten
uint8_t txBuf[8192];
size_t txLen = 0;

// ---------------------------------------------------------------- TCP senden
void tcpFlush() {
  if (!txLen || !tcpClient) return;
  int n = send(tcpClient.fd(), txBuf, txLen, MSG_DONTWAIT);
  if (n > 0) {
    txLen -= n;
    memmove(txBuf, txBuf + n, txLen);
  } else if (n < 0 && errno != EAGAIN && errno != EWOULDBLOCK) {
    tcpClient.stop();
    txLen = 0;
  }
}

void tcpQueue(const uint8_t *d, size_t n) {
  if (!tcpClient) return;
  if (txLen + n > sizeof(txBuf)) return;   // Puffer voll: Block verwerfen, die GUI synchronisiert neu
  memcpy(txBuf + txLen, d, n);
  txLen += n;
}

// ---------------------------------------------------------------- Befehle
void reply(Stream &to, const String &s) {
  String line = "\r\n" + s + "\r\n";       // eigene Zeile, auch mitten im Binaerstrom
  if (&to == &Serial) Serial.print(line);
  else tcpQueue((const uint8_t *)line.c_str(), line.length());
}

void handleCommand(Stream &from, const char *c) {
  String s(c);
  s.trim();
  s.toUpperCase();
  if (s == "#ID?")        reply(from, "#ID:" DEVICE_ID);
  else if (s == "#PING")  reply(from, "#PONG:" DEVICE_ID);
  else if (s == "#VER?")  reply(from, "#VER:" FW_VERSION);
  else if (s == "#INFO?") reply(from, String("#INFO:" DEVICE_ID ",FW=" FW_VERSION ",LIDAR_BAUD=") + LIDAR_BAUD +
                                ",PC_BAUD=" + PC_BAUD + ",FWD=" + (forward ? 1 : 0) +
                                ",UP=" + (millis() / 1000) + "s,RX=" + rxBytes);
  else if (s == "#FWD=0") { forward = false; reply(from, "#OK:FWD=0"); }
  else if (s == "#FWD=1") { forward = true;  reply(from, "#OK:FWD=1"); }
  else if (s == "#WIFI?") reply(from, "#WIFI:" + wifiState());
  else if (s.startsWith("#WIFI=") && &from != &Serial) reply(from, "#ERR:USB_ONLY");
  else if (s == "#WIFI=SETUP") { startSetup(); reply(from, "#WIFI:" + wifiState()); }
  else if (s == "#WIFI=OFF") {
    wifiOff();
    ssid = "";
    pass = "";
    prefs.clear();
    reply(from, "#WIFI:OFF");
  }
  else if (s == "#HELP")  reply(from, "#HELP:#ID? #PING #VER? #INFO? #FWD=0 #FWD=1 #WIFI? #WIFI=SETUP #WIFI=OFF");
  else                    reply(from, "#ERR:UNKNOWN " + s);
}

// PC -> Lidar bzw. Steuerbefehl
void readPc(Stream &from, CmdParser &p) {
  while (from.available()) {
    char ch = (char)from.read();
    if (!p.active && ch == '#') {
      p.active = true;
      p.len = 0;
    }
    if (p.active) {
      if (ch == '\n' || ch == '\r') {
        p.cmd[p.len] = 0;
        p.active = false;
        if (p.len > 1) handleCommand(from, p.cmd);
      } else if (p.len < sizeof(p.cmd) - 1) {
        p.cmd[p.len++] = ch;
      } else {
        p.active = false;     // zu lang, verwerfen
      }
    } else {
      Serial2.write((uint8_t)ch);
    }
  }
}

// ---------------------------------------------------------------- WLAN
void netDown() {
  tcpClient.stop();
  txLen = 0;
  if (netUp) {
    tcpServer.end();
    MDNS.end();
  }
  netUp = false;
}

void startStation() {
  netDown();
  wifiMode = W_STATION;
  WiFi.mode(WIFI_STA);
  WiFi.setHostname(HOSTNAME);
  WiFi.setSleep(false);                    // geringere Verzoegerung
  WiFi.begin(ssid.c_str(), pass.c_str());
  wifiTimer = millis();
}

void stopSetup() {
  web.stop();
  dns.stop();
  WiFi.softAPdisconnect(true);
}

void wifiOff() {
  if (wifiMode == W_SETUP) stopSetup();
  netDown();
  WiFi.disconnect(true);
  WiFi.mode(WIFI_OFF);
  wifiMode = W_OFF;
}

void startSetup() {
  if (wifiMode == W_SETUP) return;
  netDown();
  WiFi.disconnect();
  WiFi.mode(WIFI_AP_STA);                  // STA wird nur fuer die Netzsuche gebraucht
  WiFi.softAP(AP_SSID, AP_PASS);
  WiFi.scanNetworks(true);
  dns.start(53, "*", WiFi.softAPIP());
  web.begin();
  wifiMode = W_SETUP;
  wifiTimer = millis();
}

String wifiState() {
  if (wifiMode == W_OFF) return "OFF";
  if (wifiMode == W_SETUP) return "SETUP,SSID=" AP_SSID ",URL=http://" + WiFi.softAPIP().toString();
  if (!netUp) return "CONNECTING";
  return "CONNECTED,IP=" + WiFi.localIP().toString() + ",PORT=" + TCP_PORT + ",RSSI=" + WiFi.RSSI();
}

String htmlEscape(const String &in) {      // Netznamen stammen von fremden Geraeten
  String o;
  for (size_t i = 0; i < in.length(); i++) {
    char c = in[i];
    if (c == '&') o += "&amp;";
    else if (c == '<') o += "&lt;";
    else if (c == '>') o += "&gt;";
    else if (c == '"') o += "&quot;";
    else o += c;
  }
  return o;
}

const char PAGE_HEAD[] =
  "<!DOCTYPE html><html lang=de><meta charset=utf-8>"
  "<meta name=viewport content='width=device-width'><title>LDS007 WLAN</title>"
  "<style>body{font-family:sans-serif;max-width:24em;margin:2em auto;padding:0 1em}"
  "input,button{width:100%;box-sizing:border-box;padding:.6em;margin:.3em 0 1em;font-size:1em}</style>"
  "<h1>LDS007 WLAN</h1>";

void handleForm() {
  String h = PAGE_HEAD;
  h += "<form method=post action=/save><label>Netzwerk (2,4 GHz)"
       "<input name=s list=n maxlength=32 required></label><datalist id=n>";
  int n = WiFi.scanComplete();
  for (int i = 0; i < n; i++) h += "<option value=\"" + htmlEscape(WiFi.SSID(i)) + "\">";
  h += "</datalist><label>Passwort<input name=p type=password maxlength=63></label>"
       "<button>Speichern</button></form>";
  web.send(200, "text/html", h);
}

void handleSave() {
  String s = web.arg("s"), p = web.arg("p");
  if (s.length() < 1 || s.length() > 32 || p.length() > 63 || (p.length() > 0 && p.length() < 8)) {
    web.send(400, "text/html", String(PAGE_HEAD) +
             "<p>Netzname fehlt oder das Passwort hat nicht 8 bis 63 Zeichen. <a href=/>Zur&uuml;ck</a>");
    return;
  }
  ssid = s;
  pass = p;
  prefs.putString("ssid", ssid);
  prefs.putString("pass", pass);
  web.send(200, "text/html", String(PAGE_HEAD) +
           "<p>Gespeichert. Der ESP32 verbindet sich jetzt und ist dann als <b>" HOSTNAME
           ".local</b> erreichbar.");
  applyWifi = true;                        // erst nach dem Senden der Antwort umschalten
}

void setupLoop() {
  dns.processNextRequest();
  web.handleClient();
  if (applyWifi) {
    applyWifi = false;
    delay(300);
    stopSetup();
    startStation();
  } else if (millis() - wifiTimer > SETUP_TIMEOUT_MS) {
    if (ssid.length()) {
      stopSetup();
      startStation();
    } else {
      wifiOff();
    }
  }
}

void stationLoop() {
  if (WiFi.status() != WL_CONNECTED) {
    if (netUp) {
      netDown();
      wifiTimer = millis();
    }
    if (millis() - wifiTimer > RETRY_MS) {
      WiFi.disconnect();
      WiFi.begin(ssid.c_str(), pass.c_str());
      wifiTimer = millis();
    }
    return;
  }
  if (!netUp) {
    netUp = true;
    tcpServer.begin();
    if (MDNS.begin(HOSTNAME)) MDNS.addService("lds007", "tcp", TCP_PORT);
    reply(Serial, "#WIFI:" + wifiState());
  }

  // Ein Client. Ein neuer ersetzt den alten, falls dessen PC ohne Abmeldung weg ist.
  WiFiClient c = tcpServer.accept();
  if (c) {
    tcpClient.stop();
    tcpClient = c;
    tcpCmd.active = false;
    txLen = 0;
  }
  if (tcpClient) readPc(tcpClient, tcpCmd);
  tcpFlush();
}

void wifiLoop() {
  // BOOT-Taste 3 s halten -> Einrichtung
  static uint32_t pressed = 0;
  if (digitalRead(BOOT_PIN) == HIGH) pressed = 0;
  else if (!pressed) pressed = millis() | 1;
  else if (millis() - pressed > 3000) startSetup();

  if (wifiMode == W_SETUP) setupLoop();
  else if (wifiMode == W_STATION) stationLoop();
}

void setup() {
  Serial.begin(PC_BAUD);
  Serial2.setRxBufferSize(4096);
  Serial2.begin(LIDAR_BAUD, SERIAL_8N1, LIDAR_RX, LIDAR_TX);
  pinMode(BOOT_PIN, INPUT_PULLUP);
  delay(50);
  reply(Serial, "#READY:" DEVICE_ID ",FW=" FW_VERSION);

  WiFi.persistent(false);                  // Zugangsdaten nur in den eigenen Preferences
  web.on("/", HTTP_GET, handleForm);
  web.on("/save", HTTP_POST, handleSave);
  web.onNotFound([]() {                    // Handys oeffnen die Seite dadurch von selbst
    web.sendHeader("Location", "http://" + WiFi.softAPIP().toString() + "/");
    web.send(302, "text/plain", "");
  });
  prefs.begin("lds007");
  ssid = prefs.getString("ssid", "");
  pass = prefs.getString("pass", "");
  if (ssid.length()) startStation();
}

void loop() {
  // Lidar -> PC
  int n = Serial2.available();
  if (n > 0) {
    n = Serial2.readBytes(buf, min(n, (int)sizeof(buf)));
    rxBytes += n;
    if (forward) {
      Serial.write(buf, n);
      tcpQueue(buf, n);
    }
  }

  readPc(Serial, usbCmd);
  wifiLoop();
}
