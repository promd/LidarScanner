# Lidar kalibrieren

Jeder Lidar misst etwas zu kurz oder zu lang. Mit der Kalibrierung bestimmst du diesen festen Fehler für **deinen** Sensor, und LidarScanner rechnet ihn danach heraus. Programmieren musst du dafür nichts.

Gegen das Zittern der Werte hilft die Kalibrierung nicht. Dafür gibt es die **Mittelung** unten rechts im Programm.

## Was du brauchst
- eine helle, matte, ebene Wand, mindestens 1,2 m breit frei (kein Glas, kein Spiegel, keine glänzende Farbe, keine Heizung davor)
- etwa 3,5 m freien Platz vor der Wand
- ein Maßband oder besser ein Laser-Entfernungsmesser
- etwas Klebeband für Markierungen auf dem Boden

## Vorbereiten
1. Starte LidarScanner, klick auf **Verbinden** und **▶ Start**.
2. Lass den Lidar etwa 5 Minuten laufen. So misst du im warmen Zustand.
3. Stell den Lidar waagerecht auf. Er sollte die Wand etwa auf der Höhe treffen, auf der du auch misst.
4. Klick unten rechts auf **Kalibrierung: aus** (oder **aktiv**). Das Kalibrierfenster öffnet sich.

## Messen
Wiederhole diese Schritte bei etwa **500, 1000, 2000 und 3000 mm** Abstand:

1. **Abstand messen:** von der Wand bis zur **Drehachse**, also bis zur Mitte der drehenden Trommel, nicht bis zum Gehäuserand. Miss im rechten Winkel zur Wand.
   *Tipp:* Miss bis zur Vorderkante der Trommel und zähl den halben Trommeldurchmesser dazu.
2. **Wahrer Abstand:** Trag den gemessenen Wert in Millimetern ein. Es müssen keine runden Zahlen sein, wichtig ist nur, dass der Wert stimmt.
3. **Wand suchen:** Das Programm stellt die Richtung zur Wand ein und markiert die Wand im Radarbild weiß. Ist eine andere Wand markiert, stell die **Richtung** von Hand ein. Die Winkel stehen am Rand des Radarbilds.
4. **Messen:** Geh aus dem Bild und warte etwa 5 Sekunden, bis „Übernommen“ erscheint.
5. Stell den Lidar auf den nächsten Abstand.

Der Lidar muss nicht genau gerade stehen: Das Programm legt eine Linie durch rund 20 Punkte der Wand und berechnet daraus den senkrechten Abstand.

## Prüfen und speichern
Die Tabelle zeigt für jeden Messpunkt den Fehler **vorher** und **nachher**.

- **Fehler nachher ist klein:** Klick auf **Speichern**. Die Korrektur gilt sofort und auch nach einem Neustart.
- **Eine Zeile fällt aus der Reihe:** Meist war der Abstand falsch gemessen oder vertippt. Markier sie, klick auf **Zeile löschen** und miss diesen Abstand neu.
- **Alle Fehler bleiben groß:** Speicher nicht. Prüf die Messungen und die Wand.

**Gegenprobe:** Stell den Lidar auf einen Abstand, den du noch nicht benutzt hast, etwa 1500 mm. Im Kalibrierfenster steht neben dem Messwert der korrigierte Wert. Er sollte nah an deinem Maßband-Wert liegen. Diese Gegenprobe sagt mehr aus als die Tabelle, denn auf die Tabellenwerte wurde die Korrektur ja angepasst.

Mit weniger als 3 Messpunkten wird nur ein fester Versatz berechnet. Außerhalb des gemessenen Bereichs ist die Korrektur unsicher, miss also auch die größte Entfernung, die du brauchst.

## Wo die Werte stehen
In der Datei **`kalibrierung.json`** im Ordner `LidarScanner` deines Benutzerordners. Der Knopf **Ordner öffnen** bringt dich direkt hin.

| System | Pfad |
|---|---|
| Windows | `C:\Users\<Name>\LidarScanner\kalibrierung.json` |
| Linux, macOS | `~/LidarScanner/kalibrierung.json` |

```json
{
  "versatz_mm": 12.5,
  "faktor": 0.985,
  "datum": "2026-12-22",
  "messpunkte": [
    { "wahr_mm": 500, "gemessen_mm": 494.9 }
  ]
}
```

(Beispielwerte, bitte nicht übernehmen.)

**Korrigierter Abstand = Messwert × `faktor` + `versatz_mm`**

- Du kannst die Datei mit einem Texteditor ändern. Schreib Kommazahlen mit **Punkt** (`0.985`) und starte LidarScanner danach neu.
- `messpunkte` und `datum` dienen nur der Dokumentation, gerechnet wird mit `versatz_mm` und `faktor`.
- Erlaubt sind ein Versatz bis ±300 mm und ein Faktor von 0,8 bis 1,2.
- Beim Speichern bleibt die vorige Fassung als `kalibrierung.alt.json` erhalten.
- Die Datei gilt für **einen** Lidar. Kalibrier neu, wenn du den Sensor tauschst.

## Zurücksetzen
Klick im Kalibrierfenster auf **Zurücksetzen** oder lösch die Datei und starte das Programm neu. Ohne Datei wird nichts korrigiert.

## Wenn etwas nicht geht
| Meldung | Lösung |
|---|---|
| „Bitte zuerst verbinden …“ | Verbinden, **▶ Start** klicken, Haken bei **Einfrieren** entfernen. |
| „Keine ebene Wand in diesem Abstand gefunden“ | Abstand in Millimetern eingetragen? Sonst die Richtung von Hand einstellen. |
| „Zu wenige gültige Punkte“ | Andere Wand nehmen oder weißes Papier aufhängen. Glas, Schwarz und Glanz sieht der Lidar schlecht. |
| „Die Fläche ist nicht eben genug“ | Gegenstände, Türrahmen und Kabel im Bereich ±10° entfernen, sonst einen anderen Wandabschnitt nehmen. |
| „Das passt nicht zusammen“ | Zahlendreher, Zentimeter statt Millimeter oder falsche Wand. |
| „Kalibrierung: Datei fehlerhaft“ | Die Datei wurde falsch bearbeitet, oft ein Komma statt eines Punkts. Berichtigen oder löschen. Bis dahin wird nichts korrigiert. |
| „Kalibrierung: aus“ trotz gespeicherter Werte | Im Demo-Modus wird nie korrigiert. Auf USB oder WLAN umstellen. |
