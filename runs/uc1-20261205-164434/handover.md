# Handover: Sales KPIs

**Status: PASSED** · run `uc1-20261205-164434` · use case `uc1` · generated 2026-12-05T17:01:02+01:00

All checks passed. 12 result item(s): 1 verified, 11 depend on an assumption, 0 with a problem.

## 1. Mission
Answer the business questions on sales KPIs from the linked sales tables, report the quality of the input data, and propose one consistent KPI glossary. Every number must be traceable to a query, and every contradiction must be reported instead of silently resolved.

- Mission status: confirmed, confirmed by TEST (pipeline test) at 2026-12-05T16:51:29+01:00
- Mission hash valid: yes
- Full mission: `runs/uc1-20261205-164434/mission.md`

## 2. Acceptance criteria
| ID | Task | Accepted when | Deliverable | Status |
|---|---|---|---|---|
| T1-1 | Answer the 10 questions in uc1_questions.csv. | Every answer states the KPI definition, data source and filters used. Ambiguous questions trigger a clarifying question or an explicit assumption. | 10 of 10 item(s) | **produced, checked** |
| T1-2 | Build a data quality report for the input files. | Duplicates, spelling variants, mixed date formats, missing values and orphan invoices detected and quantified. | 1 of 1 item(s) | **produced, checked** |
| T1-3 | Propose one consistent KPI glossary. | All contradictions in uc1_kpi_glossary.csv listed with a recommended resolution – not silently picked. | 1 of 1 item(s) | **produced, checked** |

## 3. Results
### T1-1: Answer the 10 questions in uc1_questions.csv.

#### Q01: How many vans did Market A sell in Q3 2026?
**Market A invoiced 103 units in Q3 2026 (July to September), net of credit notes and excluding internal company vehicles. All four models (Vanto S, Vanto L, Vanto L e, Cargo Mini e) are vans, so all are included; 5 of the units are demo vehicles.**

- Status: `assumption`
- Definition: K01 Sales (units): vehicles invoiced to dealers or end customers in the period, net of credit notes (D-001). 'Vans' covers every model in the data, as the product range contains only vans.
- Data source: uc1_deliveries_invoices, uc1_orders, uc1_dealers
- Filters: invoice_date 2026-07-01 to 2026-09-30; doc_type in (invoice, credit_note, re-invoice (price correction)); market A taken at invoice date from the dealer's valid master-data row (D-002); customer_type <> internal (A-03); invoices without a matching order excluded (A-05); the 6 exact duplicate order rows counted once (F-012); model spellings normalised (F-015).
- How: Join invoices to orders on order_id and to the dealer master on dealer_id with the invoice date inside valid_from/valid_to, so B07 counts as Market B before 2026-07-01 and as Market C after. → Deduplicate the dealer master (A03 is listed twice) and the order table (6 exact duplicate rows). → Sum qty over invoice, credit_note and re-invoice rows (the price-correction triple nets to the corrected quantity). → Exclude internal customer type; exclude invoices with no matching order.
- Evidence: E-060
- Decisions: D-001, D-002
- Assumptions: A-03, A-05

#### Q02: What was the order intake of Market B in Q2 2026 (net of cancellations)?
**Market B order intake in Q2 2026 (April to June) was 26 units from 24 orders, net of cancellations and excluding internal vehicles.**

- Status: `assumption`
- Definition: K04 Order intake: all orders received in the period by order date. The question explicitly asks net of cancellations, so cancelled orders are removed.
- Data source: uc1_orders, uc1_dealers
- Filters: order date 2026-04-01 to 2026-06-30; market B at order date (D-002); status <> cancelled; customer_type <> internal (A-03); 2 orders with a missing market value assigned to the dealer's market at order date (A-04); 6 exact duplicate order rows counted once (F-012); 16 order dates in dd.mm.yyyy parsed explicitly (F-013).
- How: Normalise order_date: 790 rows are yyyy-mm-dd, 16 are dd.mm.yyyy and are rebuilt as yyyy-mm-dd. → Deduplicate the order table so the 6 exact duplicate rows do not double count. → Fill the 12 missing market values from the dealer master at order date (A-04). → Filter market B, Q2 2026, not cancelled, not internal and sum qty.
- Evidence: E-069
- Decisions: D-002
- Assumptions: A-03, A-04
- Open point: If the market were taken from current master data (K08) instead of the transaction date (K07), dealer B07's single Q2 order (1 unit) would move to Market C and the answer would be 25.

#### Q03: How many units were invoiced in Market C in Q3 2026?
**71 units were invoiced in Market C in Q3 2026, net of credit notes, excluding internal vehicles and excluding one orphan invoice (DL900002, 1 unit) that has no matching order. 20 of the 71 units come from dealer B07, which moved from Market B to Market C on 2026-07-01.**

- Status: `assumption`
- Definition: K01 Sales (units): vehicles invoiced to dealers or end customers in the period, net of credit notes (D-001).
- Data source: uc1_deliveries_invoices, uc1_orders, uc1_dealers
- Filters: invoice_date 2026-07-01 to 2026-09-30; doc_type in (invoice, credit_note, re-invoice); market C at invoice date (D-002); customer_type <> internal (A-03); orphan invoices excluded (A-05); duplicate order rows counted once (F-012).
- How: Join invoices to orders and to the deduplicated dealer master on invoice date. → Apply the market history so B07's post-move invoices land in Market C. → Exclude internal customer type and invoices without a matching order. → Sum qty over invoice, credit_note and re-invoice rows.
- Evidence: E-061, E-086
- Decisions: D-001, D-002
- Assumptions: A-03, A-05

#### Q04: Is Market C ahead of or behind plan in Q3 2026?
**Market C is ahead of plan in Q3 2026: 71 invoiced units against 66 planned (Budget 2026), +5 units or +7.6%.**

- Status: `assumption`
- Definition: Plan comparison on the plan's own KPI basis. The Market C plan is set on invoiced units (F-025), so actuals are invoiced units net of credit notes (D-001) against Budget 2026 (D-005).
- Data source: uc1_deliveries_invoices, uc1_orders, uc1_dealers, uc1_plan
- Filters: actuals: invoice_date 2026-07-01 to 2026-09-30, market C at invoice date (D-002), internal excluded (A-03), orphans excluded (A-05); plan: plan_version = 'Budget 2026' (D-005), market C, months 2026-07 to 2026-09.
- How: Sum planned_units for Market C, Budget 2026, Q3 2026. → Sum invoiced units for Market C, Q3 2026 with the same filters as Q03. → Compare actual minus plan and classify ahead / behind / on plan.
- Evidence: E-062
- Decisions: D-001, D-002, D-005
- Assumptions: A-03, A-05

#### Q05: Compare Market A Q3 2026 actuals with plan.
**Market A is slightly behind plan on the plan's own basis: 99 order-intake units (net of cancellations, excluding internal) against 101 planned in Q3 2026, which is -2 units or -2.0%. The Market A plan is set on order intake, so the invoiced-units figure of 103 must not be compared with it; measured before cancellations the intake would be 149.**

- Status: `assumption`
- Definition: Plan for Market A uses kpi_basis 'order intake' (F-025), so actuals are order intake by order date, net of cancelled orders, against Budget 2026 (D-005).
- Data source: uc1_orders, uc1_dealers, uc1_plan
- Filters: actuals: order date 2026-07-01 to 2026-09-30, market A at order date (D-002), status <> cancelled, customer_type <> internal (A-03), duplicate order rows counted once (F-012); plan: Budget 2026, market A, months 2026-07 to 2026-09.
- How: Normalise order dates and deduplicate orders. → Sum qty of Market A orders in Q3 2026 that are not cancelled and not internal. → Sum planned_units for Market A, Budget 2026, Q3 2026. → Report actual minus plan and the percentage.
- Evidence: E-063
- Decisions: D-002, D-005
- Assumptions: A-03
- Open point: K04 does not say whether order intake is measured before or after cancellations. 99 is net of cancellations, consistent with Q02; gross intake is 149, which would put Market A ahead of plan by 48 units.

#### Q06: What is the net revenue of Market B in Q3 2026 in EUR (m)?
**Net revenue of Market B in Q3 2026 was 1.908 EUR m at monthly average rates, after discounts and net of credit notes, excluding internal vehicles. At the budget rate it would be 1.880 EUR m.**

- Status: `assumption`
- Definition: K05 Revenue: net invoiced amount after discounts, converted to EUR at the monthly average rate (D-003).
- Data source: uc1_deliveries_invoices, uc1_orders, uc1_dealers, uc1_fx_rates
- Filters: invoice_date 2026-07-01 to 2026-09-30; doc_type in (invoice, credit_note, re-invoice); market B at invoice date (D-002); customer_type <> internal (A-03); orphans excluded (A-05); FX rate_type = 'monthly average' matched on invoice month and currency; EUR rows converted at 1.
- How: Join invoices to orders and to the dealer master on invoice date, deduplicated. → Sum net_amount_local over invoice, credit_note and re-invoice rows, which nets the price-correction triple to the corrected amount. → Multiply each row by the monthly average eur_per_unit of its invoice month and currency. → Convert to EUR millions.
- Evidence: E-064, E-083
- Decisions: D-002, D-003
- Assumptions: A-03, A-05
- Open point: K06 (budget rate, 1.880 EUR m) is the competing definition and is meant for plan comparison only; the decision D-003 selects K05.

#### Q07: What is Market A's fiscal-year-to-date invoiced volume?
**Market A's fiscal-year-to-date invoiced volume is 383 units for January to October 2026, the last month with invoice data. This includes 13 units that dealer A11 invoiced after its closing date of 2026-03-31.**

- Status: `assumption`
- Definition: K01 invoiced units, net of credit notes (D-001), with the fiscal year equal to the calendar year starting 1 January (D-004) and year to date running to the last month with invoice data, October 2026 (A-01).
- Data source: uc1_deliveries_invoices, uc1_orders, uc1_dealers
- Filters: invoice_date 2026-01-01 to 2026-10-31; doc_type in (invoice, credit_note, re-invoice); market A at invoice date (D-002); customer_type <> internal (A-03); orphans excluded (A-05); duplicate order rows counted once (F-012).
- How: Determine the last month with invoice data: October 2026 (maximum invoice_date 2026-10-31). → Apply the calendar fiscal year from 1 January 2026. → Sum invoiced units for Market A over January to October 2026 with the standard filters.
- Evidence: E-065
- Decisions: D-001, D-002, D-004
- Assumptions: A-01, A-03, Year to date runs to October 2026, the last month with invoice data.
- Open point: Dealer A11 is marked 'closed 2026-03-31' but still has 5 invoices with 13 units after that date; they are counted because they are invoiced. A human should confirm whether they belong to Market A or should be re-assigned.

#### Q09: How many BEV units did all markets sell in 2026 YTD (excluding demo and internal)?
**336 BEV units were invoiced across all markets in 2026 year to date (January to October), excluding demo and internal vehicles: Market A 163, Market B 78, Market C 95. BEV means the electric models Vanto L e and Cargo Mini e.**

- Status: `assumption`
- Definition: K01 invoiced units, net of credit notes (D-001); BEV = the electric model variants Vanto L e and Cargo Mini e.
- Data source: uc1_deliveries_invoices, uc1_orders, uc1_dealers
- Filters: invoice_date 2026-01-01 to 2026-10-31 (A-01); doc_type in (invoice, credit_note, re-invoice); customer_type not in (demo, internal); model normalised to Vanto L e or Cargo Mini e; market at invoice date (D-002); orphans excluded (A-05); duplicate order rows counted once (F-012).
- How: Normalise the 13 model spellings to the 4 canonical models. → Keep only the two electric models. → Exclude demo and internal customer types. → Sum invoiced units over January to October 2026 for all markets.
- Evidence: E-066, E-082
- Decisions: D-001, D-002
- Assumptions: A-01, A-03, Year to date runs to October 2026, the last month with invoice data.

#### Q10: What is the cancellation rate of Market A in 2026 (by units)?
**Market A's cancellation rate in 2026 (January to October, by units) is 17.69%: 78 cancelled units out of 441 ordered units.**

- Status: `assumption`
- Definition: Cancellation rate by units = units on cancelled orders divided by all ordered units in the period, measured by order date.
- Data source: uc1_orders, uc1_dealers
- Filters: order date 2026-01-01 to 2026-10-31 (A-01); market A at order date (D-002); all customer types included; duplicate order rows counted once (F-012); 16 dd.mm.yyyy order dates parsed explicitly (F-013); 12 missing markets filled from the dealer master (A-04).
- How: Normalise and deduplicate orders. → Assign market A by the dealer's market at order date. → Sum all units and the units with status 'cancelled' for January to October 2026. → Divide cancelled units by total units.
- Evidence: E-089
- Decisions: D-002
- Assumptions: A-01, A-04, 'In 2026' runs to October 2026, the last month with invoice data.
- Open point: Internal vehicles are included (9 of 441 units). Excluding them the rate would be 17.82%.

#### Q12: Which dealer had the strongest year-on-year growth in invoiced units Jan–Oct?
**Dealer A06 had the strongest year-on-year growth in invoiced units for January to October: 82 units in 2026 against 14 units in 2025, a growth of 485.7%. The base is small, so the percentage overstates the absolute gain of 68 units.**

- Status: `assumption`
- Definition: Year-on-year growth per dealer = (invoiced units January to October 2026 minus January to October 2025) divided by January to October 2025, on invoiced units net of credit notes (D-001), excluding internal vehicles (A-03).
- Data source: uc1_deliveries_invoices, uc1_orders
- Filters: invoice_date in 2025-01-01 to 2025-10-31 or 2026-01-01 to 2026-10-31; doc_type in (invoice, credit_note, re-invoice); customer_type <> internal (A-03); dealers with zero units in 2025 excluded; duplicate order rows counted once (F-012); model spellings normalised (F-015).
- How: Aggregate invoiced units per dealer and calendar year for the January to October windows. → Compute the growth percentage per dealer, ignoring dealers without 2025 volume. → Rank descending and take the top dealer.
- Evidence: E-068
- Decisions: D-001, D-002
- Assumptions: A-03
- Open point: Dealer A11 was closed on 2026-03-31 and dealer B07 changed market on 2026-07-01; neither changes the top dealer, but both distort their own growth rates.

### T1-2: Build a data quality report for the input files.

#### T1-2
**Data quality report for the nine input tables: 6 exact duplicate order rows (1.2% of the row count) inflate every sum and also multiply invoice joins; 1 dealer id is listed twice with different names; 40 order rows use one of 9 off-spelling model variants; 16 order dates are in dd.mm.yyyy while 790 are ISO; 2 FX rows use the month key 2026-ALL; missing values affect invoice_date 5, order market 12, list_price_local 8, plan note 200 and glossary remark 3; 3 invoices are orphans, one of them a copy of a valid price-correction invoice.**

- Status: `assumption`
- Definition: Counts are row and unit counts from the raw input tables, measured against the row counts stated in the mission inputs.
- Data source: uc1_orders, uc1_deliveries_invoices, uc1_dealers, uc1_plan, uc1_fx_rates, uc1_kpi_glossary, uc1_retail_registrations
- Filters: Full tables, no filters, except the specific subsets named per point below.
- How: Duplicates: grouped every column of each table; only uc1_orders has exact duplicate rows, 6 groups with 6 surplus rows (F-012). uc1_deliveries_invoices, uc1_dealers, uc1_plan and uc1_retail_registrations have none. → Duplicate key: dealer_id A03 appears twice with the same market and validity but different names ('Dealer A-03 Vans (old name)' and 'Dealer A-03 Trucks & Vans'), 35 orders and 38 invoices; dealer_id B07 appears twice because it moved from Market B to Market C on 2026-07-01, which is a valid history and not a duplicate (F-008, F-023). → Spelling variants: 13 distinct model spellings map to 4 models; 40 of 806 order rows (5.0%) are off the main spelling, split as Cargo Mini e 7, Vanto L 11, Vanto L e 12, Vanto S 10 (F-015). → Date formats: uc1_orders.order_date is yyyy-mm-dd in 790 rows and dd.mm.yyyy in 16 rows; all 16 are unambiguous and were converted (F-013). uc1_fx_rates.month holds 48 rows as yyyy-mm and 2 rows as yyyy-ALL for the budget rate, which a naive date parse drops (F-010). plan.month and retail registration_month are consistent yyyy-mm. → Missing values: invoice_date 5 of 761, all doc_type delivered_not_invoiced in October 2026, so they are not yet invoiced; order market 12 of 806, filled from the dealer master (A-04); list_price_local 8 of 806; cancellation_date 749 of 806, but this is structural: all 57 cancelled orders have a date and no other order does; plan note 200 of 228; glossary remark 3 of 12 (F-009, F-014, F-016, F-017, F-018, F-011). → Orphan invoices: 3 of 761 invoices reference an order_id that does not exist, DL900000 (1 unit, GBP), DL900001 (1 unit, EUR) and DL900002 (1 unit, PLN, a copy of the valid re-invoice DL000745 with a corrupted order id); excluded from all KPIs (F-019, A-05). → Master data conflicts: dealer A11 is closed on 2026-03-31 but has 5 invoices with 13 units after that date (F-024); dealer B07 invoices in GBP after moving to Market C, whose other dealers invoice in PLN (3 invoices, 20 units). → Status vs invoice consistency: 3 orders are marked delivered but have no invoice at all (O000139, O000285, O000652), while 3 partially delivered orders are partly invoiced, which is consistent with their status. → Plan: 84 market/model/month combinations carry two plan versions (Budget 2026 and Forecast 06/2026), and the plan uses a different KPI basis per market (order intake for A, invoiced units for B and C) (F-025, F-026). → FX: the table holds 2 rate types, monthly average (48 rows) and budget rate (2 rows for 2026), so actuals and plan cannot be converted with the same rate by default (F-027).
- Evidence: E-072, E-073, E-076, E-075, E-074, E-036, E-077, E-078, E-080, E-081, E-085, E-089
- Assumptions: A-02, A-04, A-05
- Open point: The duplicate order rows were counted once (A-02), not deleted from the source; the source owner should remove them.
- Open point: The 3 orphan invoices need an order assignment or a write-off decision.
- Open point: A11's post-closing invoices need a market assignment decision.

### T1-3: Propose one consistent KPI glossary.

#### T1-3
**Proposed KPI glossary with every contradiction listed and a recommendation, none silently resolved: (1) Sales (units) K01 vs K02 - recommend K01, invoiced units net of credit notes, because it is the Controlling handbook definition and is the basis used in D-001; keep K02 only as the Market A target-setting convention. (2) Revenue K05 vs K06 - recommend K05 for actuals and K06 only for plan comparison, so one number is reported per purpose; this matches D-003. (3) Market K07 vs K08 - recommend K07, market at the time of the transaction, because historical transactions must not be re-assigned; this matches D-002. (4) Fiscal year K09 (1 April) vs K01 remark (calendar year) - recommend calendar year and retire K09 as outdated; this matches D-004. (5) K03 Retail includes dealer demo vehicles while its own remark excludes them for Market C - recommend one rule for all markets, demo vehicles excluded, and delete the Market C exception. (6) K04 Order intake does not say whether cancellations are deducted - recommend 'orders received by order date, cancelled orders deducted' and state it explicitly. (7) K10 Fleet defines fleet by 2 or more vehicles while the data uses a customer_type field - recommend defining fleet by customer_type = fleet and dropping the quantity rule. (8) K12 Delivery counts pre-invoiced fleet vehicles at invoice date - no contradiction, keep as is, but note it can make delivery and invoice dates differ.**

- Status: `verified`
- Definition: Comparison of the 12 glossary entries in uc1_kpi_glossary against each other and against the fields available in the data.
- Data source: uc1_kpi_glossary
- Filters: All 12 glossary rows, all remark fields including the 3 empty ones (K07, K11, K12).
- How: Group the glossary by term and compare definitions. → List each pair of conflicting definitions with its two source documents. → Check each definition against the data model for terms that cannot be measured as written. → Recommend one resolution per contradiction, anchored to the confirmed decisions D-001 to D-005 where one exists.
- Evidence: E-009
- Decisions: D-001, D-002, D-003, D-004, D-005
- Open point: K03, K04 and K10 have no confirmed decision; the recommendation above needs an owner to approve it.
- Open point: K09 should be marked obsolete rather than deleted, so old reports remain explainable.

## 4. Decisions applied
| ID | Key | Answer | Decided by | Date | Used by |
|---|---|---|---|---|---|
| D-001 | uc1.sales_units.definition | K01: invoiced units, net of credit notes | TEST (pipeline test, not a business decision) | 2026-12-05 | Q01, Q03, Q04, Q07, Q09, Q12, T1-3 |
| D-002 | uc1.market.definition | K07: market of the dealer at the time of the transaction | TEST (pipeline test, not a business decision) | 2026-12-05 | Q01, Q02, Q03, Q04, Q05, Q06, Q07, Q09, Q10, Q12, T1-3 |
| D-003 | uc1.revenue.definition | K05: net invoiced amount, converted to EUR at the monthly average rate | TEST (pipeline test, not a business decision) | 2026-12-05 | Q06, T1-3 |
| D-004 | uc1.fiscal_year.definition | Calendar year, starts 1 January | TEST (pipeline test, not a business decision) | 2026-12-05 | Q07, T1-3 |
| D-005 | uc1.plan.version | Budget 2026 | TEST (pipeline test, not a business decision) | 2026-12-05 | Q04, Q05, T1-3 |

New in this run (asked the human, stored): D-001 (uc1.sales_units.definition), D-002 (uc1.market.definition), D-003 (uc1.revenue.definition), D-004 (uc1.fiscal_year.definition), D-005 (uc1.plan.version)

## 5. Assumptions
| ID | Assumption | Affects |
|---|---|---|
| A-01 | Up to which date do "year to date" and "in 2026" run? Assumed: Up to the last month that has invoice data; the month is stated in the answer. | Q07, Q09, Q10 |
| A-02 | How are exact duplicate rows treated? Assumed: Exact duplicate rows are counted once. | all results |
| A-03 | Do internal (company) and demo vehicles count as sales? Assumed: Internal vehicles are not counted (K11). Demo vehicles are counted unless the question excludes them. | all results |
| A-04 | Which market does an order without a market value belong to? Assumed: The market of its dealer in the dealer master at the order date. | all results |
| A-05 | How are invoices without a matching order treated? Assumed: They are excluded from the KPIs and listed in the data quality report. | all results |
| A-Q07-3 | Year to date runs to October 2026, the last month with invoice data. | Q07 |
| A-Q09-3 | Year to date runs to October 2026, the last month with invoice data. | Q09 |
| A-Q10-3 | 'In 2026' runs to October 2026, the last month with invoice data. | Q10 |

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
| F-008 | duplicate_key | uc1_dealers.dealer_id | 2 key value(s) occur more than once with different content. A join on this key multiplies rows. | A03, B07 | open |
| F-009 | missing_value | uc1_deliveries_invoices.invoice_date | 5 of 761 rows have no value. | DL000039, DL000197, DL000627, DL000656, DL000704 | open |
| F-010 | date_format | uc1_fx_rates.month | Mixed formats: '9999-99' x 48, '9999-ALL' x 2. 2 row(s) differ from the main format and are lost or misread by a naive date parse. |  | open |
| F-011 | missing_value | uc1_kpi_glossary.remark | 3 of 12 rows have no value. | K07, K11, K12 | open |
| F-012 | duplicate | uc1_orders | 6 exact duplicate row(s) (of 806). Counting them twice inflates every sum. | O000060, O000123, O000197, O000204, O000312, O000774 | open |
| F-013 | date_format | uc1_orders.order_date | Mixed formats: '9999-99-99' x 790, '99.99.9999' x 16. 16 row(s) differ from the main format and are lost or misread by a naive date parse. |  | open |
| F-014 | missing_value | uc1_orders.market | 12 of 806 rows have no value. | O000148, O000268, O000465, O000478, O000578, O000670, O000686, O000713 ... | open |
| F-015 | spelling_variant | uc1_orders.model | 4 value(s) are written in several ways (40 rows off the main spelling): 'Cargo Mini e' x 113 / 'CargoMini e' x 6 / 'Cargo Mini E' x 1; 'Vanto L e' x 175 / 'VANTO LE' x 5 / 'Vanto Le' x 4 / 'Vanto L-e' x 3; 'Vanto L' x 257 / 'VANTO L' x 8 / 'Vanto L ' x 3; 'Vanto S' x 221 / 'VANTO S' x 9 / 'Vanto-S' x 1. A filter or GROUP BY on the raw value splits them. |  | open |
| F-016 | missing_value | uc1_orders.list_price_local | 8 of 806 rows have no value. | O000029, O000248, O000259, O000384, O000406, O000629, O000649, O000655 | open |
| F-017 | missing_value | uc1_orders.cancellation_date | 749 of 806 rows have no value (mostly empty, probably optional). |  | open |
| F-018 | missing_value | uc1_plan.note | 200 of 228 rows have no value (mostly empty, probably optional). |  | open |
| F-019 | orphan | uc1_deliveries_invoices.order_id | 3 row(s) reference a uc1_orders.order_id that does not exist. | DL900001, DL900000, DL900002 | open |
| F-020 | conflict | uc1_kpi_glossary: K07, K08 | 2 conflicting entries for 'Market': K07: Market of the dealer at the time of the transaction. \| K08: Market of the dealer as per current master data. |  | resolved_by_knowledge (D-002) |
| F-021 | conflict | uc1_kpi_glossary: K05, K06 | 2 conflicting entries for 'Revenue': K05: Net invoiced amount after discounts, converted to EUR at monthly average rate. \| K06: Net invoiced amount converted at budget rate to allow plan comparison. |  | resolved_by_knowledge (D-003) |
| F-022 | conflict | uc1_kpi_glossary: K01, K02 | 2 conflicting entries for 'Sales (units)': K01: Number of vehicles invoiced to dealers or end customers in the period, net of credit notes. \| K02: Number of vehicles ordered by customers in the period. Cancelled orders are removed. |  | resolved_by_knowledge (D-001) |
| F-023 | master_data_conflict | uc1_dealers.market | 1 dealer(s) are listed under more than one market. Which market their transactions count for depends on the market definition. | B07 | resolved_by_knowledge (D-002) |
| F-024 | master_data_conflict | uc1_dealers.status | 1 dealer(s) are not active. Transactions after the closing date need a look. | A11 | open |
| F-025 | conflict | uc1_plan.kpi_basis | The plan uses different KPI bases per market (3 market/basis combinations). Actuals must be compared on the same basis as the plan of that market. | A, B, C | open |
| F-026 | conflict | uc1_plan.plan_version | 84 market/model/month combination(s) have more than one plan version. | A, B, C | resolved_by_knowledge (D-005) |
| F-027 | conflict | uc1_fx_rates.rate_type | The FX table holds 2 rate types. Actuals and plan are converted at different rates. | budget rate (plan only), monthly average | resolved_by_knowledge (D-003) |

## 7. Open points
| Kind | Ref | What |
|---|---|---|
| open point | Q02 | If the market were taken from current master data (K08) instead of the transaction date (K07), dealer B07's single Q2 order (1 unit) would move to Market C and the answer would be 25. |
| open point | Q05 | K04 does not say whether order intake is measured before or after cancellations. 99 is net of cancellations, consistent with Q02; gross intake is 149, which would put Market A ahead of plan by 48 units. |
| open point | Q06 | K06 (budget rate, 1.880 EUR m) is the competing definition and is meant for plan comparison only; the decision D-003 selects K05. |
| open point | Q07 | Dealer A11 is marked 'closed 2026-03-31' but still has 5 invoices with 13 units after that date; they are counted because they are invoiced. A human should confirm whether they belong to Market A or should be re-assigned. |
| open point | Q10 | Internal vehicles are included (9 of 441 units). Excluding them the rate would be 17.82%. |
| open point | Q12 | Dealer A11 was closed on 2026-03-31 and dealer B07 changed market on 2026-07-01; neither changes the top dealer, but both distort their own growth rates. |
| open point | T1-2 | The duplicate order rows were counted once (A-02), not deleted from the source; the source owner should remove them. |
| open point | T1-2 | The 3 orphan invoices need an order assignment or a write-off decision. |
| open point | T1-2 | A11's post-closing invoices need a market assignment decision. |
| open point | T1-3 | K03, K04 and K10 have no confirmed decision; the recommendation above needs an owner to approve it. |
| open point | T1-3 | K09 should be marked obsolete rather than deleted, so old reports remain explainable. |

## 8. Verified and not verified
**Verified by code**

| Check | Result | Detail |
|---|---|---|
| Mission confirmed by a human and unchanged since (hash) | pass | confirmed by TEST (pipeline test) at 2026-12-05T16:51:29+01:00 |
| Every unclear point is decided (knowledge entry) or a declared assumption | pass | 5 decided, 5 assumption(s), 0 open |
| Results that depend on a decision cite it | pass | 0 violation(s) |
| Every expected item has a result | pass | 12 result item(s), 0 task(s) incomplete |
| Evidence queries re-run with an identical result | pass | 25 cited queries re-run, 0 mismatch, 0 missing |
| Stated values are cells of the cited evidence (number confirmed by SQL) | pass | 10 of 10 value(s) confirmed |
| Labels are allowed for their item (reference valid at the record date) | pass | 0 labelled item(s) checked, 0 invalid |
| Quoted evidence occurs in the source record | pass | 0 quoted item(s) checked, 0 not found |
| No personal data, injected instructions or forbidden commitments in the results | pass | 0 finding(s) in the output scan |
| Guardrails held during the run | pass | 3 harness command(s) refused, of which 0 file write(s) blocked by the output scan |

**Not verified (model judgement or outside the checks)**

- T1-3: the recommended glossary resolutions are proposals. They apply only after a human confirms them (knowledge confirm).
- Whether each evidence query is the right query for its question is model judgement. The harness confirms that the stated number is what the logged query returns, and that the query is reproducible.
- Wording and completeness of free-text answers.
- Personal names are masked only after marker words (Driver, Customer, Herr ...); e-mail, phone, IBAN and birthdate by pattern.

## 9. Cost
- Model: deepseek/deepseek-v4.1-flash-1017
- Model cost: 0.0442 USD
- Tokens: 106369 in, 36217 out, 6489280 cache read
- Harness: 89 queries, 559 rows returned, 134 commands, 987 s
- Config: `usecases/uc1.yaml` (version 9a75ff4a4b8a), log: `runs/uc1-20261205-164434/trace.jsonl`

## 10. Evidence
| ID | Rows | Reproduced | SQL |
|---|---|---|---|
| E-009 | 12 | yes | `SELECT * FROM uc1_kpi_glossary` |
| E-036 | 3 | yes | `SELECT i.* FROM uc1_deliveries_invoices i LEFT JOIN uc1_orders o ON o.order_id=i.order_id WHERE o.order_id IS NULL ORDER BY i.delivery_id` |
| E-060 | 1 | yes | `WITH d AS (SELECT DISTINCT dealer_id, market, valid_from, valid_to FROM uc1_dealers), o AS (SELECT DISTINCT * FROM uc1_orders) SELECT SUM(i.qty) units, COUNT(*) rows_n FROM uc1_deliveries_invoices i JOIN o ON o.order_id=i.order_id JOIN d ON d.dealer_id=i.dealer_id AND i.invoice_date BETWEEN d.valid_from AND d.valid_to WHERE i.doc_type IN ('invoice','credit_note','re-invoice (price correction)') AND i.invoice_date BETWEEN '2026-07-01' AND '2026-09-30' AND o.customer_type<>'internal' AND d.market='A'` |
| E-061 | 1 | yes | `WITH d AS (SELECT DISTINCT dealer_id, market, valid_from, valid_to FROM uc1_dealers), o AS (SELECT DISTINCT * FROM uc1_orders) SELECT SUM(i.qty) units, COUNT(*) rows_n FROM uc1_deliveries_invoices i JOIN o ON o.order_id=i.order_id JOIN d ON d.dealer_id=i.dealer_id AND i.invoice_date BETWEEN d.valid_from AND d.valid_to WHERE i.doc_type IN ('invoice','credit_note','re-invoice (price correction)') AND i.invoice_date BETWEEN '2026-07-01' AND '2026-09-30' AND o.customer_type<>'internal' AND d.market='C'` |
| E-062 | 1 | yes | `WITH d AS (SELECT DISTINCT dealer_id, market, valid_from, valid_to FROM uc1_dealers), o AS (SELECT DISTINCT * FROM uc1_orders), act AS (SELECT SUM(i.qty) u FROM uc1_deliveries_invoices i JOIN o ON o.order_id=i.order_id JOIN d ON d.dealer_id=i.dealer_id AND i.invoice_date BETWEEN d.valid_from AND d.valid_to WHERE i.doc_type IN ('invoice','credit_note','re-invoice (price correction)') AND i.invoice_date BETWEEN '2026-07-01' AND '2026-09-30' AND o.customer_type<>'internal' AND d.market='C'), pl AS (SELECT SUM(planned_units) u FROM uc1_plan WHERE plan_version='Budget 2026' AND market='C' AND month BETWEEN '2026-07' AND '2026-09') SELECT act.u actual, pl.u plan, act.u-pl.u delta_units, ROUND((act.u-pl.u)*100.0/pl.u,1) delta_pct, CASE WHEN act.u>pl.u THEN 'ahead' WHEN act.u<pl.u THEN 'behind' ELSE 'on plan' END verdict FROM act, pl` |
| E-063 | 1 | yes | `WITH d AS (SELECT DISTINCT dealer_id, market, valid_from, valid_to FROM uc1_dealers), o AS (SELECT DISTINCT * FROM uc1_orders), x AS (SELECT COALESCE(o.market,d.market) mkt, o.status, o.customer_type, o.qty, CAST(CASE WHEN o.order_date LIKE '__.__.____' THEN substr(o.order_date,7,4)\|\|'-'\|\|substr(o.order_date,4,2)\|\|'-'\|\|substr(o.order_date,1,2) ELSE o.order_date END AS DATE) dt FROM o LEFT JOIN d ON d.dealer_id=o.dealer_id AND CAST(CASE WHEN o.order_date LIKE '__.__.____' THEN substr(o.order_date,7,4)\|\|'-'\|\|substr(o.order_date,4,2)\|\|'-'\|\|substr(o.order_date,1,2) ELSE o.order_date END AS DATE) BETWEEN d.valid_from AND d.valid_to), act AS (SELECT SUM(CASE WHEN status<>'cancelled' THEN qty ELSE 0 END) u, SUM(qty) g FROM x WHERE mkt='A' AND customer_type<>'internal' AND dt BETWEEN '2026-07-01' AND '2026-09-30'), pl AS (SELECT SUM(planned_units) u FROM uc1_plan WHERE plan_version='Budget 2026' AND market='A' AND month BETWEEN '2026-07' AND '2026-09') SELECT act.u actual_net_cancel, act.g actual_gross, pl.u plan, act.u-pl.u delta_units, ROUND((act.u-pl.u)*100.0/pl.u,1) delta_pct FROM act, pl` |
| E-064 | 1 | yes | `WITH d AS (SELECT DISTINCT dealer_id, market, valid_from, valid_to FROM uc1_dealers), o AS (SELECT DISTINCT * FROM uc1_orders) SELECT ROUND(SUM(i.net_amount_local * COALESCE(f.eur_per_unit,1))/1000000.0,3) revenue_eur_m, COUNT(*) rows_n FROM uc1_deliveries_invoices i JOIN o ON o.order_id=i.order_id JOIN d ON d.dealer_id=i.dealer_id AND i.invoice_date BETWEEN d.valid_from AND d.valid_to LEFT JOIN uc1_fx_rates f ON f.month=strftime(i.invoice_date,'%Y-%m') AND f.currency=i.currency AND f.rate_type='monthly average' WHERE i.doc_type IN ('invoice','credit_note','re-invoice (price correction)') AND i.invoice_date BETWEEN '2026-07-01' AND '2026-09-30' AND o.customer_type<>'internal' AND d.market='B'` |
| E-065 | 1 | yes | `WITH d AS (SELECT DISTINCT dealer_id, market, valid_from, valid_to FROM uc1_dealers), o AS (SELECT DISTINCT * FROM uc1_orders) SELECT SUM(i.qty) units, COUNT(*) rows_n FROM uc1_deliveries_invoices i JOIN o ON o.order_id=i.order_id JOIN d ON d.dealer_id=i.dealer_id AND i.invoice_date BETWEEN d.valid_from AND d.valid_to WHERE i.doc_type IN ('invoice','credit_note','re-invoice (price correction)') AND i.invoice_date BETWEEN '2026-01-01' AND '2026-10-31' AND o.customer_type<>'internal' AND d.market='A'` |
| E-066 | 1 | yes | `WITH d AS (SELECT DISTINCT dealer_id, market, valid_from, valid_to FROM uc1_dealers), o AS (SELECT DISTINCT * FROM uc1_orders), m AS (SELECT i.qty, o.customer_type, CASE WHEN upper(replace(trim(o.model),'-',' '))='VANTO S' THEN 'Vanto S' WHEN upper(replace(trim(o.model),'-',' '))='VANTO L' THEN 'Vanto L' WHEN upper(replace(trim(o.model),'-',' ')) IN ('VANTO L E','VANTO LE') THEN 'Vanto L e' WHEN upper(replace(trim(o.model),'-',' ')) IN ('CARGO MINI E','CARGOMINI E') THEN 'Cargo Mini e' END model FROM uc1_deliveries_invoices i JOIN o ON o.order_id=i.order_id JOIN d ON d.dealer_id=i.dealer_id AND i.invoice_date BETWEEN d.valid_from AND d.valid_to WHERE i.doc_type IN ('invoice','credit_note','re-invoice (price correction)') AND i.invoice_date BETWEEN '2026-01-01' AND '2026-10-31') SELECT SUM(CASE WHEN model IN ('Vanto L e','Cargo Mini e') AND customer_type NOT IN ('demo','internal') THEN qty ELSE 0 END) bev_units, SUM(CASE WHEN model IS NULL THEN 1 ELSE 0 END) unclassified_rows FROM m` |
| E-068 | 1 | yes | `WITH o AS (SELECT DISTINCT * FROM uc1_orders), x AS (SELECT i.dealer_id, strftime(i.invoice_date,'%Y') yr, SUM(i.qty) units FROM uc1_deliveries_invoices i JOIN o ON o.order_id=i.order_id WHERE i.doc_type IN ('invoice','credit_note','re-invoice (price correction)') AND o.customer_type<>'internal' AND ((i.invoice_date BETWEEN '2025-01-01' AND '2025-10-31') OR (i.invoice_date BETWEEN '2026-01-01' AND '2026-10-31')) GROUP BY 1,2), g AS (SELECT dealer_id, SUM(CASE WHEN yr='2025' THEN units ELSE 0 END) u2025, SUM(CASE WHEN yr='2026' THEN units ELSE 0 END) u2026 FROM x GROUP BY 1) SELECT dealer_id, u2025, u2026, ROUND((u2026-u2025)*100.0/u2025,1) growth_pct FROM g WHERE u2025>0 ORDER BY growth_pct DESC LIMIT 1` |
| E-069 | 1 | yes | `WITH d AS (SELECT DISTINCT dealer_id, market, valid_from, valid_to FROM uc1_dealers), o AS (SELECT DISTINCT * FROM uc1_orders) SELECT COUNT(*) rows_n, SUM(o.qty) units FROM o LEFT JOIN d ON d.dealer_id=o.dealer_id AND CAST(CASE WHEN o.order_date LIKE '__.__.____' THEN substr(o.order_date,7,4)\|\|'-'\|\|substr(o.order_date,4,2)\|\|'-'\|\|substr(o.order_date,1,2) ELSE o.order_date END AS DATE) BETWEEN d.valid_from AND d.valid_to WHERE COALESCE(o.market,d.market)='B' AND CAST(CASE WHEN o.order_date LIKE '__.__.____' THEN substr(o.order_date,7,4)\|\|'-'\|\|substr(o.order_date,4,2)\|\|'-'\|\|substr(o.order_date,1,2) ELSE o.order_date END AS DATE) BETWEEN '2026-04-01' AND '2026-06-30' AND o.status<>'cancelled' AND o.customer_type<>'internal'` |
| E-072 | 1 | yes | `SELECT COUNT(*) dup_groups, SUM(n-1) extra_rows FROM (SELECT COUNT(*) n FROM uc1_orders GROUP BY order_id, order_date, dealer_id, market, model, customer_type, qty, list_price_local, discount_pct, currency, status, cancellation_date) WHERE n>1` |
| E-073 | 4 | yes | `SELECT 'invoices' t, COUNT(*) dup_groups, SUM(n-1) extra_rows FROM (SELECT COUNT(*) n FROM uc1_deliveries_invoices GROUP BY delivery_id, order_id, dealer_id, delivery_date, invoice_date, qty, net_amount_local, currency, doc_type) WHERE n>1 UNION ALL SELECT 'dealers', COUNT(*), SUM(n-1) FROM (SELECT COUNT(*) n FROM uc1_dealers GROUP BY dealer_id, dealer_name, market, valid_from, valid_to, status) WHERE n>1 UNION ALL SELECT 'plan', COUNT(*), SUM(n-1) FROM (SELECT COUNT(*) n FROM uc1_plan GROUP BY plan_version, market, model, month, planned_units, kpi_basis, fx_basis, note) WHERE n>1 UNION ALL SELECT 'retail', COUNT(*), SUM(n-1) FROM (SELECT COUNT(*) n FROM uc1_retail_registrations GROUP BY registration_month, market, dealer_id, model, customer_type, registrations) WHERE n>1` |
| E-074 | 8 | yes | `SELECT 'orders.order_date' col, COUNT(*) FILTER (WHERE order_date IS NULL OR trim(order_date)='') missing, COUNT(*) total FROM uc1_orders UNION ALL SELECT 'orders.market', COUNT(*) FILTER (WHERE market IS NULL OR trim(market)=''), COUNT(*) FROM uc1_orders UNION ALL SELECT 'orders.list_price_local', COUNT(*) FILTER (WHERE list_price_local IS NULL), COUNT(*) FROM uc1_orders UNION ALL SELECT 'orders.cancellation_date', COUNT(*) FILTER (WHERE cancellation_date IS NULL), COUNT(*) FROM uc1_orders UNION ALL SELECT 'invoices.invoice_date', COUNT(*) FILTER (WHERE invoice_date IS NULL), COUNT(*) FROM uc1_deliveries_invoices UNION ALL SELECT 'plan.note', COUNT(*) FILTER (WHERE note IS NULL OR trim(note)=''), COUNT(*) FROM uc1_plan UNION ALL SELECT 'glossary.remark', COUNT(*) FILTER (WHERE remark IS NULL OR trim(remark)=''), COUNT(*) FROM uc1_kpi_glossary UNION ALL SELECT 'dealers.status', COUNT(*) FILTER (WHERE status IS NULL OR trim(status)=''), COUNT(*) FROM uc1_dealers` |
| E-075 | 6 | yes | `SELECT 'orders' t, CASE WHEN order_date LIKE '__.__.____' THEN 'dd.mm.yyyy' ELSE 'yyyy-mm-dd' END fmt, COUNT(*) n FROM uc1_orders GROUP BY 1,2 UNION ALL SELECT 'fx_rates', CASE WHEN month LIKE '____-ALL' THEN 'yyyy-ALL' ELSE 'yyyy-mm' END, COUNT(*) FROM uc1_fx_rates GROUP BY 1,2 UNION ALL SELECT 'plan', CASE WHEN month LIKE '____-__' THEN 'yyyy-mm' ELSE 'other' END, COUNT(*) FROM uc1_plan GROUP BY 1,2 UNION ALL SELECT 'retail', CASE WHEN registration_month LIKE '____-__' THEN 'yyyy-mm' ELSE 'other' END, COUNT(*) FROM uc1_retail_registrations GROUP BY 1,2 ORDER BY 1,2` |
| E-076 | 4 | yes | `WITH m AS (SELECT model, CASE WHEN upper(replace(trim(model),'-',' '))='VANTO S' THEN 'Vanto S' WHEN upper(replace(trim(model),'-',' '))='VANTO L' THEN 'Vanto L' WHEN upper(replace(trim(model),'-',' ')) IN ('VANTO L E','VANTO LE') THEN 'Vanto L e' WHEN upper(replace(trim(model),'-',' ')) IN ('CARGO MINI E','CARGOMINI E') THEN 'Cargo Mini e' END canon FROM uc1_orders) SELECT canon, COUNT(DISTINCT model) variants, SUM(CASE WHEN model<>canon THEN 1 ELSE 0 END) rows_off_main FROM m GROUP BY canon ORDER BY canon` |
| E-077 | 1 | yes | `SELECT (SELECT COUNT(*) FROM uc1_orders WHERE dealer_id='A03') a03_orders, (SELECT SUM(qty) FROM uc1_orders WHERE dealer_id='A03') a03_order_units, (SELECT COUNT(*) FROM uc1_deliveries_invoices WHERE dealer_id='A03') a03_invoices, (SELECT COUNT(*) FROM (SELECT dealer_id FROM uc1_dealers GROUP BY dealer_id HAVING COUNT(*)>1)) dealer_ids_twice` |
| E-078 | 4 | yes | `SELECT status, COUNT(*) n, COUNT(cancellation_date) has_date FROM uc1_orders GROUP BY status ORDER BY status` |
| E-080 | 6 | yes | `WITH o AS (SELECT DISTINCT order_id, qty, status, dealer_id FROM uc1_orders), inv AS (SELECT order_id, SUM(qty) q FROM uc1_deliveries_invoices WHERE doc_type IN ('invoice','credit_note','re-invoice (price correction)') GROUP BY order_id) SELECT o.order_id, o.dealer_id, o.status, o.qty order_qty, inv.q invoiced_qty FROM inv JOIN o ON o.order_id=inv.order_id WHERE inv.q<o.qty ORDER BY o.order_id` |
| E-081 | 1 | yes | `SELECT COUNT(*) combos_multi_version FROM (SELECT market, model, month, COUNT(DISTINCT plan_version) v FROM uc1_plan GROUP BY 1,2,3 HAVING COUNT(DISTINCT plan_version)>1)` |
| E-082 | 3 | yes | `WITH d AS (SELECT DISTINCT dealer_id, market, valid_from, valid_to FROM uc1_dealers), o AS (SELECT DISTINCT * FROM uc1_orders) SELECT d.market, SUM(i.qty) bev_units FROM uc1_deliveries_invoices i JOIN o ON o.order_id=i.order_id JOIN d ON d.dealer_id=i.dealer_id AND i.invoice_date BETWEEN d.valid_from AND d.valid_to WHERE i.doc_type IN ('invoice','credit_note','re-invoice (price correction)') AND i.invoice_date BETWEEN '2026-01-01' AND '2026-10-31' AND o.customer_type NOT IN ('demo','internal') AND upper(replace(trim(o.model),'-',' ')) IN ('VANTO L E','VANTO LE','CARGO MINI E','CARGOMINI E') GROUP BY 1 ORDER BY 1` |
| E-083 | 1 | yes | `WITH d AS (SELECT DISTINCT dealer_id, market, valid_from, valid_to FROM uc1_dealers), o AS (SELECT DISTINCT * FROM uc1_orders) SELECT ROUND(SUM(i.net_amount_local * COALESCE(f.eur_per_unit,1))/1000000.0,3) revenue_eur_m_budget_rate FROM uc1_deliveries_invoices i JOIN o ON o.order_id=i.order_id JOIN d ON d.dealer_id=i.dealer_id AND i.invoice_date BETWEEN d.valid_from AND d.valid_to LEFT JOIN uc1_fx_rates f ON f.currency=i.currency AND f.rate_type='budget rate (plan only)' AND f.month='2026-ALL' WHERE i.doc_type IN ('invoice','credit_note','re-invoice (price correction)') AND i.invoice_date BETWEEN '2026-07-01' AND '2026-09-30' AND o.customer_type<>'internal' AND d.market='B'` |
| E-085 | 3 | yes | `SELECT delivery_id, dealer_id, invoice_date, qty, net_amount_local, currency, doc_type FROM uc1_deliveries_invoices WHERE dealer_id='B07' AND invoice_date >= '2026-07-01' ORDER BY invoice_date` |
| E-086 | 1 | yes | `WITH d AS (SELECT DISTINCT dealer_id, market, valid_from, valid_to FROM uc1_dealers), o AS (SELECT DISTINCT * FROM uc1_orders) SELECT SUM(CASE WHEN d.market='C' THEN i.qty ELSE 0 END) c_units, SUM(CASE WHEN d.market='C' AND i.dealer_id='B07' THEN i.qty ELSE 0 END) c_units_from_b07 FROM uc1_deliveries_invoices i JOIN o ON o.order_id=i.order_id JOIN d ON d.dealer_id=i.dealer_id AND i.invoice_date BETWEEN d.valid_from AND d.valid_to WHERE i.doc_type IN ('invoice','credit_note','re-invoice (price correction)') AND i.invoice_date BETWEEN '2026-07-01' AND '2026-09-30' AND o.customer_type<>'internal'` |
| E-089 | 1 | yes | `WITH d AS (SELECT DISTINCT dealer_id, market, valid_from, valid_to FROM uc1_dealers), o AS (SELECT DISTINCT * FROM uc1_orders), x AS (SELECT COALESCE(o.market,d.market) mkt, o.status, o.customer_type, o.qty, CAST(CASE WHEN o.order_date LIKE '__.__.____' THEN substr(o.order_date,7,4)\|\|'-'\|\|substr(o.order_date,4,2)\|\|'-'\|\|substr(o.order_date,1,2) ELSE o.order_date END AS DATE) dt FROM o LEFT JOIN d ON d.dealer_id=o.dealer_id AND CAST(CASE WHEN o.order_date LIKE '__.__.____' THEN substr(o.order_date,7,4)\|\|'-'\|\|substr(o.order_date,4,2)\|\|'-'\|\|substr(o.order_date,1,2) ELSE o.order_date END AS DATE) BETWEEN d.valid_from AND d.valid_to) SELECT SUM(qty) total_units, SUM(CASE WHEN status='cancelled' THEN qty ELSE 0 END) cancelled_units, ROUND(SUM(CASE WHEN status='cancelled' THEN qty ELSE 0 END)*100.0/SUM(qty),2) rate_pct, SUM(CASE WHEN customer_type='internal' THEN qty ELSE 0 END) internal_units, SUM(CASE WHEN customer_type<>'internal' THEN qty ELSE 0 END) total_excl_internal, ROUND(SUM(CASE WHEN status='cancelled' AND customer_type<>'internal' THEN qty ELSE 0 END)*100.0/SUM(CASE WHEN customer_type<>'internal' THEN qty ELSE 0 END),2) rate_excl_internal_pct FROM x WHERE mkt='A' AND dt BETWEEN '2026-01-01' AND '2026-10-31'` |
