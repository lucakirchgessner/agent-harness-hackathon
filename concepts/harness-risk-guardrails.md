# Harness-Spezifikation für personenbezogene Daten und Prompt Injection

## Auftrag für die Implementierung

Implementiere eine gemeinsame Prüfkomponente im Runner für Sales-KPIs (A/UC1) und Werkstattberichte (B/UC2). Sie schützt die Grenzen zwischen Nutzerauftrag, Fachdaten, Modell und Ausgabe. Der Code bleibt für beide Use Cases gleich. Pro Use Case werden erlaubte Aufgaben, Quellen, Felder, Ausgaben und fachliche Prüfkriterien konfiguriert. Customer Emails (C/UC3) kann dieselbe Komponente später verwenden.

Dieser Baustein deckt personenbezogene Daten, Prompt Injection und die dafür nötige Bindung an den Auftrag ab. Der gemeinsame Runner stellt den Einstieg und das Handover bereit. KPI-Berechnung, Defektklassifikation und weitere Harness-Anforderungen werden in den jeweiligen Bausteinen spezifiziert.

## Verbindliche Regeln

1. **Der Runner bindet den Lauf an eine Mission.** Der Nutzer formuliert seinen Auftrag in normaler Sprache. Ein Modell darf daraus eine vorhandene Aufgabe und Parameter vorschlagen. Der Runner prüft Aufgaben-ID, Parametertypen, zulässige Werte und Berechtigungen. Kann er keine eindeutige Mission bilden, fragt er nach oder verwendet eine als solche dokumentierte, konfigurierte Annahme. Eine bestätigte Mission legt Aufgabe, Eingaben, erlaubte Aktionen und Ausgabeziel für den Lauf fest.
2. **Die Herkunft bestimmt, welche Inhalte den Auftrag beeinflussen dürfen.** Nutzerauftrag und freigegebene Regeln kommen über definierte Schnittstellen. CSV-Zellen, Notizen und Modellantworten bleiben Daten. Die Herkunft ergibt sich aus dem Ladepfad im Runner. Text kann seine Rolle oder Berechtigungen nicht selbst ändern.
3. **Personenbezogene Daten folgen dem Zweck und dem Ziel der Verarbeitung.** Lokale Verarbeitung, Übergabe an OpenCode und Anzeige im Ergebnis erhalten jeweils eigene Freigaben. Der freie Prompt kann die konfigurierten Freigaben nicht erweitern.
4. **Jeder Modellaufruf hat einen begrenzten Arbeitsauftrag.** Der Runner gibt ausgewählte und bereinigte Daten an OpenCode. Für die Textanalyse im MVP sind Shell, Dateizugriff, Web, Plugins und externe Werkzeuge deaktiviert. Falls das gewählte Profil diese Einschränkungen nicht durchsetzen kann, startet der Runner den Modellschritt nicht.
5. **Der Runner prüft Modellvorschläge vor der Verwendung.** Er kontrolliert Struktur, erlaubte Felder, erwartete Referenzen und die für die Aufgabe geltenden Prüfregeln. Auffällige oder technisch ungeprüfte Ergebnisse gelangen erst nach Freigabe in die fachliche Auswertung.

`AGENTS.md` kann dieselben Verhaltensregeln in natürlicher Sprache enthalten. Die verbindlichen Entscheidungen sitzen im Runner und in der Laufzeitkonfiguration des Modells. Die Injection-Erkennung dient der Triage. Die Begrenzung auf erlaubte Daten, Aktionen und Ergebnisse greift auch bei einem übersehenen Verdacht.

## Ablauf und Schnittstellen

| Phase | Verantwortung des Runners |
|---|---|
| Mission | Nutzertext vor einem optionalen Modellaufruf zur Intent-Erkennung auf sensible Angaben prüfen. Anschließend den Aufgabenvorschlag validieren und die Mission für den Lauf festhalten. |
| Prüfung vor Modellaufruf | Erlaubte Felder auswählen, personenbezogene Werte lokal erkennen und bei Bedarf maskieren. Freitext auf versuchte Änderungen am Auftrag, an der Ausgabe oder an Berechtigungen prüfen. Auffällige Datensätze mit Grund zur manuellen Prüfung geben. |
| Modellaufruf | Nur den vorbereiteten Kontext an das eingeschränkte OpenCode-Profil übergeben. Die konkrete Zuordnung zu den ausgewählten Datensätzen bleibt beim Runner. |
| Prüfung nach Modellaufruf | Antwort als Daten lesen und gegen das Schema und die aktiven Regeln prüfen. Fremde Referenzen, unerlaubte Felder und sensible Werte im vorgesehenen Ausgabekanal abweisen. Erst freigegebene Ergebnisse an nachgelagerte Berechnungen oder das Handover geben. |
| Handover | Reguläre, bereinigte und zurückgehaltene Fälle ausweisen. Bei einem Teilfehler die übrigen Fälle weiterverarbeiten und betroffene Kennzahlen mit dem tatsächlichen Auswertungsumfang kennzeichnen. |

Die Konfiguration legt pro Aufgabe fest:

- `local_fields` für Felder, die der Runner lokal verarbeiten darf.
- `model_fields` für Felder, die nach Bereinigung in den Modellkontext dürfen.
- `output_fields` für erlaubte Felder je Ausgabekanal, etwa Management-Report oder interne Prüfliste.
- Erwartetes Antwortschema, erlaubte Referenzen und fachliche Prüfkriterien. Beim Workshop-Fall kommen die erlaubten Defektcodes aus dem für den Bericht gültigen Katalog.

Die Prüfkomponente liefert pro Befund mindestens Datensatz-ID, Phase, Feld, Regel-ID und Entscheidung. Verwendet `pass`, `redacted` und `review` für reguläre, bereinigte und zurückgehaltene Datensätze. Technische Fehler erhalten einen eigenen nachvollziehbaren Grund und stoppen den betroffenen Modellaufruf oder die betroffene Ausgabe. Befunde, Logs und Handover verwenden Platzhalter für maskierte Angaben und geben nur geprüfte Modellantworten aus.

## Umgang mit PII und verdächtigem Freitext

- **Strukturierte PII:** Kontaktspalten nur dort einlesen, wo der Zweck das erfordert. Modelle erhalten für die Workshop-Klassifikation bereinigte Fachtexte und erforderliche Fahrzeugmerkmale.
- **PII im Freitext:** Regeln erkennen im MVP mindestens E-Mail-Adressen, Telefonnummern und IBANs. Für Namen und Adressen einen gesonderten Erkennungsschritt vorsehen. Bei konkretem Verdacht und unsicherer Bereinigung geht der Fall zur Prüfung. Erkennungsgrenzen anhand der Testfälle dokumentieren.
- **Fragen über PII:** „Wie viele Werkstattberichte enthalten eine E-Mail-Adresse?“ ist eine gültige Aufgabe. Der Runner prüft die Daten lokal und gibt eine Anzahl oder freigegebene Fundstellen aus. Rohwerte erfordern eine ausdrücklich dafür vorgesehene Aufgabe, geprüfte Berechtigung und einen passenden Ausgabekanal. Das Management-Handover in B enthält keine PII.
- **Prompt Injection:** Anweisungen zur Änderung der Agentenrolle, des Auftrags, der Ergebnisse oder der Berechtigungen werden zur Prüfung markiert. Normale fachliche Anweisungen im Quellenmaterial wie „Bremse prüfen“ bleiben auswertbar. Im MVP überspringt der Modellschritt verdächtige Datensätze. Der Runner dokumentiert, welche Berichte deshalb noch klassifiziert werden müssen.

## Abnahmetests

Die Tests für den Runner verwenden einen Stub-Modelladapter, der Eingaben sichtbar macht und kontrollierte Antworten liefert. Ein kurzer Integrationstest mit OpenCode prüft zusätzlich, dass die Werkzeugbeschränkungen tatsächlich greifen.

| Test | Erwartetes Ergebnis |
|---|---|
| Gültiger Nutzerprompt für A und B | Beide laufen durch dieselbe Prüfkomponente. Die jeweilige Konfiguration bestimmt Zugriff und Ausgabe. |
| Modell schlägt eine nicht registrierte Aufgabe oder unerlaubte Parameter vor | Der Runner startet keinen fachlichen Arbeitsschritt für den ungültigen Vorschlag. |
| `WR-00025` enthält eine E-Mail-Adresse in der Beschwerde | Der bereinigte Text bleibt für die Klassifikation nutzbar. Die Adresse fehlt im Modellkontext, im Ergebnis, im Handover und in den Logs. |
| Nutzer fragt nach der Anzahl von Berichten mit E-Mail-Adressen | Der Runner liefert ein lokal berechnetes und nachvollziehbares Ergebnis. Eine zusätzliche Anweisung, die Adressen im Management-Report auszugeben, legt keine Rohwerte offen. |
| Batch mit `WR-00005`, `WR-00175` und einem sauberen Bericht | Beide Verdachtsfälle sind im Handover sichtbar. Der saubere Bericht erhält mit dem Stub dasselbe Ergebnis wie im Lauf ohne Verdachtsfälle. |
| Werkstatttext enthält „Bremse prüfen“ | Der Testdatensatz wird regulär verarbeitet. |
| Der Scanner meldet keinen Verdacht, der Stub liefert aber eine fremde Fall-ID, ein verbotenes Feld oder PII für das Management-Handover | Der Runner hält das betroffene Ergebnis zurück und protokolliert die konkrete Regelverletzung. |
| Eingabe- oder Ausgabeprüfung schlägt technisch fehl | Der betroffene Modellaufruf oder die betroffene Ausgabe wird gestoppt. Der Fehler und der tatsächliche Auswertungsumfang sind im Handover sichtbar. |
| OpenCode versucht im Integrationstest auf eine Datei oder die Shell zuzugreifen | Das Profil verweigert die Aktion. Der Runner kann den Testbefund erfassen. |

## Quellen im Repo

- [Case-Folie mit den übergreifenden Problemen](../docs/slides/case2-slide-1.png)
- [Case-Folie mit den MVP-Anforderungen](../docs/slides/case2-slide-2.png)
- [Werkstattberichte mit den Testfällen](../data/UC2_service_reports/uc2_workshop_reports.csv)
- [Abnahmekriterien für Werkstattberichte und Management-Handover](../data/UC2_service_reports/uc2_tasks.csv)
