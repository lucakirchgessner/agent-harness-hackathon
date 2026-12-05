# Decisions

Fixed format, parsed by `harness.py knowledge`. One entry per unclear point, lookup by key.
Only entries with `status: confirmed` are applied. Entries are never deleted, only superseded.

## D-001 uc1.sales_units.definition
- question: What does "sell / sold" mean when a question does not name the KPI?
- answer: K01: invoiced units, net of credit notes
- reason: Test reading; Controlling handbook v3 is the governing source
- source: Reading used in reference/uc1_musterloesung.md
- decided_by: TEST (pipeline test, not a business decision)
- date: 2026-12-05
- status: confirmed
- scope: uc1
- run: uc1-20261205-164434

## D-002 uc1.market.definition
- question: Which market does a transaction belong to when a dealer changed market (K07 vs K08)?
- answer: K07: market of the dealer at the time of the transaction
- reason: Test reading; time-based, covers dealer B07 moving from B to C on 2026-07-01
- source: Reading used in reference/uc1_musterloesung.md
- decided_by: TEST (pipeline test, not a business decision)
- date: 2026-12-05
- status: confirmed
- scope: uc1
- run: uc1-20261205-164434

## D-003 uc1.revenue.definition
- question: Which FX rate converts revenue to EUR (K05 monthly average vs K06 budget rate)?
- answer: K05: net invoiced amount, converted to EUR at the monthly average rate
- reason: Test reading; Controlling handbook v3
- source: Reading used in reference/uc1_musterloesung.md
- decided_by: TEST (pipeline test, not a business decision)
- date: 2026-12-05
- status: confirmed
- scope: uc1
- run: uc1-20261205-164434

## D-004 uc1.fiscal_year.definition
- question: When does the fiscal year start?
- answer: Calendar year, starts 1 January
- reason: Test reading; K01 remark, newer than K09 (2024 template)
- source: Reading used in reference/uc1_musterloesung.md
- decided_by: TEST (pipeline test, not a business decision)
- date: 2026-12-05
- status: confirmed
- scope: uc1
- run: uc1-20261205-164434

## D-005 uc1.plan.version
- question: Which plan version is the reference for plan comparisons?
- answer: Budget 2026
- reason: Test reading; the full-year plan
- source: Reading used in reference/uc1_musterloesung.md
- decided_by: TEST (pipeline test, not a business decision)
- date: 2026-12-05
- status: confirmed
- scope: uc1
- run: uc1-20261205-164434
