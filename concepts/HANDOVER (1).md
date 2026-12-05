# Harness-Spezifikation für das Handover

## Auftrag für die Implementierung

Implementiere eine gemeinsame Handover-Komponente im Runner für Sales-KPIs (A/UC1) und Werkstattberichte (B/UC2). Sie übergibt dem Menschen am Ende eines Laufs das Ergebnis so, dass er Verantwortung dafür übernehmen kann: die Antwort im Fokus, jede Aussage auf Klick bis zur Quelle nachprüfbar, Annahmen und offene Punkte sichtbar. Der Code bleibt für beide Use Cases gleich. Pro Use Case werden Ergebnisfelder, Ausgabekanäle, Prüfkriterien und Darstellungstexte konfiguriert. Customer Emails (C/UC3) kann dieselbe Komponente später verwenden.

Dieser Baustein deckt die Rückfragen vor dem Lauf, die Ergebnisdarstellung, die Nachweise, die Annahmen und den Export ab. Mission, Prüfkomponente für PII und Prompt Injection, KPI-Berechnung und Defektklassifikation liefern ihre Ergebnisse an das Handover und werden in den jeweiligen Bausteinen spezifiziert.

## Leitidee

Ein Mensch soll Verantwortung für ein KI-Ergebnis übernehmen können. Dafür braucht er nicht alle Details, sondern die Antwort plus die Möglichkeit, jederzeit nachzuprüfen, woher sie kommt. Gefragt wird nur, wenn es das Ergebnis wirklich ändert.

## Verbindliche Regeln

1. **Wesentliche Unklarheiten werden vor dem Lauf geklärt.** Ändert eine Unklarheit mindestens ein Ergebnis wesentlich, stellt der Runner vor dem fachlichen Arbeitsschritt eine Rückfrage mit festen Optionen. Was als wesentlich gilt, legt die Konfiguration fest. Beispiel A: „Absatz mit oder ohne Vorführwagen“ betrifft 5 von 10 Antworten und ist daher eine Rückfrage.
2. **Unwesentliche Unklarheiten werden zu offengelegten Annahmen.** Der Runner wählt die konfigurierte Standardannahme, markiert jedes betroffene Ergebnis und listet die Annahme am Ende mit der Möglichkeit, sie zu ändern. Still getroffene Entscheidungen sind nicht zulässig.
3. **Jede Aussage hat einen Nachweis.** Ein Ergebnis gelangt nur mit Quelle (Datei, Datensatz-IDs, Filter, Definition) und Rechen- oder Begründungsweg ins Handover. Fehlt der Nachweis, erhält es den Status `problem`.
4. **Der Status kommt aus der Prüfung, nicht aus dem Modell.** `verified` erfordert, dass alle Akzeptanzkriterien im Prüfschritt bestanden sind. `assumption` kennzeichnet Ergebnisse, die von einer offengelegten Annahme abhängen. `problem` kennzeichnet nicht erfüllte Kriterien, zurückgehaltene Datensätze oder Eskalationen.
5. **Entscheidungen des Menschen werden Wissen.** Beantwortete Rückfragen und geänderte Annahmen schreibt der Runner mit Datum, Use Case und Begründung in `knowledge/decisions.md`. Spätere Läufe übernehmen sie, ohne erneut zu fragen.
6. **Das Handover zeigt nur freigegebene Inhalte.** Es übernimmt ausschließlich Ergebnisse, die die Prüfung nach dem Modellaufruf bestanden haben, und nur die für den Ausgabekanal erlaubten Felder. Maskierte Angaben bleiben Platzhalter.

## Ablauf und Schnittstellen

| Phase | Verantwortung des Runners |
|---|---|
| Rückfrage | Unklarheiten aus der Mission gegen `knowledge/decisions.md` abgleichen. Verbleibende wesentliche Unklarheiten als Rückfrage mit Optionen und betroffenen Ergebnissen ausgeben und den Lauf bis zur Antwort anhalten. |
| Ergebnissammlung | Ergebnisse, Nachweise, Prüfergebnisse und Befunde der vorgelagerten Bausteine einsammeln. Jedem Ergebnis einen Status und die betroffenen Annahmen zuordnen. |
| Darstellung | Pro Ergebnis die Antwort groß mit dezentem Statuspunkt zeigen. „Woher?“ und „Wie?“ klappen unter der Antwort auf. Sonst bleibt die Ansicht frei von Details. |
| Annahmen | Alle Annahmen am Ende als kurze Liste mit „Ändern?“. Eine Änderung startet die Neuberechnung der betroffenen Ergebnisse und speichert die Entscheidung. |
| Details & Export | Hinter einem dezenten Link: gefundene Fallen mit Umgang, Protokoll als verständliche Geschichte und als technisches Log, Kosten, Dauer, Modell, Config-Version. Export als Markdown, JSON und druckbares PDF. |

Die Konfiguration legt pro Use Case fest:

- `blocking_rules` für Unklarheiten, die vor dem Lauf eine Rückfrage auslösen, mit Optionen und betroffenen Ergebnissen.
- `default_assumptions` für unwesentliche Unklarheiten mit Standardwert und Begründung.
- `result_fields` je Ausgabekanal, etwa Management-Ansicht oder Expertenansicht.
- `evidence` für die Pflichtangaben eines Nachweises (Quelle, IDs, Filter, Definition).
- Texte für die Darstellung, etwa Bezeichnungen der Ergebnisse.

Die Komponente schreibt `runs/<run>/handover.json` und `runs/<run>/handover.md`. Jedes Ergebnis enthält mindestens Ergebnis-ID, Frage, Antwort, Status, Quelle, Weg und Annahmen-IDs.

```json
{
  "summary": {"verified": 7, "assumption": 2, "problem": 1},
  "blocking_questions": [
    {"id": "Q-absatz", "question": "Absatz mit oder ohne Vorführwagen?", "options": ["mit", "ohne"], "affects": ["Q01", "Q04", "Q05", "Q09", "Q12"]}
  ],
  "results": [
    {
      "id": "Q06",
      "question": "Netto-Umsatz Markt B Q3 2026 in EUR (Mio)?",
      "answer": "812,4 Mio €",
      "status": "assumption",
      "source": {"files": ["uc1_deliveries_invoices.csv", "uc1_fx_rates.csv"], "record_ids": ["…"], "filters": "market=B, invoice_date in Q3 2026, doc_type=invoice", "definition": "Umsatz = netto"},
      "how": ["Rechnungen Markt B Q3 geladen", "37 Duplikate entfernt", "Gutschriften abgezogen", "mit Monatskurs in EUR umgerechnet"],
      "assumptions": ["A-netto"]
    }
  ],
  "assumptions": [{"id": "A-netto", "text": "Umsatz = netto", "changeable": true}],
  "details": {"traps": [], "log": "runs/<run>/log.jsonl", "cost_eur": 0.18, "duration_s": 42, "model": "…", "config_version": "…"}
}
```

## Darstellung

- **Ergebnis im Fokus:** Antwort groß und klar, ein dezenter Statuspunkt, viel Weißraum, keine Dashboards.
- **Nachprüfen auf Klick:** „Woher?“ zeigt Datei, Datenzeilen, Filter und Definition. „Wie?“ zeigt den Weg in Alltagssprache, der Code ist optional aufklappbar.
- **Annahmen am Ende:** z. B. „Annahme: Umsatz = netto. Ändern?“
- **Details nur auf Wunsch:** ein dezenter Link „Details & Export“.
- **Design:** schlicht und hochwertig, Schwarz, Weiß und Silbergrau, feine Schrift.

## Abnahmetests

Die Tests verwenden einen Stub-Modelladapter mit kontrollierten Antworten und vorbereiteten Prüfergebnissen.

| Test | Erwartetes Ergebnis |
|---|---|
| Lauf für A und B | Beide erzeugen ihr Handover über dieselbe Komponente. Die Konfiguration bestimmt Felder und Texte. |
| Frage mit Unklarheit „Absatz mit oder ohne Vorführwagen“ | Der Runner stellt die Rückfrage vor dem Lauf und nennt die betroffenen Ergebnisse. Ohne Antwort startet kein fachlicher Arbeitsschritt. |
| Rückfrage wurde in einem früheren Lauf beantwortet | Der Runner fragt nicht erneut und verweist im Nachweis auf die gespeicherte Entscheidung. |
| Unklarheit „Umsatz brutto oder netto“ ohne Eintrag in `blocking_rules` | Der Runner nutzt die Standardannahme, markiert Q06 als `assumption` und listet die Annahme am Ende. |
| Nutzer ändert die Annahme auf „brutto“ | Nur die betroffenen Ergebnisse werden neu berechnet. Die Entscheidung steht in `knowledge/decisions.md`. |
| Modell liefert ein Ergebnis ohne Quelle | Das Ergebnis erhält den Status `problem` und wird nicht als verifiziert ausgegeben. |
| Prüfschritt meldet ein nicht erfülltes Akzeptanzkriterium | Das Ergebnis erhält den Status `problem` mit dem verletzten Kriterium. |
| Werkstattbericht mit maskierter E-Mail-Adresse oder zurückgehaltenem Verdachtsfall | Das Management-Handover zeigt keine Rohwerte. Der zurückgehaltene Fall erscheint als offener Punkt. |
| Export als Markdown, JSON und PDF | Alle Exporte enthalten dieselben Ergebnisse, Nachweise, Annahmen und offenen Punkte. |

## Quellen im Repo

- [Case-Folie mit den übergreifenden Problemen](../docs/slides/case2-slide-1.png)
- [Case-Folie mit den MVP-Anforderungen](../docs/slides/case2-slide-2.png)
- [Fragen und Abnahmekriterien Sales-KPIs](../data/UC1_sales_kpis/uc1_tasks.csv)
- [Abnahmekriterien für Werkstattberichte und Management-Handover](../data/UC2_service_reports/uc2_tasks.csv)
