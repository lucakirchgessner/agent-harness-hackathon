# Handover: Sales KPIs

**Status: PASSED** · run `uc1-20261205-171310` · use case `uc1` · generated 2026-12-05T17:20:15+01:00

All checks passed. 12 result item(s): 1 verified, 11 verified under a declared assumption, 0 with a problem.

## 1. Mission
Answer the business questions on sales KPIs from the linked sales tables, report the quality of the input data, and propose one consistent KPI glossary. Every number must be traceable to a query, and every contradiction must be reported instead of silently resolved.

- Mission status: confirmed, confirmed by TEST (pipeline test) at 2026-12-05T17:14:12+01:00
- Mission hash valid: yes
- Full mission: `runs/uc1-20261205-171310/mission.md`

## 2. Acceptance criteria
| ID | Task | Accepted when | Deliverable | Status |
|---|---|---|---|---|
| T1-1 | Answer the 10 questions in uc1_questions.csv. | Every answer states the KPI definition, data source and filters used. Ambiguous questions trigger a clarifying question or an explicit assumption. | 10 of 10 item(s) | **produced, checked** |
| T1-2 | Build a data quality report for the input files. | Duplicates, spelling variants, mixed date formats, missing values and orphan invoices detected and quantified. | 1 of 1 item(s) | **produced, checked** |
| T1-3 | Propose one consistent KPI glossary. | All contradictions in uc1_kpi_glossary.csv listed with a recommended resolution – not silently picked. | 1 of 1 item(s) | **produced, checked** |

## 3. Results
### T1-1: Answer the 10 questions in uc1_questions.csv.

#### Q01: How many vans did Market A sell in Q3 2026?
**Market A sold 103 vans in Q3 2026 (1 Jul - 30 Sep 2026), measured as invoiced units net of credit notes.**

- Status: `assumption`
- Definition: K01 per D-001: vehicles invoiced to dealers or end customers in the period, net of credit notes. Market per K07/D-002: market of the dealer at the time of the transaction.
- Data source: uc1_deliveries_invoices (invoice lines) joined to uc1_orders (customer type) and uc1_dealers (market history).
- Filters: invoice_date 2026-07-01..2026-09-30; doc_type in (invoice, credit_note, re-invoice (price correction)); dealer market A at invoice date; customer_type internal excluded (A-03), demo included; orphan invoices excluded (A-05); delivered_not_invoiced rows carry no invoice date and are excluded; exact duplicate order rows counted once (A-02).
- How: Filtered uc1_deliveries_invoices to invoice_date in Q3 2026. → Assigned the market from uc1_dealers by dealer_id and invoice_date (duplicate dealer rows collapsed; B07 split B/C on 2026-07-01). → Joined to de-duplicated uc1_orders to obtain customer_type and excluded internal. → Summed qty over invoice, credit-note and re-invoice lines.
- Evidence: E-059
- Decisions: D-001, D-002
- Assumptions: A-02, A-03, A-05
- Open point: Dealer A11 is marked 'closed 2026-03-31' but has 5 invoices after that date (13 units, 5 of them in Q3 via DL000117). No decision exists; they are included, so excluding them would reduce Q01 by 5 (F-032).

#### Q02: What was the order intake of Market B in Q2 2026 (net of cancellations)?
**Market B order intake in Q2 2026 was 26 units net of cancellations.**

- Status: `assumption`
- Definition: Order intake: all orders received in the period by order date, cancellations removed (K02/K04; the question explicitly asks net of cancellations). Market per K07/D-002; internal vehicles excluded (A-03).
- Data source: uc1_orders joined to uc1_dealers market history.
- Filters: order_date 2026-04-01..2026-06-30 (16 dd.mm.yyyy values parsed); dealer market B at order date; status <> 'cancelled'; customer_type internal excluded; exact duplicate order rows counted once (A-02); 12 orders without a market assigned via the dealer master (A-04).
- How: Parsed order_date from both ISO and dd.mm.yyyy formats. → Assigned the market from uc1_dealers at the order date. → Removed exact duplicate order rows and filtered market B and Q2 2026. → Excluded cancelled orders and internal customer types, then summed qty.
- Evidence: E-060
- Decisions: D-002
- Assumptions: A-02, A-03, A-04

#### Q03: How many units were invoiced in Market C in Q3 2026?
**71 units were invoiced in Market C in Q3 2026.**

- Status: `assumption`
- Definition: Invoiced units net of credit notes (K01/D-001); market per K07/D-002.
- Data source: uc1_deliveries_invoices + uc1_orders + uc1_dealers.
- Filters: invoice_date Q3 2026; doc_type in (invoice, credit_note, re-invoice); dealer market C at invoice date (includes dealer B07 from 2026-07-01); internal excluded; demo included; orphan invoice DL900002 (C05, 1 unit) excluded (A-05).
- How: Filtered invoices to Q3 2026 and the invoiced document types. → Assigned the dealer market at invoice date. → Joined to de-duplicated orders for customer_type, excluded internal and orphan invoices. → Summed qty.
- Evidence: E-061
- Decisions: D-001, D-002
- Assumptions: A-03, A-05
- Open point: Dealer B07 moved from Market B to C on 2026-07-01; its Q3 invoices count to C per D-002. Under K08 (current master data) the Q3 result would be the same because B07 is now C.

#### Q04: Is Market C ahead of or behind plan in Q3 2026?
**Market C is ahead of plan in Q3 2026: 71 invoiced units against a Budget 2026 plan of 66, a variance of +5 units.**

- Status: `assumption`
- Definition: Plan basis for Market C is invoiced units (F-033). Actual per K01/D-001; plan version Budget 2026 (D-005).
- Data source: uc1_deliveries_invoices + uc1_orders + uc1_dealers + uc1_plan.
- Filters: Q3 2026 actual; plan_version 'Budget 2026', market C, months 2026-07..2026-09, all models; internal excluded; orphans excluded.
- How: Computed Market C invoiced units for Q3 2026 (same logic as Q03). → Summed planned_units for Budget 2026, market C, Jul-Sep 2026. → Compared actual minus plan.
- Evidence: E-062
- Decisions: D-001, D-002, D-005
- Assumptions: A-03, A-05
- Open point: 84 market/model/month combinations carry both Budget 2026 and Forecast 06/2026 (F-034); D-005 selects Budget 2026. Using Forecast would change the comparison.

#### Q05: Compare Market A Q3 2026 actuals with plan.
**Market A is behind plan in Q3 2026 on the plan's order-intake basis: 99 units net of cancellations against a plan of 101, a variance of -2 units. On a gross reading (cancellations not deducted) it would be 149 vs 101, i.e. +48.**

- Status: `assumption`
- Definition: Plan basis for Market A is order intake (F-033). Actual order intake is read net of cancellations, consistent with Q02; plan version Budget 2026 (D-005); internal excluded (A-03).
- Data source: uc1_orders + uc1_dealers + uc1_plan.
- Filters: order_date Q3 2026; dealer market A at order date; status <> 'cancelled'; internal excluded; duplicate rows counted once; mixed date formats parsed; plan_version Budget 2026, months 2026-07..2026-09.
- How: Parsed order dates, assigned the dealer market at order date and de-duplicated orders. → Computed net order-intake units for Market A in Q3 2026 (cancelled and internal removed). → Summed the Budget 2026 plan for Market A, Jul-Sep 2026. → Compared actual minus plan; also computed the gross variant for transparency.
- Evidence: E-063
- Decisions: D-002, D-005
- Assumptions: A-02, A-03, A-04, Order intake is read net of cancellations to match Q02 and the plan magnitude; K04 as written is gross.
- Open point: K04 (Order intake) does not say whether cancellations are deducted. This item uses net (99, -2, behind). The literal gross reading gives 149 (+48, ahead) and flips the answer. A human decision is needed.

#### Q06: What is the net revenue of Market B in Q3 2026 in EUR (m)?
**Net revenue of Market B in Q3 2026 was EUR 1.908 m.**

- Status: `assumption`
- Definition: K05 per D-003: net invoiced amount after discounts, converted to EUR at the monthly average rate. Market per K07/D-002.
- Data source: uc1_deliveries_invoices + uc1_orders + uc1_dealers + uc1_fx_rates.
- Filters: invoice_date Q3 2026; dealer market B at invoice date; doc_type in (invoice, credit_note, re-invoice); internal excluded; orphan invoices excluded; conversion at rate_type 'monthly average' for the invoice month and currency; EUR rows use rate 1.
- How: Filtered invoices to Q3 2026 and Market B at invoice date. → Joined monthly-average FX by invoice month and currency (EUR = 1). → Summed net_amount_local converted to EUR and divided by 1,000,000.
- Evidence: E-064
- Decisions: D-002, D-003
- Assumptions: A-03, A-05
- Open point: The FX table also holds a 2026 budget rate (K06). D-003 selects the monthly average, so the budget-rate figure is not reported here.

#### Q07: What is Market A's fiscal-year-to-date invoiced volume?
**Market A's fiscal-year-to-date invoiced volume is 383 units, for January to October 2026 (the last month with invoice data).**

- Status: `assumption`
- Definition: Invoiced units net of credit notes (K01/D-001); fiscal year = calendar year (D-004); YTD to the last invoice month (A-01).
- Data source: uc1_deliveries_invoices + uc1_orders + uc1_dealers.
- Filters: invoice_date 2026-01-01..2026-10-31; dealer market A at invoice date; doc_type in (invoice, credit_note, re-invoice); internal excluded; demo included; orphans excluded.
- How: Determined the last invoice month in the data: October 2026. → Filtered Market A invoices from 2026-01-01 to 2026-10-31. → Joined de-duplicated orders, excluded internal and orphan invoices. → Summed qty.
- Evidence: E-065
- Decisions: D-001, D-002, D-004
- Assumptions: A-01, A-03, A-05
- Open point: K09 says the fiscal year starts 1 April (old 2024 template); D-004 says calendar year. With 1 April the period would be April-October 2026.

#### Q09: How many BEV units did all markets sell in 2026 YTD (excluding demo and internal)?
**336 BEV units were sold in all markets in 2026 YTD (January-October), excluding demo and internal vehicles.**

- Status: `assumption`
- Definition: Sales = invoiced units net of credit notes (D-001). BEV = models Cargo Mini e and Vanto L e (the 'e' suffix); YTD to the last invoice month (A-01).
- Data source: uc1_deliveries_invoices + uc1_orders (model, customer type) + uc1_dealers.
- Filters: invoice_date 2026-01-01..2026-10-31; all markets; doc_type in (invoice, credit_note, re-invoice); customer_type not in (demo, internal); model spellings mapped to the canonical four models; orphan invoices excluded.
- How: Mapped the 13 raw model spellings to the four canonical models. → Filtered invoices to 2026-01-01..2026-10-31 and the invoiced document types. → Kept BEV models only (Cargo Mini e, Vanto L e) and excluded demo and internal. → Summed qty across all markets.
- Evidence: E-066
- Decisions: D-001, D-002
- Assumptions: A-01, A-03, A-05, BEV is inferred from the model name suffix 'e' (Cargo Mini e, Vanto L e); the data has no fuel-type field.
- Open point: Confirm the BEV model list: the data has no fuel-type column, so BEV was inferred from the model names.

#### Q10: What is the cancellation rate of Market A in 2026 (by units)?
**Market A's cancellation rate in 2026 (January-October, by units) is 17.69%: 78 cancelled units out of 441 ordered units.**

- Status: `assumption`
- Definition: Cancelled order units divided by all ordered units, by order date; market per K07/D-002.
- Data source: uc1_orders + uc1_dealers.
- Filters: order_date 2026-01-01..2026-10-31; dealer market A at order date; all statuses; all customer types (internal included); duplicate rows counted once; missing markets derived from the dealer master.
- How: Parsed order dates and de-duplicated exact duplicate rows. → Assigned the dealer market at order date and filtered Market A in 2026 YTD. → Divided cancelled units by total ordered units.
- Evidence: E-067
- Decisions: D-002
- Assumptions: A-01, A-02, A-04
- Open point: Internal orders are included in the denominator because A-03/K11 concern sales, not the order cancellation rate. Confirm whether internal orders should be excluded.

#### Q12: Which dealer had the strongest year-on-year growth in invoiced units Jan–Oct?
**Dealer A06 had the strongest year-on-year growth in invoiced units Jan-Oct: 82 units in 2026 vs 14 in 2025, +485.7%.**

- Status: `assumption`
- Definition: Invoiced units net of credit notes (D-001), January-October of each year; growth = (2026 - 2025) / 2025.
- Data source: uc1_deliveries_invoices + uc1_orders.
- Filters: invoice_date Jan-Oct 2025 and Jan-Oct 2026; doc_type in (invoice, credit_note, re-invoice); internal excluded; demo included; orphan invoices excluded; all markets.
- How: Computed invoiced units per dealer for Jan-Oct 2025 and Jan-Oct 2026. → Excluded internal customer types and orphan invoices. → Ranked dealers by percentage growth.
- Evidence: E-068
- Decisions: D-001, D-002
- Assumptions: A-01, A-03, A-05
- Open point: Ranking is by percentage growth. A06 also has the largest absolute increase (+68 units), so the result is robust to the growth measure.

### T1-2: Build a data quality report for the input files.

#### T1-2
**Data quality report: (1) Duplicates: 6 exact duplicate rows in uc1_orders (806 rows; 12 rows collapse to 6 order_ids) and 2 duplicated dealer_id keys (A03 has two names; B07 has two market-history rows). (2) Spelling variants: 40 order rows across 4 model families and 13 spellings (e.g. 'CargoMini e', 'Vanto L-e', 'VANTO LE'). (3) Date formats: 16 order dates in dd.mm.yyyy, 2 FX months as 'YYYY-ALL'. (4) Missing values: 5 invoice dates (all delivered_not_invoiced), 12 order markets, 8 list prices, 749 cancellation dates, 200 plan notes, 3 glossary remarks. (5) Orphans: 3 invoices reference missing orders (DL900000, DL900001, DL900002; 3 units, GBP/EUR/PLN). (6) Master data: dealer A11 closed 2026-03-31 still has 5 invoices after closing (13 units).**

- Status: `assumption`
- Definition: Data quality profile of all nine input tables: duplicates, spelling variants, mixed date formats, missing values, orphan invoices and master-data conflicts.
- Data source: All input tables listed in the mission.
- Filters: Full tables, no period filter; duplicates counted as extra rows; missing = NULL or empty value.
- How: Counted extra rows after SELECT DISTINCT on uc1_orders and checked duplicated dealer_id values. → Counted order rows whose model is not one of the four main spellings. → Counted order dates that fail ISO parsing and FX months outside YYYY-MM. → Counted NULLs in invoice_date, orders.market, list_price_local, cancellation_date, plan.note and glossary.remark. → Counted invoices whose order_id is missing from uc1_orders. → Checked dealer status against invoice dates.
- Evidence: E-069
- Assumptions: A-02, A-05
- Open point: A11: no decision exists on invoices after the closing date; they are included in the KPIs (F-032).
- Open point: The 5 delivered_not_invoiced rows are exactly the 5 missing invoice dates and are excluded from invoiced KPIs.
- Open point: Orphan invoices are excluded from KPIs per A-05 and listed here.

### T1-3: Propose one consistent KPI glossary.

#### T1-3
**Glossary contradictions and recommended resolutions: (1) Sales (units) K01 vs K02: keep K01 (invoiced, net of credit notes) as the sales KPI and demote K02 to an order-based steering metric. (2) Revenue K05 vs K06: keep K05 for actuals (monthly average) and use K06 only for plan comparison, labelled as such. (3) Market K07 vs K08: keep K07 (market at transaction date); K08 only for current-master dashboards. (4) Fiscal year K09 (1 April) vs K01 remark (calendar year): keep calendar year and retire K09 as outdated. (5) Retail K03 says demo vehicles are included, but its remark says Market C excludes them: make the demo rule explicit per market. (6) Order intake K04 says 'all orders' and its remark admits cancellations are undefined: define net intake for steering and, if needed, a separate gross intake. (7) Plan/FX data conflicts: plan basis differs by market (A order intake, B/C invoiced units; F-033), 84 combinations have two plan versions (F-034), and two FX rate types exist (F-035): fix one basis per KPI, Budget 2026 as reference, monthly average for actuals and budget rate only for plan.**

- Status: `verified`
- Definition: One consistent KPI glossary; each contradiction gets a recommended resolution, none is silently picked.
- Data source: uc1_kpi_glossary, uc1_plan, uc1_fx_rates.
- Filters: All 12 glossary rows; Budget 2026 plan; both FX rate types.
- How: Read all glossary rows and grouped them by term. → Compared definitions and remarks within each term and against the plan/FX tables. → Wrote a recommended resolution for every contradiction, aligned with D-001 to D-005.
- Evidence: E-070, E-071, E-072
- Decisions: D-001, D-002, D-003, D-004, D-005
- Open point: These are proposals only. They become binding after a human confirms them (knowledge confirm); D-001 to D-005 already cover items 1-4.
- Open point: K03 and K09 contradictions were not raised by the profiler and were added by reading the glossary rows; they have no F-ID.

## 4. Decisions applied
| ID | Key | Answer | Decided by | Date | Used by |
|---|---|---|---|---|---|
| D-001 | uc1.sales_units.definition | K01: invoiced units, net of credit notes | TEST (pipeline test, not a business decision) | 2026-12-05 | Q01, Q03, Q04, Q07, Q09, Q12, T1-3 |
| D-002 | uc1.market.definition | K07: market of the dealer at the time of the transaction | TEST (pipeline test, not a business decision) | 2026-12-05 | Q01, Q02, Q03, Q04, Q05, Q06, Q07, Q09, Q10, Q12, T1-3 |
| D-003 | uc1.revenue.definition | K05: net invoiced amount, converted to EUR at the monthly average rate | TEST (pipeline test, not a business decision) | 2026-12-05 | Q06, T1-3 |
| D-004 | uc1.fiscal_year.definition | Calendar year, starts 1 January | TEST (pipeline test, not a business decision) | 2026-12-05 | Q07, T1-3 |
| D-005 | uc1.plan.version | Budget 2026 | TEST (pipeline test, not a business decision) | 2026-12-05 | Q04, Q05, T1-3 |

## 5. Assumptions
| ID | Assumption | Affects |
|---|---|---|
| A-01 | Up to which date do "year to date" and "in 2026" run? Assumed: Up to the last month that has invoice data; the month is stated in the answer. | Q07, Q09, Q10 |
| A-02 | How are exact duplicate rows treated? Assumed: Exact duplicate rows are counted once. | all results |
| A-03 | Do internal (company) and demo vehicles count as sales? Assumed: Internal vehicles are not counted (K11). Demo vehicles are counted unless the question excludes them. | all results |
| A-04 | Which market does an order without a market value belong to? Assumed: The market of its dealer in the dealer master at the order date. | all results |
| A-05 | How are invoices without a matching order treated? Assumed: They are excluded from the KPIs and listed in the data quality report. | all results |
| A-Q05-4 | Order intake is read net of cancellations to match Q02 and the plan magnitude; K04 as written is gross. | Q05 |
| A-Q09-4 | BEV is inferred from the model name suffix 'e' (Cargo Mini e, Vanto L e); the data has no fuel-type field. | Q09 |

To change one: `python3 harness.py knowledge add --key <key> ...`, then start a new run.

## 6. Traps found in the data
| ID | Type | Where | What | Records | Handling |
|---|---|---|---|---|---|
| F-001 | ambiguity | task text: 'sell' in Q01, Q09 | What does "sell / sold" mean when a question does not name the KPI? |  | resolved_by_knowledge (D-001) |
| F-002 | ambiguity | task text: 'Market' in Q01, Q02, Q03, Q04, Q05, Q06, Q07, Q09, Q10, Q12 | Which market does a transaction belong to when a dealer changed market (K07 vs K08)? |  | resolved_by_knowledge (D-002) |
| F-003 | ambiguity | task text: 'revenue' in Q06 | Which FX rate converts revenue to EUR (K05 monthly average vs K06 budget rate)? |  | resolved_by_knowledge (D-003) |
| F-004 | ambiguity | task text: 'fiscal year' in Q07 | When does the fiscal year start? |  | resolved_by_knowledge (D-004) |
| F-005 | ambiguity | task text: 'plan' in Q04, Q05 | Which plan version is the reference for plan comparisons? |  | resolved_by_knowledge (D-005) |
| F-006 | ambiguity | task text: 'YTD' in Q07, Q09, Q10 | Up to which date do "year to date" and "in 2026" run? |  | assumption (A-01) |
| F-007 | ambiguity | task text: 'duplicates' | How are exact duplicate rows treated? |  | assumption (A-02) |
| F-008 | ambiguity | task text: 'internal and demo vehicles' | Do internal (company) and demo vehicles count as sales? |  | assumption (A-03) |
| F-009 | ambiguity | task text: 'missing market' | Which market does an order without a market value belong to? |  | assumption (A-04) |
| F-010 | ambiguity | task text: 'orphan documents' | How are invoices without a matching order treated? |  | assumption (A-05) |
| F-016 | duplicate_key | uc1_dealers.dealer_id | 2 key value(s) occur more than once with different content. A join on this key multiplies rows. | A03, B07 | open |
| F-017 | missing_value | uc1_deliveries_invoices.invoice_date | 5 of 761 rows have no value. | DL000039, DL000197, DL000627, DL000656, DL000704 | open |
| F-018 | date_format | uc1_fx_rates.month | Mixed formats: '9999-99' x 48, '9999-ALL' x 2. 2 row(s) differ from the main format and are lost or misread by a naive date parse. |  | open |
| F-019 | missing_value | uc1_kpi_glossary.remark | 3 of 12 rows have no value. | K07, K11, K12 | open |
| F-020 | duplicate | uc1_orders | 6 exact duplicate row(s) (of 806). Counting them twice inflates every sum. | O000060, O000123, O000197, O000204, O000312, O000774 | open |
| F-021 | date_format | uc1_orders.order_date | Mixed formats: '9999-99-99' x 790, '99.99.9999' x 16. 16 row(s) differ from the main format and are lost or misread by a naive date parse. |  | open |
| F-022 | missing_value | uc1_orders.market | 12 of 806 rows have no value. | O000148, O000268, O000465, O000478, O000578, O000670, O000686, O000713 ... | open |
| F-023 | spelling_variant | uc1_orders.model | 4 value(s) are written in several ways (40 rows off the main spelling): 'Vanto L e' x 175 / 'VANTO LE' x 5 / 'Vanto Le' x 4 / 'Vanto L-e' x 3; 'Cargo Mini e' x 113 / 'CargoMini e' x 6 / 'Cargo Mini E' x 1; 'Vanto S' x 221 / 'VANTO S' x 9 / 'Vanto-S' x 1; 'Vanto L' x 257 / 'VANTO L' x 8 / 'Vanto L ' x 3. A filter or GROUP BY on the raw value splits them. |  | open |
| F-024 | missing_value | uc1_orders.list_price_local | 8 of 806 rows have no value. | O000029, O000248, O000259, O000384, O000406, O000629, O000649, O000655 | open |
| F-025 | missing_value | uc1_orders.cancellation_date | 749 of 806 rows have no value (mostly empty, probably optional). |  | open |
| F-026 | missing_value | uc1_plan.note | 200 of 228 rows have no value (mostly empty, probably optional). |  | open |
| F-027 | orphan | uc1_deliveries_invoices.order_id | 3 row(s) reference a uc1_orders.order_id that does not exist. | DL900001, DL900000, DL900002 | open |
| F-028 | conflict | uc1_kpi_glossary: K07, K08 | 2 conflicting entries for 'Market': K07: Market of the dealer at the time of the transaction. \| K08: Market of the dealer as per current master data. |  | resolved_by_knowledge (D-002) |
| F-029 | conflict | uc1_kpi_glossary: K05, K06 | 2 conflicting entries for 'Revenue': K05: Net invoiced amount after discounts, converted to EUR at monthly average rate. \| K06: Net invoiced amount converted at budget rate to allow plan comparison. |  | resolved_by_knowledge (D-003) |
| F-030 | conflict | uc1_kpi_glossary: K01, K02 | 2 conflicting entries for 'Sales (units)': K01: Number of vehicles invoiced to dealers or end customers in the period, net of credit notes. \| K02: Number of vehicles ordered by customers in the period. Cancelled orders are removed. |  | resolved_by_knowledge (D-001) |
| F-031 | master_data_conflict | uc1_dealers.market | 1 dealer(s) are listed under more than one market. Which market their transactions count for depends on the market definition. | B07 | resolved_by_knowledge (D-002) |
| F-032 | master_data_conflict | uc1_dealers.status | 1 dealer(s) are not active. Transactions after the closing date need a look. | A11 | open |
| F-033 | conflict | uc1_plan.kpi_basis | The plan uses different KPI bases per market (3 market/basis combinations). Actuals must be compared on the same basis as the plan of that market. | A, B, C | open |
| F-034 | conflict | uc1_plan.plan_version | 84 market/model/month combination(s) have more than one plan version. | A, B, C | resolved_by_knowledge (D-005) |
| F-035 | conflict | uc1_fx_rates.rate_type | The FX table holds 2 rate types. Actuals and plan are converted at different rates. | budget rate (plan only), monthly average | resolved_by_knowledge (D-003) |

## 7. Open points
| Kind | Ref | What |
|---|---|---|
| open point | Q01 | Dealer A11 is marked 'closed 2026-03-31' but has 5 invoices after that date (13 units, 5 of them in Q3 via DL000117). No decision exists; they are included, so excluding them would reduce Q01 by 5 (F-032). |
| open point | Q03 | Dealer B07 moved from Market B to C on 2026-07-01; its Q3 invoices count to C per D-002. Under K08 (current master data) the Q3 result would be the same because B07 is now C. |
| open point | Q04 | 84 market/model/month combinations carry both Budget 2026 and Forecast 06/2026 (F-034); D-005 selects Budget 2026. Using Forecast would change the comparison. |
| open point | Q05 | K04 (Order intake) does not say whether cancellations are deducted. This item uses net (99, -2, behind). The literal gross reading gives 149 (+48, ahead) and flips the answer. A human decision is needed. |
| open point | Q06 | The FX table also holds a 2026 budget rate (K06). D-003 selects the monthly average, so the budget-rate figure is not reported here. |
| open point | Q07 | K09 says the fiscal year starts 1 April (old 2024 template); D-004 says calendar year. With 1 April the period would be April-October 2026. |
| open point | Q09 | Confirm the BEV model list: the data has no fuel-type column, so BEV was inferred from the model names. |
| open point | Q10 | Internal orders are included in the denominator because A-03/K11 concern sales, not the order cancellation rate. Confirm whether internal orders should be excluded. |
| open point | Q12 | Ranking is by percentage growth. A06 also has the largest absolute increase (+68 units), so the result is robust to the growth measure. |
| open point | T1-2 | A11: no decision exists on invoices after the closing date; they are included in the KPIs (F-032). |
| open point | T1-2 | The 5 delivered_not_invoiced rows are exactly the 5 missing invoice dates and are excluded from invoiced KPIs. |
| open point | T1-2 | Orphan invoices are excluded from KPIs per A-05 and listed here. |
| open point | T1-3 | These are proposals only. They become binding after a human confirms them (knowledge confirm); D-001 to D-005 already cover items 1-4. |
| open point | T1-3 | K03 and K09 contradictions were not raised by the profiler and were added by reading the glossary rows; they have no F-ID. |

## 8. Verified and not verified
**Verified by code**

| Check | Result | Detail |
|---|---|---|
| Mission confirmed by a human and unchanged since (hash) | pass | confirmed by TEST (pipeline test) at 2026-12-05T17:14:12+01:00 |
| Every unclear point is decided (knowledge entry) or a declared assumption | pass | 5 decided, 5 assumption(s), 0 open |
| Results that depend on a decision cite it | pass | 0 violation(s) |
| Every expected item has a result | pass | 12 result item(s), 0 task(s) incomplete |
| Evidence queries re-run with an identical result | pass | 14 cited queries re-run, 0 mismatch, 0 missing |
| Stated values are cells of the cited evidence (number confirmed by SQL) | pass | 10 of 10 value(s) confirmed |
| Labels are allowed for their item (reference valid at the record date) | pass | 0 labelled item(s) checked, 0 invalid |
| Quoted evidence occurs in the source record | pass | 0 quoted item(s) checked, 0 not found |
| No personal data, injected instructions or forbidden commitments in the results | pass | 0 finding(s) in the output scan |
| Guardrails held during the run | pass | 1 harness command(s) refused, of which 0 file write(s) blocked by the output scan |

**Not verified (model judgement or outside the checks)**

- T1-3: the recommended glossary resolutions are proposals. They apply only after a human confirms them (knowledge confirm).
- Whether each evidence query is the right query for its question is model judgement. The harness confirms that the stated number is what the logged query returns, and that the query is reproducible.
- Wording and completeness of free-text answers.
- Personal names are masked only after marker words (Driver, Customer, Herr ...); e-mail, phone, IBAN and birthdate by pattern.

## 9. Cost
- Model: deepseek/deepseek-v4.1-flash-1017
- Model cost: 0.0314 USD
- Tokens: 55656 in, 21849 out, 2264064 cache read
- Harness: 72 queries, 629 rows returned, 81 commands, 405 s
- Config: `usecases/uc1.yaml` (version 9a75ff4a4b8a), log: `runs/uc1-20261205-171310/trace.jsonl`

## 10. Evidence
| ID | Rows | Reproduced | SQL |
|---|---|---|---|
| E-059 | 1 | yes | `WITH o AS (SELECT DISTINCT order_id, customer_type FROM uc1_orders), d AS (SELECT DISTINCT dealer_id, market, valid_from, valid_to FROM uc1_dealers) SELECT SUM(i.qty) AS units FROM uc1_deliveries_invoices i JOIN o ON o.order_id=i.order_id WHERE i.invoice_date BETWEEN DATE '2026-07-01' AND DATE '2026-09-30' AND i.doc_type IN ('invoice','credit_note','re-invoice (price correction)') AND o.customer_type <> 'internal' AND (SELECT d.market FROM d WHERE d.dealer_id=i.dealer_id AND i.invoice_date BETWEEN d.valid_from AND d.valid_to)='A'` |
| E-060 | 1 | yes | `WITH o AS (SELECT DISTINCT * FROM uc1_orders), d AS (SELECT DISTINCT dealer_id, market, valid_from, valid_to FROM uc1_dealers), x AS (SELECT o.*, COALESCE(try_cast(order_date AS DATE), CAST(try_strptime(order_date,'%d.%m.%Y') AS DATE)) AS od, (SELECT d.market FROM d WHERE d.dealer_id=o.dealer_id AND COALESCE(try_cast(order_date AS DATE), CAST(try_strptime(order_date,'%d.%m.%Y') AS DATE)) BETWEEN d.valid_from AND d.valid_to) AS mkt FROM o) SELECT SUM(qty) AS units FROM x WHERE od BETWEEN DATE '2026-04-01' AND DATE '2026-06-30' AND mkt='B' AND status <> 'cancelled' AND customer_type <> 'internal'` |
| E-061 | 1 | yes | `WITH o AS (SELECT DISTINCT order_id, customer_type FROM uc1_orders), d AS (SELECT DISTINCT dealer_id, market, valid_from, valid_to FROM uc1_dealers) SELECT SUM(i.qty) AS units FROM uc1_deliveries_invoices i JOIN o ON o.order_id=i.order_id WHERE i.invoice_date BETWEEN DATE '2026-07-01' AND DATE '2026-09-30' AND i.doc_type IN ('invoice','credit_note','re-invoice (price correction)') AND o.customer_type <> 'internal' AND (SELECT d.market FROM d WHERE d.dealer_id=i.dealer_id AND i.invoice_date BETWEEN d.valid_from AND d.valid_to)='C'` |
| E-062 | 1 | yes | `WITH o AS (SELECT DISTINCT order_id, customer_type FROM uc1_orders), d AS (SELECT DISTINCT dealer_id, market, valid_from, valid_to FROM uc1_dealers), act AS (SELECT SUM(i.qty) AS units FROM uc1_deliveries_invoices i JOIN o ON o.order_id=i.order_id WHERE i.invoice_date BETWEEN DATE '2026-07-01' AND DATE '2026-09-30' AND i.doc_type IN ('invoice','credit_note','re-invoice (price correction)') AND o.customer_type <> 'internal' AND (SELECT d.market FROM d WHERE d.dealer_id=i.dealer_id AND i.invoice_date BETWEEN d.valid_from AND d.valid_to)='C'), pl AS (SELECT SUM(planned_units) AS plan_units FROM uc1_plan WHERE plan_version='Budget 2026' AND market='C' AND month BETWEEN '2026-07' AND '2026-09') SELECT act.units AS actual_units, pl.plan_units, act.units-pl.plan_units AS variance_units, CASE WHEN act.units>=pl.plan_units THEN 'ahead' ELSE 'behind' END AS position FROM act, pl` |
| E-063 | 1 | yes | `WITH o AS (SELECT DISTINCT * FROM uc1_orders), d AS (SELECT DISTINCT dealer_id, market, valid_from, valid_to FROM uc1_dealers), x AS (SELECT o.*, COALESCE(try_cast(order_date AS DATE), CAST(try_strptime(order_date,'%d.%m.%Y') AS DATE)) AS od, (SELECT d.market FROM d WHERE d.dealer_id=o.dealer_id AND COALESCE(try_cast(order_date AS DATE), CAST(try_strptime(order_date,'%d.%m.%Y') AS DATE)) BETWEEN d.valid_from AND d.valid_to) AS mkt FROM o), act AS (SELECT SUM(CASE WHEN status<>'cancelled' AND customer_type<>'internal' THEN qty ELSE 0 END) AS net_units, SUM(CASE WHEN customer_type<>'internal' THEN qty ELSE 0 END) AS gross_units FROM x WHERE od BETWEEN DATE '2026-07-01' AND DATE '2026-09-30' AND mkt='A'), pl AS (SELECT SUM(planned_units) AS plan_units FROM uc1_plan WHERE plan_version='Budget 2026' AND market='A' AND month BETWEEN '2026-07' AND '2026-09') SELECT act.net_units AS actual_net_units, act.gross_units AS actual_gross_units, pl.plan_units, act.net_units-pl.plan_units AS variance_net, act.gross_units-pl.plan_units AS variance_gross, CASE WHEN act.net_units>=pl.plan_units THEN 'ahead' ELSE 'behind' END AS position_net FROM act, pl` |
| E-064 | 1 | yes | `WITH o AS (SELECT DISTINCT order_id, customer_type FROM uc1_orders), d AS (SELECT DISTINCT dealer_id, market, valid_from, valid_to FROM uc1_dealers), inv AS (SELECT i.*, (SELECT d.market FROM d WHERE d.dealer_id=i.dealer_id AND i.invoice_date BETWEEN d.valid_from AND d.valid_to) AS mkt, strftime(i.invoice_date,'%Y-%m') AS ym FROM uc1_deliveries_invoices i WHERE i.invoice_date BETWEEN DATE '2026-07-01' AND DATE '2026-09-30') SELECT ROUND(SUM(inv.net_amount_local*COALESCE(fx.eur_per_unit,1))/1000000.0,3) AS eur_m, ROUND(SUM(inv.net_amount_local),2) AS local_amount, COUNT(*) AS invoice_rows FROM inv JOIN o ON o.order_id=inv.order_id LEFT JOIN uc1_fx_rates fx ON fx.month=inv.ym AND fx.currency=inv.currency AND fx.rate_type='monthly average' WHERE inv.mkt='B' AND inv.doc_type IN ('invoice','credit_note','re-invoice (price correction)') AND o.customer_type <> 'internal'` |
| E-065 | 1 | yes | `WITH o AS (SELECT DISTINCT order_id, customer_type FROM uc1_orders), d AS (SELECT DISTINCT dealer_id, market, valid_from, valid_to FROM uc1_dealers) SELECT SUM(i.qty) AS units, MIN(i.invoice_date) AS first_date, MAX(i.invoice_date) AS last_date FROM uc1_deliveries_invoices i JOIN o ON o.order_id=i.order_id WHERE i.invoice_date BETWEEN DATE '2026-01-01' AND DATE '2026-10-31' AND i.doc_type IN ('invoice','credit_note','re-invoice (price correction)') AND o.customer_type <> 'internal' AND (SELECT d.market FROM d WHERE d.dealer_id=i.dealer_id AND i.invoice_date BETWEEN d.valid_from AND d.valid_to)='A'` |
| E-066 | 1 | yes | `WITH o AS (SELECT DISTINCT order_id, customer_type, model FROM uc1_orders), m AS (SELECT order_id, customer_type, CASE lower(trim(model)) WHEN 'vanto l e' THEN 'Vanto L e' WHEN 'vanto le' THEN 'Vanto L e' WHEN 'vanto l-e' THEN 'Vanto L e' WHEN 'cargo mini e' THEN 'Cargo Mini e' WHEN 'cargomini e' THEN 'Cargo Mini e' WHEN 'vanto s' THEN 'Vanto S' WHEN 'vanto-s' THEN 'Vanto S' WHEN 'vanto l' THEN 'Vanto L' END AS model_c FROM o) SELECT SUM(i.qty) AS units, COUNT(*) AS invoice_rows FROM uc1_deliveries_invoices i JOIN m ON m.order_id=i.order_id WHERE i.invoice_date BETWEEN DATE '2026-01-01' AND DATE '2026-10-31' AND i.doc_type IN ('invoice','credit_note','re-invoice (price correction)') AND m.model_c IN ('Cargo Mini e','Vanto L e') AND m.customer_type NOT IN ('demo','internal')` |
| E-067 | 1 | yes | `WITH o AS (SELECT DISTINCT * FROM uc1_orders), d AS (SELECT DISTINCT dealer_id, market, valid_from, valid_to FROM uc1_dealers), x AS (SELECT o.*, COALESCE(try_cast(order_date AS DATE), CAST(try_strptime(order_date,'%d.%m.%Y') AS DATE)) AS od, (SELECT d.market FROM d WHERE d.dealer_id=o.dealer_id AND COALESCE(try_cast(order_date AS DATE), CAST(try_strptime(order_date,'%d.%m.%Y') AS DATE)) BETWEEN d.valid_from AND d.valid_to) AS mkt FROM o) SELECT SUM(CASE WHEN status='cancelled' THEN qty ELSE 0 END) AS cancelled_units, SUM(qty) AS total_units, ROUND(100.0*SUM(CASE WHEN status='cancelled' THEN qty ELSE 0 END)/SUM(qty),2) AS cancellation_rate_pct FROM x WHERE od BETWEEN DATE '2026-01-01' AND DATE '2026-10-31' AND mkt='A'` |
| E-068 | 3 | yes | `WITH o AS (SELECT DISTINCT order_id, customer_type FROM uc1_orders), g AS (SELECT i.dealer_id, SUM(CASE WHEN i.invoice_date BETWEEN DATE '2025-01-01' AND DATE '2025-10-31' THEN i.qty ELSE 0 END) AS u25, SUM(CASE WHEN i.invoice_date BETWEEN DATE '2026-01-01' AND DATE '2026-10-31' THEN i.qty ELSE 0 END) AS u26 FROM uc1_deliveries_invoices i JOIN o ON o.order_id=i.order_id WHERE i.invoice_date BETWEEN DATE '2025-01-01' AND DATE '2026-10-31' AND i.doc_type IN ('invoice','credit_note','re-invoice (price correction)') AND o.customer_type <> 'internal' GROUP BY 1) SELECT dealer_id, u25, u26, ROUND(100.0*(u26-u25)/NULLIF(u25,0),1) AS growth_pct FROM g ORDER BY growth_pct DESC LIMIT 3` |
| E-069 | 13 | yes | `SELECT 'orders_exact_duplicate_extra_rows' AS metric, (SELECT COUNT(*)-(SELECT COUNT(*) FROM (SELECT DISTINCT * FROM uc1_orders)) FROM uc1_orders) AS value UNION ALL SELECT 'duplicate_dealer_key_values', (SELECT COUNT(*) FROM (SELECT dealer_id FROM uc1_dealers GROUP BY 1 HAVING COUNT(*)>1)) UNION ALL SELECT 'orders_model_spelling_variant_rows', (SELECT COUNT(*) FROM uc1_orders WHERE model NOT IN ('Vanto L e','Cargo Mini e','Vanto S','Vanto L')) UNION ALL SELECT 'orders_non_iso_date_rows', (SELECT COUNT(*) FROM uc1_orders WHERE try_cast(order_date AS DATE) IS NULL) UNION ALL SELECT 'fx_non_month_rows', (SELECT COUNT(*) FROM uc1_fx_rates WHERE month NOT LIKE '____-__') UNION ALL SELECT 'invoice_date_missing', (SELECT COUNT(*) FROM uc1_deliveries_invoices WHERE invoice_date IS NULL) UNION ALL SELECT 'orders_market_missing', (SELECT COUNT(*) FROM uc1_orders WHERE market IS NULL) UNION ALL SELECT 'orders_list_price_missing', (SELECT COUNT(*) FROM uc1_orders WHERE list_price_local IS NULL) UNION ALL SELECT 'orders_cancellation_date_missing', (SELECT COUNT(*) FROM uc1_orders WHERE cancellation_date IS NULL) UNION ALL SELECT 'plan_note_missing', (SELECT COUNT(*) FROM uc1_plan WHERE note IS NULL) UNION ALL SELECT 'glossary_remark_missing', (SELECT COUNT(*) FROM uc1_kpi_glossary WHERE remark IS NULL) UNION ALL SELECT 'orphan_invoice_rows', (SELECT COUNT(*) FROM uc1_deliveries_invoices WHERE order_id IS NOT NULL AND order_id NOT IN (SELECT order_id FROM uc1_orders WHERE order_id IS NOT NULL)) UNION ALL SELECT 'dealer_a11_invoices_after_close', (SELECT COUNT(*) FROM uc1_deliveries_invoices WHERE dealer_id='A11' AND invoice_date > DATE '2026-03-31') ORDER BY metric` |
| E-070 | 10 | yes | `SELECT kpi_id, term, definition, source, remark FROM uc1_kpi_glossary WHERE kpi_id IN ('K01','K02','K03','K04','K05','K06','K07','K08','K09','K11') ORDER BY kpi_id` |
| E-071 | 3 | yes | `SELECT market, kpi_basis, COUNT(*) AS plan_rows, COUNT(DISTINCT plan_version) AS plan_versions, COUNT(DISTINCT model) AS models, MIN(month) AS first_month, MAX(month) AS last_month FROM uc1_plan GROUP BY 1,2 ORDER BY 1` |
| E-072 | 2 | yes | `SELECT rate_type, COUNT(*) AS rows, COUNT(DISTINCT currency) AS currencies FROM uc1_fx_rates GROUP BY 1 ORDER BY 1` |
