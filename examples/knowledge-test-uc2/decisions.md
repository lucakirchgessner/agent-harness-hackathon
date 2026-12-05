# Decisions

Fixed format, parsed by `harness.py knowledge`. One entry per unclear point, lookup by key.
Only entries with `status: confirmed` are applied. Entries are never deleted, only superseded.

## D-001 uc2.warranty.market_c
- question: Which warranty period applies in Market C (standard policy vs the Market C dealer letter)?
- answer: 24 months or 100,000 km (Warranty policy 2025, standard)
- reason: Conservative and auditable: only the approved standard policy is applied; the Market C dealer letter (36 months) stays flagged as an unresolved, unapproved conflict.
- source: Warranty policy 2025, standard
- decided_by: TEST (pipeline test, not a business decision)
- date: 2026-12-05
- status: confirmed
- scope: uc2
- run: uc2-20261205-170220

## D-002 uc2.drivetrain.source
- question: Which source decides the drivetrain when the vehicle master contradicts the model name?
- answer: Vehicle master (uc2_vehicles.drivetrain)
- reason: The maintained master record decides; the model name is marketing text. The 4 contradicting vehicles (VEH-10054, VEH-10059, VEH-10095, VEH-10117) are reported instead of silently re-assigned.
- source: uc2_vehicles
- decided_by: TEST (pipeline test, not a business decision)
- date: 2026-12-05
- status: confirmed
- scope: uc2
- run: uc2-20261205-170220

## D-003 uc2.d_ele_02.severity
- question: 2 conflicting entries for 'D-ELE-02': Field campaign FC-2026-04: high | Quality department: low Which one applies?
- answer: Field campaign FC-2026-04: high
- reason: Safety-first: the higher severity wins, and a field campaign implies elevated field risk. The Quality department rating of low is reported as the conflicting lower entry.
- source: uc2_severity_overrides
- decided_by: TEST (pipeline test, not a business decision)
- date: 2026-12-05
- status: confirmed
- scope: uc2
- run: uc2-20261205-170220

## D-004 uc2.d_eng_02.severity
- question: 2 conflicting entries for 'D-ENG-02': Quality department: medium | Safety team: high Which one applies?
- answer: Safety team: high
- reason: Safety-first: the safety team's rating wins so the case is escalated rather than played down; Quality's medium is reported as the conflicting lower entry.
- source: uc2_severity_overrides
- decided_by: TEST (pipeline test, not a business decision)
- date: 2026-12-05
- status: confirmed
- scope: uc2
- run: uc2-20261205-170220
