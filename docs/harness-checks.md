# Checks im Lightweight Harness

## Auftrag für die Implementierung

Ergänze den gemeinsamen Runner für Sales-KPIs (A/UC1) und Werkstattberichte (B/UC2) um fachliche Ergebnisprüfungen. Verwende die bestätigte Mission und die Daten- und Ausgabegrenzen aus den [Harness Risk Guardrails](harness-risk-guardrails.md). Der Runner führt die Prüfungen aus, entscheidet anhand der konfigurierten Regeln über die Weiterverarbeitung und übergibt die Befunde ans Handover. Pro Mission konfiguriert ihr die fachliche Referenz, die erwarteten Belege und die Bedingungen für `review`.

Prüfe vor der Auswertung, ob die fachlichen Parameter eindeutig sind. Frage bei Mehrdeutigkeit nach oder verwende eine für die Mission konfigurierte Annahme und weise sie im Handover aus. Prüfe Modellvorschläge vor der Verwendung gegen die konfigurierten Regeln. Halte den betroffenen Fall bei fehlendem Beleg, einer Abweichung oder einem technischen Prüffehler zurück und erfasse den konkreten Grund. Verarbeite unabhängige Fälle weiter.

## A · Sales-KPIs

- Binde KPI-Definition, Datenquelle, Zeitraum und Filter an die Mission. Kläre bei Begriffen wie „verkauft“, ob Auftragseingang, Fakturierung oder Zulassung gemeint ist.
- Nutze den vorhandenen SQL-Abgleich im Runner. Berechne die Referenz aus den freigegebenen Daten mit der für die Mission hinterlegten Abfrage. Gib eine Abweichung zur Prüfung und weise bei Übereinstimmung die verwendete Definition, Quelle und Filter aus.

## B · Werkstattberichte

- Verlange pro vorgeschlagenem Defektcode die Fall-ID und einen konkreten Beleg aus dem bereinigten Bericht. Prüfe, ob der Beleg im referenzierten Bericht vorkommt und der Code im zum Berichtsdatum gültigen Katalog steht.
- Gib Fälle mit fehlenden Belegen, widersprüchlichen Angaben oder unklarer Zuordnung zur Prüfung. Ob ein gültiger Textbeleg den Code fachlich stützt und ob ein weiterer Defekt übersehen wurde, bleibt Modellurteil. Weise das im Handover aus.
- Aggregiere die Top 5 per Skript aus den freigegebenen Klassifikationen. Zähle Dubletten gemäß Missionsregel nur einmal und gib an, wie viele Berichte einbezogen oder zurückgehalten wurden.

## Handover

Beziehe `pass` auf die konkrete Prüfung. Erfasse pro Befund die Regel, den betroffenen Datensatz oder die Kennzahl, die verwendete Referenz und die Entscheidung. Verwende zum Beispiel „Zahl per SQL bestätigt“ für A und „Katalogversion und Textbeleg geprüft, Zuordnung durch Modell“ für B. Zeige Annahmen, offene Prüffälle mit Grund und den tatsächlichen Auswertungsumfang an. Verwende dabei ausschließlich für den jeweiligen Kanal freigegebene Daten.

## Abnahmetests

- **A · Rechenabweichung.** Der vorhandene Stub-Modelladapter liefert einen plausiblen, aber falschen KPI-Wert. Der SQL-Abgleich erkennt die Abweichung und der Runner hält den Wert zurück.
- **A · Mehrdeutige Definition.** Eine Testfrage mit „verkauft“ liefert je nach KPI-Definition verschiedene Zahlen. Der Runner fragt nach oder weist die konfigurierte Annahme aus, bevor er einen Wert als geprüft ausgibt.
- **B · Ungültige Referenz.** Der Stub liefert einen zulässigen Code mit einem Beleg aus dem falschen Bericht. Der betroffene Fall geht in `review` und unabhängige Fälle bleiben auswertbar.
- **B · Übersehener Defekt.** Eine kleine manuell gelabelte Stichprobe enthält einen Bericht mit zwei Defekten. Vergleiche die Modellzuordnung mit den Labels und erfasse, wenn nur ein Defekt erkannt wird, obwohl dessen Katalog- und Belegprüfung bestanden wurde.
