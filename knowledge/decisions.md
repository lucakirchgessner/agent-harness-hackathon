# Decisions and Open Questions

Run-generated open questions are appended below with a run ID.
## 20261205_131657_uc1_sales
- Offen: Mit neuem, nicht offengelegtem OpenRouter-Key erneut live ausführen.

## 20261205_131824_uc1_sales
- Offen: Mit neuem, nicht offengelegtem OpenRouter-Key erneut live ausführen.

## 20261205_131835_uc2_workshop
- Offen: Mit neuem, nicht offengelegtem OpenRouter-Key erneut live ausführen.

## 20261205_132453_uc1_sales
- Offen: Mit neuem, nicht offengelegtem OpenRouter-Key erneut live ausführen.

## 20261205_132503_uc2_workshop
- Offen: Mit neuem, nicht offengelegtem OpenRouter-Key erneut live ausführen.

## 20261205_132700_uc1_sales
- Offen: Mit neuem, nicht offengelegtem OpenRouter-Key erneut live ausführen.

## 20261205_132820_uc1_sales
- Offen: LIMITATION: Only partial excerpts of 5 key data files provided (80 of 806 orders, 80 of 761 invoices, etc.). Cannot calculate verified full-dataset aggregates without complete files. Request reproducible calculation using complete datasets.
- Offen: Q08 and Q11 are missing from uc1_questions.csv. Confirm whether this is intentional or if questions should be renumbered.
- Offen: Fiscal year definition: K01 states calendar year, K09 states April start. Confirm which definition is binding for 'fiscal-year-to-date' in Q07.
- Offen: Revenue FX conversion: K05 specifies monthly average rate, K06 specifies budget rate. Confirm which rate applies to Q06 actual revenue calculation.
- Offen: Market attribution: K07 uses transaction-time market, K08 uses current master data. Confirm rule for dealer B07 operating in both B and C markets.
- Offen: Sales definition conflict: K01 defines as invoiced units, K02 defines as order intake. Confirm which applies to Q01 'vans sold'.
- Offen: Retail definition for Market C: K03 states Market C excludes dealer demo from retail. Confirm whether this applies to Q09 BEV calculation.
- Offen: Order intake cancellations: K04 does not specify whether cancellations are deducted. Q02 explicitly asks for 'net of cancellations'. Confirm calculation method.
- Offen: Spelling variants in model field: 'Vanto L e', 'Vanto L-e', 'VANTO LE', 'Vanto Le' and others. Confirm whether these represent identical products or require separate counting.
- Offen: BEV identification: No explicit BEV flag in data. Assumption required: models ending in 'e' or 'E' are BEV (Vanto L e, Cargo Mini e, etc.). Confirm.
- Offen: Internal vehicles treatment: K11 states company vehicles excluded from sales. Customer_type 'internal' found in orders. Confirm exclusion applies to all KPIs.
- Offen: Orphan invoices: 3 delivery/invoice records reference order_ids not present in orders file. Confirm handling: exclude from counts or investigate missing orders.
- Offen: Duplicate orders: 12 rows form exact duplicate groups. Confirm whether these represent data errors (count once) or legitimate separate transactions (count all).
- Offen: Missing market values: 12 orders have blank market field. Confirm whether these should be excluded or if market can be inferred from dealer_id.
- Offen: Cancellation_date format: Appears to contain phone numbers in excerpt (data masking artifact). Request clean date values for cancellation rate calculation in Q10.
- Offen: Q12 year-on-year comparison: Requires 2025 Jan-Oct and 2026 Jan-Oct data. Confirm complete historical data availability for all dealers.

## 20261205_133855_821232_uc1_sales
- Offen: Mit neuem, nicht offengelegtem OpenRouter-Key erneut live ausführen.
- Offen: Fiscal year is described as calendar year in the glossary; confirm whether that definition is binding.
- Offen: Q08 and Q11 are absent from the question IDs; do not invent questions.

## 20261205_154843_478881_input_20261205_154843_471197
Question: Remove user-confirmed semantic duplicate rows
Decision: {'cases.csv': [3]}
Type: answered
