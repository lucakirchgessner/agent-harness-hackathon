# Prompt für die Umsetzung des Prototyps

Diesen Text in eine neue Claude-Code-Konversation im Repo-Ordner kopieren.

---

Du baust den ersten lauffähigen Prototyp unseres Hackathon-Projekts: einen schlanken, use-case-agnostischen Harness für KI-Agenten (Case 2 „Agents Need a Harness“, Mercedes-Benz Vans). Die Abgabe ist heute um 20:00 Uhr. Einfachheit hat Vorrang vor Vollständigkeit.

## 1. Zuerst lesen

Lies diese Dateien vollständig, bevor du Code schreibst:

1. `README.md`: Case, Bewertungskriterien, Daten, Aufgaben
2. `concepts/architecture.md`: **verbindliche Architektur und Team-Entscheidungen (Abschnitt 0)**
3. `concepts/README.md`: gemeinsame Grundsätze und das gemeinsame Befund-Format
4. `concepts/problem-1-mission.md`: Mission, Gate, Rückfragen, Bestätigung
5. `concepts/problem-2-knowledge.md`: Knowledge Base
6. `concepts/harness-checks.md`: fachliche Ergebnisprüfungen
7. `concepts/harness-risk-guardrails.md`: personenbezogene Daten, Prompt Injection
8. `concepts/HANDOVER (1).md`: Handover
9. `data/README.txt` und alle `data/*/uc*_tasks.csv`: Aufgaben und Abnahmekriterien

## 2. Verbindliche Entscheidungen

Wo ein Konzept etwas anderes sagt, gelten diese Entscheidungen:

1. **OpenCode steuert den Lauf.** Es arbeitet die Mission ab und ruft `harness.py` auf. Die Guardrails werden **technisch erzwungen**: zuerst über OpenCode-Permissions in `opencode.jsonc`, und nur wo das nicht reicht über ein kleines Plugin mit Hook. Wenn die Konzepte vom „Runner“ sprechen, ist `harness.py` plus Permissions und Hook gemeint. Ein eigenes Runner-Skript, das OpenCode fernsteuert, baust du nicht.
2. **Ein Use Case ist eine Mission.** Die Mission umfasst alle Aufgaben des Use Cases (UC1: T1-1 bis T1-3). Ergebnisse gibt es je Element (Frage, Bericht, Fall). Eine Rückfrage gilt für alle Elemente, die sie betrifft.
3. **Knowledge und Mission sind Markdown** mit fester, parsebarer Struktur: `knowledge/decisions.md`, `knowledge/learnings.md`, `runs/<run>/mission.md` mit YAML-Frontmatter. Das Format steht in `concepts/architecture.md`, Abschnitt 7. Der Handover ist `handover.md`, dazu `handover.json` mit demselben Inhalt für die UI.
4. **Du legst die Dateiformate fest.** Eine Streamlit-UI wird separat gebaut. Du baust **keine UI**. Liegt beim Start schon UI-Code im Repo, lies ihn und übernimm passende Formate. Sonst gleichen wir später ab.
5. **Git:** Arbeite auf dem Branch `prototype`. Committe in kleinen Schritten mit klaren Messages und pushe regelmäßig. Am Ende öffnest du einen Pull Request nach `main`. Pushe nie direkt auf `main`.
6. **Neu bauen** nach den Konzepten. Es gibt keinen Code, auf dem du aufsetzen musst.
7. **Echtes Modell von Anfang an:** OpenCode mit dem OpenRouter-Key, kein Stub. Die deterministischen Teile (`harness.py`) testest du ohne Modell.

## 3. Was du baust, in dieser Reihenfolge

Halte dich an `concepts/architecture.md`, Abschnitte 3 bis 8. Ein Schritt gilt erst als fertig, wenn sein Kriterium erfüllt ist.

| Schritt | Was | Fertig, wenn |
|---|---|---|
| 0 | Gerüst: `harness.py` (CLI) mit `mission`, `profile`, `sql`, `knowledge`, `check`, `handover`, `scan`; `harness/core.py` mit Kontext, Befund-Format, Trace, Beleg-Log; `usecases/uc1.yaml`; Vorlagen | `mission draft uc1`, `profile` und `handover` erzeugen Dateien für UC1 |
| 1 | `sql`: DuckDB über `data/<uc>/*.csv`, maskiert Personendaten in der Ausgabe, markiert verdächtigen Freitext, schreibt jede Abfrage mit Beleg-ID nach `evidence.jsonl` | Keine Abfrage liefert rohe E-Mail-Adressen, z. B. aus `WR-00025` |
| 2 | OpenCode-Anbindung: `opencode.jsonc` (Agent `harness`, Permissions laut Architektur, Abschnitt 3), `AGENTS.md`, Befehl `/mission`, Guard-Plugin | Direktes Lesen von `data/`, Netzwerk und fremde Shell-Befehle werden von OpenCode tatsächlich verweigert. `mission confirm` und `knowledge add` verlangen eine Freigabe durch den Menschen. |
| 3 | Module `mission.py`, `knowledge.py`, `data_quality.py`, `risk.py`, `cost.py` nach den Konzepten | Jedes Modul liefert Befunde für UC1 im gemeinsamen Format |
| 4 | Ein kompletter UC1-Lauf mit OpenCode | `handover.md` enthält Ergebnisse mit Belegen, gefundene Fallen, Annahmen, offene Punkte, „geprüft / nicht geprüft“ und Kosten |
| 5 | `usecases/uc2.yaml`, kompletter UC2-Lauf | läuft **ohne Code-Änderung** |
| 6 | Knowledge-Demo: UC1 zweimal laufen lassen | Lauf 2 fragt nicht erneut und zitiert die Entscheidung (z. B. „Market nach D-004“) |

Wenn die Zeit knapp wird: Schritte 0 bis 4 sind Pflicht, 5 ist sehr wichtig, 6 ist der Demo-Moment.

## 4. Grenzen

- **Keine use-case-spezifische Logik im Code.** Kein `if usecase == ...`. Was sich zwischen UC1 und UC2 unterscheidet, gehört in `usecases/<uc>.yaml`.
- **Abhängigkeiten:** nur `duckdb` und `pyyaml` (plus TypeScript für das OpenCode-Plugin). Kein Framework, keine Datenbank, kein Webserver.
- **`harness.py` ruft kein Modell auf.** Nur OpenCode spricht mit dem Modell.
- **Personendaten:** Im MVP reichen Regex-Muster für E-Mail, Telefon und IBAN. Namen sind optional.
- **Geheimnisse:** Der OpenRouter-Key kommt aus der Umgebung (`OPENROUTER_API_KEY`) oder aus `.env` (steht in `.gitignore`). Er landet nie in Git, Logs, Handover oder Commit-Messages.
- **Datenordner** `data/` wird nie verändert.
- **OpenCode v2:** Prüfe zuerst die installierte Version (`opencode --version`, `opencode run --help`). Prüfe die Syntax für Permissions und Plugins in der offiziellen Doku (opencode.ai/docs). Viele Beispiele im Netz zeigen noch die alte v1-Syntax.

## 5. Was du fragst statt selbst zu entscheiden

Halte an und frag, wenn:
- zwei Konzepte sich widersprechen und Abschnitt 2 oben die Frage nicht klärt
- OpenCode eine Guardrail aus `concepts/architecture.md`, Abschnitt 3 nicht erzwingen kann. Schlag dann eine Alternative vor.
- du ein Modell über OpenRouter wählen musst. Nenne Vorschlag und Kosten.
- ein Schritt deutlich länger dauert als geplant

Fachliche Unklarheiten in den Daten (z. B. welche Market-Definition gilt) entscheidest du **nicht** selbst. Sie sollen als Rückfrage oder Annahme im Harness landen, genau dafür bauen wir ihn.

## 6. Abschlussbericht

Melde am Ende:
- was funktioniert, belegt mit dem Befehl und der erzeugten Datei
- was nicht funktioniert oder nicht geprüft ist
- wo du von den Konzepten abgewichen bist, und warum
- welche Dateiformate die UI lesen und schreiben soll (Pfade und Felder), damit wir sie abgleichen können
- den Link zum Pull Request
