# Live-Demo im Pitch (60 bis 90 Sekunden)

Die Demo zeigt den Kern ohne Wartezeit auf das Modell: Der Harness fragt nach, statt zu raten, und merkt
sich die Antwort. Alles in den Schritten 1 bis 4 passiert sofort, weil es deterministischer Code ist.

## Vor dem Pitch

1. `./demo.sh` starten. Das öffnet die UI mit leerer Wissensbasis, damit jede Rückfrage wieder gestellt wird.
   Die echte `knowledge/decisions.md` bleibt unberührt.
2. Links den eigenen Namen eintragen.
3. Einmal durchspielen und danach `./demo.sh` neu starten, damit die Wissensbasis wieder leer ist.
4. Als Rückfallebene einen fertigen Lauf in der Liste links bereithalten (z. B. „Sales KPIs: alle Aufgaben“).

## Live

| Schritt | Was du tust | Was du sagst |
|---|---|---|
| 1 | „Neuer Chat“, Ordner `data/UC1_sales_kpis`, Frage tippen: `How many vans did Market A sell in Q3 2026?` | „Ein normaler Agent würde jetzt eine Zahl liefern.“ |
| 2 | Die Antwort erscheint sofort: Auftrag verstanden, 20 Fallen in den Daten, zwei Rückfragen | „Der Harness hat die Daten geprüft und fragt nach: ‚sell‘ hat im Glossar drei Definitionen, die Ergebnisse wären 103, 99 oder 119.“ |
| 3 | Eine Option wählen, Begründung tippen, „Entscheidung speichern“. Zweite Rückfrage ebenso. | „Die Entscheidung trifft ein Mensch. Sie ist jetzt Wissen, mit Namen und Begründung.“ |
| 4 | „Neuer Chat“, dieselbe Frage noch einmal stellen | „Zweiter Lauf: keine Rückfrage mehr. Die Mission zitiert die Entscheidung D-001.“ |
| 5 | Optional: „Bestätigen und ausführen“ klicken und währenddessen links „Projekte“ zeigen | „Der Agent arbeitet nur über den Harness. Rechts sieht man jeden Schritt.“ Dauer etwa eineinhalb Minuten. |
| 6 | Den fertigen Lauf öffnen, auf das Icon hinter einer Antwort klicken | „Jede Zahl ist nachgerechnet, mit Abfrage, Definition und der Entscheidung, auf der sie beruht.“ |

Schritt 5 ist der einzige, der auf das Modell wartet. Wenn die Zeit knapp ist: weglassen und direkt zu Schritt 6.

## Wenn etwas hakt

- Keine Rückfrage in Schritt 2: Die Wissensbasis ist nicht leer. `./demo.sh` neu starten.
- Die UI lädt nicht: `./start-ui.sh` im Terminal ansehen, Port 8501 muss frei sein.
- Kein Netz oder Modell langsam: Schritt 5 auslassen, der fertige Lauf zeigt dasselbe Ergebnis.

## Zweiter Use Case in einem Satz

Ordner `data/UC2_service_reports` wählen und eine Frage stellen: gleiche Oberfläche, gleicher Kern, andere
Rückfragen. Der Unterschied liegt nur in `usecases/uc2.yaml`.
