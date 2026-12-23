# Grundriss aufnehmen

Du stellst den Lidar nacheinander an mehreren Stellen auf. LidarScanner erkennt an den schon bekannten Wänden, wo er jeweils steht, und setzt die Scans zu einem Grundriss zusammen. Die Position musst du nicht ausmessen, und wie der Lidar gedreht ist, spielt keine Rolle.

## Vorbereiten
1. Am besten zuerst [kalibrieren](KALIBRIERUNG.md). Ein fester Messfehler macht sonst alle Räume etwas zu groß oder zu klein.
2. Alle Zimmertüren öffnen und **nicht mehr bewegen**.
3. Für den Lidar einen festen Untersatz nehmen, damit er überall **gleich hoch und waagerecht** steht. Er sieht nur diese eine Höhe. Höher als Tisch und Sofa bekommst du mehr Wand und weniger Möbel.
4. Verbinden, **▶ Start** klicken und unten rechts **Grundriss** öffnen.

## Aufnehmen
1. Lidar aufstellen, aus dem Bild gehen und **Standort aufnehmen** klicken. Die Messung dauert etwa 5 Sekunden.
2. Der erste Standort wird direkt übernommen. Bei jedem weiteren erscheint der neue Scan **weiß** über der Karte.
3. Liegen die weißen Linien auf den farbigen Wänden? Dann **Übernehmen**.
4. Lidar umstellen und wiederholen.

**Gute Standorte:**
- höchstens **1,5 bis 2 m** Abstand zum vorigen, im Flur eher weniger
- **in jeder Tür einen**: Von dort sieht der Lidar beide Räume, das verbindet sie
- möglichst freie Sicht auf mehrere Wände in verschiedenen Richtungen

## Was die Meldung bedeutet
| Meldung | Bedeutung | Was tun |
|---|---|---|
| **sicher** | genau eine Position passt gut | kurz prüfen, übernehmen |
| **mehrdeutig** | mehrere Positionen passen ähnlich gut, etwa in einem leeren rechteckigen Raum | in der Liste die richtige auswählen |
| **unsicher** | zu wenig Bekanntes zu sehen, nur parallele Wände oder Widersprüche | von Hand einpassen oder verwerfen und näher am letzten Standort neu messen |

## Von Hand einpassen
- **Weißen Kreis** ziehen verschiebt den Scan, **oranges Quadrat** ziehen dreht ihn.
- **Einrasten** legt ihn danach genau an die Wände an. Grob richtig hingeschoben reicht.
- „Widerspricht“ zählt Wände an Stellen, an denen ein anderer Scan freie Sicht hatte. Ist der Wert groß, stimmt die Position meist nicht, oder etwas wurde bewegt.

## Messen, speichern, exportieren
- **Strecke messen:** Haken setzen und zwei Punkte anklicken. Liegt ein Wandpunkt in der Nähe, wird er genommen.
- **Speichern** legt den Grundriss als Projektdatei ab (`.json`). Mit **Öffnen** kannst du später weitermachen, wenn der Lidar wieder in einem bekannten Bereich steht.
- **SVG exportieren** erzeugt eine Zeichnung im Maßstab 1:1, die sich in Inkscape und vielen CAD-Programmen öffnen lässt.
- **CSV-Scans hinzufügen** setzt Scans zusammen, die du mit dem Knopf **CSV** gespeichert hast, am besten mit Mittelung 20 U. Mehrere Dateien werden nacheinander in der angezeigten Reihenfolge bearbeitet.
- Nach jeder Änderung wird automatisch zwischengespeichert. Schließt du das Programm ohne zu speichern, bietet es den Grundriss beim nächsten Mal wieder an.

## Wie genau ist das?
Rechne mit **einigen Zentimetern**. Das reicht für die Möbelplanung, nicht für Einbauküchen. Prüf wichtige Maße mit dem Maßband.

- Kleine Fehler summieren sich von Raum zu Raum. Ein Ausgleich über Rundwege ist noch nicht eingebaut.
- Glas, Spiegel und schwarze Flächen sieht der Lidar schlecht. Dort entstehen Lücken oder falsche Punkte.
- Fenster und Vorhänge erscheinen dort, wo der Laserstrahl zurückkommt, nicht unbedingt an der Wand.
