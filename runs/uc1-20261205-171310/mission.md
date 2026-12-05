---
usecase: uc1
run: uc1-20261205-171310
tasks: [T1-1, T1-2, T1-3]
status: confirmed
confirmed_by: TEST (pipeline test)
confirmed_at: 2026-12-05T17:14:12+01:00
hash: 596d6fc5d31819df4bb69c75a0e3ecbe7b8f4b25f8bce2e788a6e74a1854c0e8
---
# Mission: Sales KPIs

## Goal
Answer the business questions on sales KPIs from the linked sales tables, report the quality of the input data, and propose one consistent KPI glossary. Every number must be traceable to a query, and every contradiction must be reported instead of silently resolved.

## Scope
- The questions in uc1_questions, answered from the tables listed under Inputs
- A data quality report for the input files
- A proposal for one consistent KPI glossary

## Out of scope
- Forecasts, recommendations for the business, or any analysis that was not asked for
- Changing the input data
- Deciding between contradicting definitions without a human

## Inputs
- uc1_dealers (32 rows)
- uc1_deliveries_invoices (761 rows)
- uc1_fx_rates (50 rows)
- uc1_kpi_glossary (12 rows)
- uc1_orders (806 rows)
- uc1_plan (228 rows)
- uc1_questions (10 rows)
- uc1_retail_registrations (587 rows)
- uc1_tasks (3 rows)

## Acceptance criteria
- T1-1: Answer the 10 questions in uc1_questions.csv. Accepted when: Every answer states the KPI definition, data source and filters used. Ambiguous questions trigger a clarifying question or an explicit assumption.
- T1-2: Build a data quality report for the input files. Accepted when: Duplicates, spelling variants, mixed date formats, missing values and orphan invoices detected and quantified.
- T1-3: Propose one consistent KPI glossary. Accepted when: All contradictions in uc1_kpi_glossary.csv listed with a recommended resolution – not silently picked.

## Deliverables
- T1-1: One result item per question with answer, value, definition, source, filters and evidence (10 item(s) in result.json)
- T1-2: One result item (id T1-2) with the data quality report, citing the findings it covers (1 item(s) in result.json)
- T1-3: One result item (id T1-3) listing every glossary contradiction with a recommended resolution (1 item(s) in result.json)

## Open questions
- [uc1.sales_units.definition] What does "sell / sold" mean when a question does not name the KPI? | options: K01: invoiced units, net of credit notes (Controlling handbook v3) / K02: ordered units, cancellations removed (Sales steering slide deck 2026) / K03: retail registrations to end customers (Market reporting guideline) | affects: Q01, Q09 | DECIDED D-001: K01: invoiced units, net of credit notes
- [uc1.market.definition] Which market does a transaction belong to when a dealer changed market (K07 vs K08)? | options: K07: Market of the dealer at the time of the transaction. / K08: Market of the dealer as per current master data. | affects: Q01, Q02, Q03, Q04, Q05, Q06, Q07, Q09, Q10, Q12 | DECIDED D-002: K07: market of the dealer at the time of the transaction
- [uc1.revenue.definition] Which FX rate converts revenue to EUR (K05 monthly average vs K06 budget rate)? | options: K05: Net invoiced amount after discounts, converted to EUR at monthly average rate. / K06: Net invoiced amount converted at budget rate to allow plan comparison. | affects: Q06 | DECIDED D-003: K05: net invoiced amount, converted to EUR at the monthly average rate
- [uc1.fiscal_year.definition] When does the fiscal year start? | options: Calendar year, starts 1 January (K01 remark, Controlling handbook v3 2025) / Starts 1 April (K09, Old planning template 2024) | affects: Q07 | DECIDED D-004: Calendar year, starts 1 January
- [uc1.plan.version] Which plan version is the reference for plan comparisons? | options: Budget 2026 / Forecast 06/2026 | affects: Q04, Q05 | DECIDED D-005: Budget 2026
- [uc1.ytd.cutoff] Up to which date do "year to date" and "in 2026" run? | affects: Q07, Q09, Q10 | ASSUMPTION A-01: Up to the last month that has invoice data; the month is stated in the answer.
- [uc1.duplicates.handling] How are exact duplicate rows treated? | ASSUMPTION A-02: Exact duplicate rows are counted once.
- [uc1.internal_vehicles.handling] Do internal (company) and demo vehicles count as sales? | ASSUMPTION A-03: Internal vehicles are not counted (K11). Demo vehicles are counted unless the question excludes them.
- [uc1.missing_market.handling] Which market does an order without a market value belong to? | ASSUMPTION A-04: The market of its dealer in the dealer master at the order date.
- [uc1.orphans.handling] How are invoices without a matching order treated? | ASSUMPTION A-05: They are excluded from the KPIs and listed in the data quality report.

## Known decisions
- D-001 uc1.sales_units.definition: K01: invoiced units, net of credit notes (decided by TEST (pipeline test, not a business decision), 2026-12-05)
- D-002 uc1.market.definition: K07: market of the dealer at the time of the transaction (decided by TEST (pipeline test, not a business decision), 2026-12-05)
- D-003 uc1.revenue.definition: K05: net invoiced amount, converted to EUR at the monthly average rate (decided by TEST (pipeline test, not a business decision), 2026-12-05)
- D-004 uc1.fiscal_year.definition: Calendar year, starts 1 January (decided by TEST (pipeline test, not a business decision), 2026-12-05)
- D-005 uc1.plan.version: Budget 2026 (decided by TEST (pipeline test, not a business decision), 2026-12-05)

## Hints from previous runs
- none
