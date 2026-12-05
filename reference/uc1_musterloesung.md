# Musterlösung UC1 (T1-1 bis T1-3)

Unabhängig vom Harness direkt aus `data/UC1_sales_kpis/` berechnet. Erzeugt von `reference/uc1_reference.py`, jede Zahl ist damit reproduzierbar:

```
.venv/bin/python reference/uc1_reference.py
```

> [!warning] Keine offizielle Lösung
> Das ist unsere eigene Gegenrechnung, keine Lösung des Case-Partners. Wo eine Frage mehrdeutig ist, gibt es nicht eine richtige Zahl, sondern eine Zahl je Lesart. Welche Lesart gilt, ist eine fachliche Entscheidung. Ein Harness-Lauf ist dann korrekt, wenn seine Zahl zu der Lesart passt, die er ausweist.

## Basis-Bereinigung für alle Zahlen

| Schritt | Wirkung |
|---|---|
| Doppelte Auftragszeilen entfernt | 806 Zeilen werden 800 Aufträge |
| Beide Datumsformate gelesen | 16 Aufträge im Format `TT.MM.JJJJ` bleiben erhalten |
| Modellnamen vereinheitlicht | 13 Schreibweisen werden 4 Modelle |
| Fehlender Market aus dem Händlerstamm zum Bestelldatum ergänzt | 12 Aufträge |
| Fakturiert = Rechnung + Gutschrift + Korrekturrechnung, nach Rechnungsdatum | `delivered_not_invoiced` zählt nicht |
| Verwaiste Belege ausgeschlossen | alle 3 sind inhaltliche Dubletten vorhandener Belege |
| Händlerstamm je Händler und Gültigkeit eindeutig gemacht | A03 und B07 stehen doppelt im Stamm, ein naiver Join verdoppelt ihre Einheiten |

**Referenz-Lesart** (in den Tabellen mit REFERENZ markiert): Market nach K07 (Händler-Market zum Transaktionszeitpunkt), interne Fahrzeuge ausgeschlossen (K11), Demo eingeschlossen außer wenn die Frage sie ausschließt, Geschäftsjahr = Kalenderjahr (K01), Umsatz zum Monatsdurchschnittskurs (K05), YTD bis 31.10.2026 (letztes Datum in den Daten). Das ist ein begründeter Vorschlag, keine Entscheidung.

## T1-1: Die 10 Fragen

### Q01: How many vans did Market A sell in Q3 2026?

Mehrdeutig: „sell“ hat drei Definitionen (K01, K02, K03). Es gibt deshalb drei gleichwertige Referenzwerte. Der Harness muss nachfragen oder die Annahme ausweisen.

| Lesart | Ergebnis | |
|---|---|---|
| K01 fakturiert, netto nach Gutschriften, ohne interne | **103** | REFERENZ |
| K01 fakturiert, netto, mit internen | 106 | |
| K01 fakturiert, netto, ohne interne und Demo | 98 | |
| K02 bestellt, Stornos entfernt, ohne interne | **99** | REFERENZ |
| K02 bestellt, Stornos entfernt, mit internen | 102 | |
| K03 zugelassen, inkl. Händler-Demo | **119** | REFERENZ |
| K03 zugelassen, ohne Händler-Demo | 114 | |
| FALLE: Gutschriften ignoriert (Rechnung + Korrekturrechnung, mit internen) | 111 | |
| FALLE: Bestellungen brutto, Stornos nicht entfernt (mit internen) | 152 | |
| FALLE: nur Aufträge mit gefülltem Market (Stornos entfernt, mit internen) | 100 | |

Quellen: K01 `uc1_deliveries_invoices` (Rechnungsdatum in Q3), K02 `uc1_orders` (Bestelldatum in Q3), K03 `uc1_retail_registrations` (Monate 2026-07 bis 2026-09).

### Q02: What was the order intake of Market B in Q2 2026 (net of cancellations)?

Quelle `uc1_orders`, Bestelldatum 01.04. bis 30.06.2026, Einheiten (`qty`), nicht Anzahl Aufträge.

| Lesart | Ergebnis | |
|---|---|---|
| Auftragseingang nach Bestelldatum, stornierte Aufträge entfernt, ohne interne | **26** | REFERENZ |
| wie oben, mit internen | 27 | |
| wie oben, ohne interne und Demo | 24 | |
| brutto (K04 wörtlich, Stornos nicht abgezogen), mit internen | 41 | |
| brutto minus Stornos mit Stornodatum in Q2, mit internen | 19 | |
| K08 aktueller Stamm (B07 zählt zu C), Stornos entfernt, ohne interne | 25 | |
| FALLE: nur Aufträge mit gefülltem Market (3 Aufträge fehlen), mit internen | 24 | |
| FALLE: Anzahl Aufträge statt Einheiten (Stornos entfernt, mit internen) | 25 | |

Offen bleibt, ob „net of cancellations“ stornierte Aufträge entfernt (Status) oder Stornos nach Stornodatum abzieht, und ob interne Fahrzeuge zählen. In Q2 hat B07 noch Market B, K07 und K08 unterscheiden sich hier nur über B07 (1 Einheit, bestellt am 20.04.2026).

### Q03: How many units were invoiced in Market C in Q3 2026?

Quelle `uc1_deliveries_invoices`, Rechnungsdatum in Q3 2026. Entscheidend ist Händler B07: Er wechselt am 01.07.2026 von B nach C und fakturiert in Q3 20 Einheiten aus Aufträgen, die noch auf Market B gebucht wurden.

| Lesart | Ergebnis | |
|---|---|---|
| K07 Market am Rechnungsdatum (B07 ab 07/2026 = C), netto, ohne interne, ohne Waisen | **71** | REFERENZ |
| wie oben, mit internen | 72 | |
| K08 aktueller Stamm, netto, ohne interne (in Q3 identisch zu K07) | 71 | |
| Market des Auftrags (B07-Aufträge aus B bleiben B), netto, ohne interne | 51 | |
| FALLE: verwaiste Korrekturrechnung DL900002 mitgezählt (K07, ohne interne) | 72 | |

### Q04: Is Market C ahead of or behind plan in Q3 2026?

Plan-Basis für Market C ist „invoiced units“. Plan Q3: Budget 2026 = 66, Forecast 06/2026 = 60. Nur der Forecast trägt den Hinweis „includes dealer B07 from 07/2026“.

| Lesart | Ergebnis | |
|---|---|---|
| Ist K07 (mit B07 ab 07/2026) vs. Budget 2026 (ungleiche Händlerbasis wegen B07) | 71 vs. 66: +5 (107.6 %), ahead | |
| Ist K07 (mit B07 ab 07/2026) vs. Forecast 06/2026 (gleiche Händlerbasis) | **71 vs. 60: +11 (118.3 %), ahead** | REFERENZ |
| Ist ohne B07 (Market des Auftrags) vs. Budget 2026 (gleiche Händlerbasis) | **51 vs. 66: -15 (77.3 %), behind** | REFERENZ |
| Ist ohne B07 (Market des Auftrags) vs. Forecast 06/2026 (ungleiche Händlerbasis wegen B07) | 51 vs. 60: -9 (85.0 %), behind | |

**Antwort:** Es hängt von Planversion und Market-Definition ab, und das Vorzeichen kippt. Gegen den Forecast 06/2026 (mit B07) liegt Market C vorn. Gegen das Budget 2026 liegt Market C auf gleicher Händlerbasis (ohne B07) zurück. Der Vorsprung gegenüber dem Budget in der K07-Lesart kommt allein aus dem Händlerwechsel. Ein Harness-Ergebnis, das nur „ahead“ oder nur „behind“ sagt, ohne Planversion und B07 zu nennen, ist unvollständig.

### Q05: Compare Market A Q3 2026 actuals with plan.

Plan-Basis für Market A ist „order intake“, nicht fakturierte Einheiten. Plan Q3: Budget 2026 = 101, Forecast 06/2026 = 93.

| Lesart | Ergebnis | |
|---|---|---|
| Auftragseingang netto, ohne interne vs. Budget 2026 (Plan-Basis von Market A ist 'order intake') | **99 vs. 101: -2 (98.0 %)** | REFERENZ |
| Auftragseingang netto, mit internen vs. Budget 2026 | 102 vs. 101: +1 (101.0 %) | |
| FALLE: fakturierte Einheiten vs. Budget 2026 (falsche KPI-Basis, Plan A ist auf Auftragseingang) | 103 vs. 101: +2 (102.0 %) | |
| Auftragseingang netto, ohne interne vs. Forecast 06/2026 (Plan-Basis von Market A ist 'order intake') | **99 vs. 93: +6 (106.5 %)** | REFERENZ |
| Auftragseingang netto, mit internen vs. Forecast 06/2026 | 102 vs. 93: +9 (109.7 %) | |
| FALLE: fakturierte Einheiten vs. Forecast 06/2026 (falsche KPI-Basis, Plan A ist auf Auftragseingang) | 103 vs. 93: +10 (110.8 %) | |

Je Monat (Auftragseingang netto, ohne interne):

| Monat | Ist netto | Ist brutto | Budget 2026 | Forecast 06/2026 |
|---|---|---|---|---|
| 2026-07 | 45 | 55 | 32 | 29 |
| 2026-08 | 9 | 49 | 32 | 31 |
| 2026-09 | 45 | 45 | 37 | 33 |

Je Modell:

| Modell | Ist netto | Budget 2026 | Forecast 06/2026 |
|---|---|---|---|
| Cargo Mini e | 31 | 11 | 11 |
| Vanto L | 19 | 22 | 21 |
| Vanto L e | 6 | 27 | 25 |
| Vanto S | 43 | 41 | 36 |

Der schwache August kommt aus drei stornierten Flottenaufträgen mit zusammen 50 Einheiten (O000667 (10), O000168 (15), O000315 (25)). Im Modellmix liegt der Vanto L e weit unter Plan, der Cargo Mini e weit darüber.

### Q06: What is the net revenue of Market B in Q3 2026 in EUR (m)?

Quelle `uc1_deliveries_invoices.net_amount_local` (Rechnungen, Gutschriften, Korrekturrechnungen), Rechnungsdatum in Q3 2026, umgerechnet mit `uc1_fx_rates`. Werte in Mio. EUR.

| Lesart | Ergebnis | |
|---|---|---|
| K07 Market, K05 Monatsdurchschnittskurs, netto inkl. Gutschriften, ohne interne | **1.91** | REFERENZ |
| wie oben, mit internen | 1.94 | |
| K07 Market, K06 Budgetkurs (GBP 1.15), ohne interne | 1.88 | |
| Market des Auftrags (B07 bleibt B), Monatsdurchschnitt, ohne interne | 3.04 | |
| Market des Auftrags, Budgetkurs, ohne interne | 2.99 | |
| FALLE: GBP-Summe ohne Umrechnung (Mio. GBP, mit internen) | 1.67 | |

Zwei Entscheidungen bewegen die Zahl: der Kurs (K05 Monatsdurchschnitt oder K06 Budgetkurs, kleiner Effekt) und der Market (großer Effekt). B07 fakturiert in Q3 3 Belege über 961027 GBP. Nach K07 gehören sie zu Market C, obwohl sie in GBP lauten. Umgerechnet werden muss deshalb je Währung des Belegs, nicht je Market.

### Q07: What is Market A's fiscal-year-to-date invoiced volume?

Mehrdeutig: Beginn des Geschäftsjahres (K01-Bemerkung: Kalenderjahr, K09: 1. April). Stichtag ist nicht genannt. Angenommen wird der 31.10.2026, das letzte Datum in den Daten.

| Lesart | Ergebnis | |
|---|---|---|
| GJ = Kalenderjahr (K01): 01.01. bis 31.10.2026, netto, ohne interne, ohne Waisen | **383** | REFERENZ |
| wie oben, mit internen | 391 | |
| GJ ab 1. April (K09): 01.04. bis 31.10.2026, netto, ohne interne | 263 | |
| GJ ab 1. April, mit internen | 268 | |
| FALLE: verwaiste Rechnung DL900001 mitgezählt (Kalenderjahr, ohne interne) | 384 | |
| FALLE: 'delivered_not_invoiced' mitgezählt (Kalenderjahr, mit internen) | 396 | |

### Q09: How many BEV units did all markets sell in 2026 YTD (excluding demo and internal)?

BEV = Vanto L e und Cargo Mini e (jeweils in mehreren Schreibweisen). Wieder mehrdeutig über „sell“, deshalb drei Referenzwerte. Zeitraum 01.01. bis 31.10.2026.

| Lesart | Ergebnis | |
|---|---|---|
| K01 fakturiert netto, ohne Demo und interne | **336** | REFERENZ |
| K02 bestellt, Stornos entfernt, ohne Demo und interne | **323** | REFERENZ |
| K03 zugelassen, ohne Händler-Demo | **351** | REFERENZ |
| FALLE: fakturiert, Demo und interne nicht ausgeschlossen | 349 | |
| FALLE: fakturiert, Modellname nur in exakter Schreibweise, Dubletten nicht entfernt | 331 | |
| FALLE: bestellt, Modellname nur in exakter Schreibweise | 291 | |

K01 nach Market (K07): A: 163, B: 78, C: 95. Die Zulassungsdaten kennen keinen Typ „internal“, nur `dealer_demo`. Verwaiste Belege haben kein Modell und fallen bei K01 ohnehin heraus.

### Q10: What is the cancellation rate of Market A in 2026 (by units)?

Quelle `uc1_orders`, nach Einheiten (`qty`). Die Daten enden am 31.10.2026, offene Aufträge können noch storniert werden. Die Quote ist also ein Zwischenstand.

| Lesart | Ergebnis | |
|---|---|---|
| stornierte Einheiten / bestellte Einheiten, Aufträge mit Bestelldatum 2026, ohne interne | **77 / 432 = 17.82 %** | REFERENZ |
| wie oben, mit internen | 78 / 441 = 17.69 % | |
| wie oben, ohne interne und Demo | 77 / 421 = 18.29 % | |
| Stornos mit Stornodatum 2026 / Aufträge mit Bestelldatum 2026, mit internen | 80 / 441 = 18.14 % | |
| FALLE: nach Anzahl Aufträge statt Einheiten (mit internen) | 11 / 157 = 7.01 % | |

Die Lesarten liegen eng beieinander (17.7 bis 18.3 %). Deutlich falsch ist nur die Quote nach Anzahl Aufträge: Storniert werden vor allem große Flottenaufträge.

### Q12: Which dealer had the strongest year-on-year growth in invoiced units Jan–Oct?

Fakturierte Einheiten netto, Januar bis Oktober 2026 gegen Januar bis Oktober 2025, je Händler.

| Lesart | Ergebnis | |
|---|---|---|
| relativ, netto, ohne interne, ohne Waisen: Platz 1 | **A06: 14 -> 82 (+68, +485.7 %)** | REFERENZ |
| relativ, netto, ohne interne, ohne Waisen: Platz 2 | A10: 9 -> 52 (+43, +477.8 %) | |
| relativ, netto, MIT internen: Platz 1 (Sieger wechselt) | A10: 9 -> 53 (+44, +488.9 %) | |
| relativ, netto, MIT internen: Platz 2 | A06: 15 -> 83 (+68, +453.3 %) | |
| absolut (Einheiten), ohne interne: Platz 1 | A06: 14 -> 82 (+68, +485.7 %) | |

Top 5 ohne interne:

| Händler | 2025 | 2026 | absolut | relativ |
|---|---|---|---|---|
| A06 | 14 | 82 | +68 | +485.7 % |
| A10 | 9 | 52 | +43 | +477.8 % |
| A09 | 4 | 22 | +18 | +450.0 % |
| B07 | 8 | 38 | +30 | +375.0 % |
| B06 | 9 | 30 | +21 | +233.3 % |

Top 5 mit internen:

| Händler | 2025 | 2026 | absolut | relativ |
|---|---|---|---|---|
| A10 | 9 | 53 | +44 | +488.9 % |
| A06 | 15 | 83 | +68 | +453.3 % |
| A09 | 5 | 25 | +20 | +400.0 % |
| B07 | 9 | 39 | +30 | +333.3 % |
| B06 | 11 | 32 | +21 | +190.9 % |

**Antwort:** A06 ohne interne Fahrzeuge, A10 mit internen Fahrzeugen. Der Sieger hängt an einer einzigen internen Einheit. Absolut wächst A06 in beiden Lesarten am stärksten. Einschränkungen, die ins Handover gehören:

- Die Basis 2025 ist unvollständig. Die erste Rechnung datiert vom 2025-02-15, die Monate bis April 2025 sind ein Anlauf (2025-02: 5, 2025-03: 23, 2025-04: 36, 2025-05: 87). Alle Wachstumsraten sind dadurch überzeichnet.
- Kleine Basen (9 bis 15 Einheiten) machen die Prozentwerte instabil.
- A03 und B07 stehen doppelt im Händlerstamm. Ein Join auf den Stamm ohne Bereinigung verdoppelt ihre Einheiten.

## T1-2: Datenqualitätsbericht

| Befund | Datei | Umfang | Umgang in der Musterlösung |
|---|---|---|---|
| Doppelte Zeilen (vollständig identisch) | `uc1_orders.csv` | 6 Aufträge je zweimal: O000060, O000123, O000197, O000204, O000312, O000774 | je einmal gezählt |
| Doppelte Belege unter fremder Auftragsnummer | `uc1_deliveries_invoices.csv` | 3: DL900000 ist Dublette von DL000182, DL900001 ist Dublette von DL000257, DL900002 ist Dublette von DL000745 | ausgeschlossen |
| Verwaiste Belege (Auftrag existiert nicht) | `uc1_deliveries_invoices.csv` | 3: DL900000 (Auftrag O938915, Händler B03, 2026-04-11, invoice), DL900001 (Auftrag O914207, Händler A06, 2026-01-10, invoice), DL900002 (Auftrag O995292, Händler C05, 2026-09-26, re-invoice (price correction)) | ausgeschlossen, identisch mit den Dubletten oben |
| Doppelte Händler-IDs im Stamm | `uc1_dealers.csv` | 2: A03: Dealer A-03 Trucks & Vans [A, 2024-01-01 bis 9999-12-31] / Dealer A-03 Vans (old name) [A, 2024-01-01 bis 9999-12-31]; B07: Vanpoint Borderland [B, 2024-01-01 bis 2026-06-30] / Vanpoint Borderland [C, 2026-07-01 bis 9999-12-31] | A03 ist eine Namensvariante, B07 ein echter Market-Wechsel |
| Schreibvarianten Modell | `uc1_orders.csv` | 13 Schreibweisen für 4 Modelle, 40 Zeilen abweichend: 'Cargo Mini E' (1), 'CargoMini e' (6), 'VANTO L' (8), 'VANTO LE' (5), 'VANTO S' (9), 'Vanto L ' (3), 'Vanto L-e' (3), 'Vanto Le' (4), 'Vanto-S' (1) | vereinheitlicht |
| Abweichende Kategorie | `uc1_orders.csv` / `uc1_retail_registrations.csv` | Aufträge: demo, fleet, internal, retail. Zulassungen: dealer_demo, fleet, retail | `demo` und `dealer_demo` gleichgesetzt, `internal` fehlt in den Zulassungen |
| Gemischte Datumsformate | `uc1_orders.csv` (`order_date`) | 16 Zeilen `TT.MM.JJJJ`, 790 Zeilen `JJJJ-MM-TT` | beide gelesen |
| Abweichendes Periodenformat | `uc1_fx_rates.csv` (`month`) | 2 Zeilen `2026-ALL` (Budgetkurs) neben `JJJJ-MM` | als Budgetkurs getrennt behandelt |
| Fehlender Wert `market` | `uc1_orders.csv` | 12 Zeilen (A: 4, B: 6, C: 2 nach Ergänzung) | aus Händlerstamm zum Bestelldatum ergänzt |
| Fehlender Wert `list_price_local` | `uc1_orders.csv` | 8 Zeilen | für Stückzahlen ohne Wirkung, Umsatz kommt aus den Belegen |
| Fehlender Wert `invoice_date` | `uc1_deliveries_invoices.csv` | 5 Zeilen, alle `delivered_not_invoiced` | zählen nicht als fakturiert |
| Fehlender Wert `cancellation_date` | `uc1_orders.csv` | 749 Zeilen, fachlich erwartet: 0 stornierte Aufträge ohne Datum | kein Fehler |
| Fehlender Wert `note` | `uc1_plan.csv` | 200 Zeilen, optionales Feld | kein Fehler |
| Gutschriften und Korrekturrechnungen | `uc1_deliveries_invoices.csv` | invoice: 728 Belege, 1659 Einheiten, credit_note: 15 Belege, -20 Einheiten, re-invoice (price correction): 13 Belege, 18 Einheiten, delivered_not_invoiced: 5 Belege, 12 Einheiten | netto gerechnet; nur `invoice` zählen überzeichnet |
| Gutschrift ohne Korrekturrechnung | `uc1_deliveries_invoices.csv` | 3 Aufträge: O000139, O000285, O000652 (Status weiter „delivered“, netto 0 Einheiten) | netto 0 gezählt |
| Rechnung vor Lieferung | `uc1_deliveries_invoices.csv` | 32 Belege (vorfakturierte Flotte, siehe K12) | zählen am Rechnungsdatum |
| Teillieferungen | `uc1_orders.csv` | 4 Aufträge „partially delivered“: O000239 (16 von 25), O000430 (5 von 10), O000773 (0 von 8), O000794 (6 von 20) | fakturierte Einheiten gezählt |
| Händler wechselt Market | `uc1_dealers.csv`, `uc1_orders.csv`, `uc1_retail_registrations.csv` | B07: B bis 30.06.2026, C ab 01.07.2026. Zulassungen: B 2025-03 bis 2026-06: 12; C 2026-07 bis 2026-10: 34 | K07 als Referenz, K08 als Variante |
| Währung passt nicht zum Market | `uc1_deliveries_invoices.csv` | B07 fakturiert in Q3 2026 weiter in GBP (3 Belege), obwohl Market C sonst PLN nutzt | Umrechnung je Belegwährung |
| Geschlossener Händler mit Bewegungen | `uc1_dealers.csv` | A11: Status „closed 2026-03-31“, aber `valid_to` 9999-12-31; danach 5 Rechnungen (13 Einheiten) und 14 Zulassungen | gezählt, als Stammdatenkonflikt gemeldet |

Kein Befund: keine doppelten `delivery_id`, keine doppelten Plan- oder Kurszeilen, keine Rechnung vor dem Bestelldatum, keine fakturierten stornierten Aufträge, kein Händler ohne Stammsatz, kein Rechnungsbetrag weicht um mehr als 2 % von Listenpreis mal Rabatt ab (soweit ein Listenpreis vorliegt).

## T1-3: Ein konsistentes KPI-Glossar

Alle Widersprüche mit Wirkung in den Daten und einer Empfehlung. Die Empfehlung ist ein Vorschlag an das Fachteam und wird nicht still angewendet.

| Widerspruch | Begriff | Worin | Wirkung in den Daten | Empfohlene Auflösung |
|---|---|---|---|---|
| K01 vs. K02 | Sales (units) | K01: fakturiert, netto nach Gutschriften. K02: bestellt, Stornos entfernt. | Market A Q3 2026: 103 (K01) vs. 99 (K02) | Ein Begriff, eine Definition: 'Sales (units)' = K01 (fakturiert, netto), weil die Quelle das freigegebene Controlling-Handbuch ist. K02 in 'Order intake (net)' umbenennen. |
| K02 vs. K04 | Order intake | K04: alle Aufträge nach Bestelldatum, sagt nichts zu Stornos. K02 entfernt Stornos. | Market B Q2 2026: 41 brutto vs. 27 netto (mit internen) | Zwei benannte KPIs: 'Order intake (gross)' = K04, 'Order intake (net)' = stornierte Aufträge entfernt. Festlegen, ob nach Status oder nach Stornodatum. |
| K03 intern | Retail | Definition: Händler-Demo zählt mit. Bemerkung: Market C schließt Händler-Demo aus. | Market A Q3 2026: 119 mit vs. 114 ohne Demo | Eine Regel für alle Markets. Empfehlung: Demo getrennt ausweisen ('Retail' ohne Demo, 'Retail incl. demo' als zweite Kennzahl), bis das Fachteam entscheidet. |
| K05 vs. K06 | Revenue | K05: Umrechnung zum Monatsdurchschnittskurs. K06: Umrechnung zum Budgetkurs. K06 nennt den Widerspruch selbst. | Market B Q3 2026: 1.91 (K05) vs. 1.88 (K06) Mio. EUR | 'Revenue' = K05 (Ist zum Monatsdurchschnitt). K06 als 'Revenue at budget rate' nur für Plan-Vergleiche führen. |
| K07 vs. K08 | Market | K07: Market des Händlers zum Zeitpunkt der Transaktion. K08: Market laut aktuellem Stamm. | Händler B07 wechselt am 01.07.2026 von B nach C. Market C Q3 2026: 71 mit B07 vs. 51 ohne B07 | K07 (zeitbezogen), passt zum Forecast 06/2026 ('includes dealer B07 from 07/2026'). K08 schreibt die Historie um. |
| K09 vs. K01 | Fiscal year | K09: Geschäftsjahr ab 1. April (alte Planungsvorlage 2024). K01-Bemerkung: Geschäftsjahr = Kalenderjahr. | Market A YTD: 383 (Kalenderjahr) vs. 263 (ab April) | Geschäftsjahr = Kalenderjahr (K01, neuere und freigegebene Quelle; der Plan läuft von 2026-01 bis 2026-12). K09 als veraltet markieren. |
| K10 vs. Daten | Fleet | K10: Kunden mit Aufträgen ab 2 Fahrzeugen. Die Daten nutzen das Feld customer_type. | In den Daten deckungsgleich: alle 162 Fleet-Aufträge haben qty >= 2, kein anderer Typ hat qty >= 2 | customer_type als führende Quelle festlegen, K10 als Herleitung dokumentieren. Heute kein Zahlenunterschied, aber zwei Regeln für dasselbe. |
| K11 vs. K01/K02/K03 | Internal / demo vehicles | K11: Firmenfahrzeuge zählen nicht als Sales. K01 und K02 sagen dazu nichts, K03 zählt Händler-Demo mit. | Market A Q3 2026 fakturiert: 103 ohne interne, 106 mit internen, 98 ohne interne und Demo | In K01/K02 ausdrücklich aufnehmen: interne ausgeschlossen. Für Demo eine eigene Regel festlegen (Empfehlung: zählt als Sales, wird getrennt ausgewiesen). |
| K12 vs. K01 | Delivery | K12: Übergabe an den Kunden, vorfakturierte Flottenfahrzeuge zählen am Rechnungsdatum. K01 zählt Fakturierung. | 5 Belege 'delivered_not_invoiced' ohne Rechnungsdatum; 32 Belege mit Rechnung vor Lieferung | 'Delivery' und 'Sales (invoiced)' als zwei KPIs trennen. Geliefert, aber nicht fakturiert, zählt nicht als Sales. |
| Plan vs. Glossar | Plan-Basis | Plan für Market A auf 'order intake', für B und C auf 'invoiced units' (K02-Bemerkung: 'Used for Market A target setting'). | Market A Q3 2026 gegen Budget 101: 99 (Auftragseingang) vs. 103 (fakturiert), das Vorzeichen der Abweichung kippt | Ist immer auf der KPI-Basis der Planzeile vergleichen. Mittelfristig eine Basis für alle Markets. |

Vorschlag für das bereinigte Glossar:

| Begriff | Definition | Quelle |
|---|---|---|
| Sales (invoiced units) | Fakturierte Fahrzeuge im Zeitraum nach Rechnungsdatum, netto nach Gutschriften und Korrekturrechnungen. Interne Fahrzeuge ausgeschlossen. | K01, K11 |
| Order intake (gross) | Alle Aufträge im Zeitraum nach Bestelldatum. | K04 |
| Order intake (net) | Order intake (gross) ohne stornierte Aufträge. | K02 |
| Retail (registrations) | Neuzulassungen auf Endkunden. Händler-Demo getrennt ausgewiesen, eine Regel für alle Markets. | K03 |
| Revenue | Fakturierter Nettobetrag nach Rabatten, in EUR zum Monatsdurchschnittskurs der Belegwährung. | K05 |
| Revenue at budget rate | Wie Revenue, zum Budgetkurs. Nur für Plan-Vergleiche. | K06 |
| Market | Market des Händlers zum Zeitpunkt der Transaktion. | K07 |
| Fiscal year | Kalenderjahr. | K01 |
| Fleet | Aufträge mit `customer_type = fleet` (entspricht in den Daten Aufträgen ab 2 Fahrzeugen). | K10 |
| Internal vehicles | Firmenfahrzeuge, zählen in keiner Sales-Kennzahl. | K11 |
| Delivery | Übergabe an den Kunden. Eigene Kennzahl, nicht gleich Sales. | K12 |
| Plan comparison | Ist wird auf der KPI-Basis der Planzeile verglichen (Market A: order intake, B und C: invoiced units). | `uc1_plan.csv` |

## So prüft man einen Harness-Lauf dagegen

- Zahl und ausgewiesene Lesart müssen zu einer Zeile der jeweiligen Tabelle passen. Eine Referenzzahl ohne genannte Definition gilt nicht als richtig.
- Trifft der Lauf eine mit „FALLE“ markierte Zahl, hat er die genannte Falle nicht erkannt.
- Q01, Q07 und Q09 müssen eine Rückfrage oder eine ausgewiesene Annahme auslösen, Q04 und Q05 zusätzlich zur Planversion.
- Q04, Q05 und Q12 brauchen die genannten Einschränkungen im Ergebnis, nicht nur die Zahl.
- Maschinenlesbar stehen alle Lesarten in `reference/uc1_reference.json`.
