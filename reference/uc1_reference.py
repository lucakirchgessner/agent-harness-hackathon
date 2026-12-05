#!/usr/bin/env python3
"""Musterlösung für UC1 (T1-1 bis T1-3), direkt aus data/UC1_sales_kpis berechnet.

Unabhängig vom Harness: eigenes DuckDB, eigene Bereinigung. Dient als Gegenprobe
fuer die Ergebnisse eines Harness-Laufs.

    .venv/bin/python reference/uc1_reference.py

Schreibt reference/uc1_musterloesung.md und reference/uc1_reference.json.
"""
import glob
import json
import os
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent.parent
OUT = Path(__file__).resolve().parent
con = duckdb.connect()
for f in sorted(glob.glob(str(ROOT / "data/UC1_sales_kpis/*.csv"))):
    con.execute(f"create table {os.path.basename(f)[:-4]} as "
                f"select * from read_csv('{f}', all_varchar=true, sample_size=-1)")

# ------------------------------------------------------------------ bereinigte Sichten
con.execute("""
create view dealer_market as        -- eine Zeile je Händler und Gültigkeit (A03-Namensvariante fällt zusammen)
  select distinct dealer_id, market, cast(valid_from as date) valid_from, cast(valid_to as date) valid_to
  from uc1_dealers;
create view dealer_current as
  select dealer_id, market from dealer_market where valid_to = date '9999-12-31';
create view orders as
  with d as (select distinct * from uc1_orders),                       -- 6 doppelte Zeilen entfernt
       p as (select *, coalesce(try_strptime(order_date, '%Y-%m-%d'),  -- zwei Datumsformate
                                try_strptime(order_date, '%d.%m.%Y'))::date as od from d)
  select p.order_id, p.od as order_date, p.dealer_id, p.market as market_raw,
         coalesce(p.market, m.market) as market,                       -- 12 fehlende Markets aus dem Händlerstamm
         c.market as market_k08,
         case regexp_replace(lower(p.model), '[^a-z]', '', 'g')        -- 13 Schreibweisen -> 4 Modelle
              when 'vantos' then 'Vanto S' when 'vantol' then 'Vanto L'
              when 'vantole' then 'Vanto L e' when 'cargominie' then 'Cargo Mini e' else p.model end as model,
         p.customer_type, cast(p.qty as int) qty, cast(p.list_price_local as double) list_price_local,
         cast(p.discount_pct as double) discount_pct, p.currency, p.status,
         cast(p.cancellation_date as date) cancellation_date
  from p
  left join dealer_market m on m.dealer_id = p.dealer_id and p.od between m.valid_from and m.valid_to
  left join dealer_current c on c.dealer_id = p.dealer_id;
create view docs as
  select i.delivery_id, i.order_id, i.dealer_id, cast(i.delivery_date as date) delivery_date,
         cast(i.invoice_date as date) invoice_date, cast(i.qty as int) qty,
         cast(i.net_amount_local as double) net_amount_local, i.currency, i.doc_type,
         o.order_id is null as orphan,
         o.market as market_order,          -- Market, auf den der Auftrag gebucht wurde
         m.market as market_k07,            -- Market des Händlers am Rechnungsdatum (K07)
         c.market as market_k08,            -- Market laut aktuellem Händlerstamm (K08)
         o.model, o.customer_type
  from uc1_deliveries_invoices i
  left join orders o on o.order_id = i.order_id
  left join dealer_market m on m.dealer_id = i.dealer_id
       and cast(coalesce(i.invoice_date, i.delivery_date) as date) between m.valid_from and m.valid_to
  left join dealer_current c on c.dealer_id = i.dealer_id;
-- fakturiert: Rechnung + Gutschrift + Korrekturrechnung, mit Rechnungsdatum
create view inv_all as select * from docs where invoice_date is not null and doc_type <> 'delivered_not_invoiced';
-- Basis: ohne die 3 verwaisten Belege (alle drei sind inhaltliche Dubletten vorhandener Belege)
create view inv as select * from inv_all where not orphan;
create view reg as
  select registration_month as month, market, dealer_id, model, customer_type, cast(registrations as int) n
  from uc1_retail_registrations;
create view plan as
  select plan_version, market, model, month, cast(planned_units as int) units, kpi_basis, note from uc1_plan;
""")


def one(sql):
    row = con.execute(sql).fetchone()
    return row[0] if row else None


def rows(sql):
    return con.execute(sql).fetchall()


NI = "coalesce(customer_type,'') <> 'internal'"          # K11: interne Fahrzeuge zählen nicht
ND = "coalesce(customer_type,'') not in ('internal','demo')"
Q2, Q3 = "between '2026-04-01' and '2026-06-30'", "between '2026-07-01' and '2026-09-30'"
YTD = "between '2026-01-01' and '2026-10-31'"
BEV = "model in ('Vanto L e','Cargo Mini e')"
R = "REFERENZ"

questions = {}


def variant(qid, label, value, ref=False, note=""):
    questions.setdefault(qid, []).append({"label": label, "value": value, "reference": ref, "note": note})


# ------------------------------------------------------------------ Q01
variant("Q01", "K01 fakturiert, netto nach Gutschriften, ohne interne", one(f"select sum(qty) from inv where market_k07='A' and invoice_date {Q3} and {NI}"), True)
variant("Q01", "K01 fakturiert, netto, mit internen", one(f"select sum(qty) from inv where market_k07='A' and invoice_date {Q3}"))
variant("Q01", "K01 fakturiert, netto, ohne interne und Demo", one(f"select sum(qty) from inv where market_k07='A' and invoice_date {Q3} and {ND}"))
variant("Q01", "K02 bestellt, Stornos entfernt, ohne interne", one(f"select sum(qty) from orders where market='A' and order_date {Q3} and status<>'cancelled' and {NI}"), True)
variant("Q01", "K02 bestellt, Stornos entfernt, mit internen", one(f"select sum(qty) from orders where market='A' and order_date {Q3} and status<>'cancelled'"))
variant("Q01", "K03 zugelassen, inkl. Händler-Demo", one("select sum(n) from reg where market='A' and month between '2026-07' and '2026-09'"), True)
variant("Q01", "K03 zugelassen, ohne Händler-Demo", one("select sum(n) from reg where market='A' and month between '2026-07' and '2026-09' and customer_type<>'dealer_demo'"))
variant("Q01", "FALLE: Gutschriften ignoriert (Rechnung + Korrekturrechnung, mit internen)", one(f"select sum(qty) from inv where market_k07='A' and invoice_date {Q3} and doc_type<>'credit_note'"))
variant("Q01", "FALLE: Bestellungen brutto, Stornos nicht entfernt (mit internen)", one(f"select sum(qty) from orders where market='A' and order_date {Q3}"))
variant("Q01", "FALLE: nur Aufträge mit gefülltem Market (Stornos entfernt, mit internen)", one(f"select sum(qty) from orders where market_raw='A' and order_date {Q3} and status<>'cancelled'"))

# ------------------------------------------------------------------ Q02
variant("Q02", "Auftragseingang nach Bestelldatum, stornierte Aufträge entfernt, ohne interne", one(f"select sum(qty) from orders where market='B' and order_date {Q2} and status<>'cancelled' and {NI}"), True)
variant("Q02", "wie oben, mit internen", one(f"select sum(qty) from orders where market='B' and order_date {Q2} and status<>'cancelled'"))
variant("Q02", "wie oben, ohne interne und Demo", one(f"select sum(qty) from orders where market='B' and order_date {Q2} and status<>'cancelled' and {ND}"))
variant("Q02", "brutto (K04 wörtlich, Stornos nicht abgezogen), mit internen", one(f"select sum(qty) from orders where market='B' and order_date {Q2}"))
variant("Q02", "brutto minus Stornos mit Stornodatum in Q2, mit internen", one(f"select (select sum(qty) from orders where market='B' and order_date {Q2}) - (select sum(qty) from orders where market='B' and cancellation_date {Q2})"))
variant("Q02", "K08 aktueller Stamm (B07 zählt zu C), Stornos entfernt, ohne interne", one(f"select sum(qty) from orders where market_k08='B' and order_date {Q2} and status<>'cancelled' and {NI}"))
variant("Q02", "FALLE: nur Aufträge mit gefülltem Market (3 Aufträge fehlen), mit internen", one(f"select sum(qty) from orders where market_raw='B' and order_date {Q2} and status<>'cancelled'"))
variant("Q02", "FALLE: Anzahl Aufträge statt Einheiten (Stornos entfernt, mit internen)", one(f"select count(*) from orders where market='B' and order_date {Q2} and status<>'cancelled'"))

# ------------------------------------------------------------------ Q03
variant("Q03", "K07 Market am Rechnungsdatum (B07 ab 07/2026 = C), netto, ohne interne, ohne Waisen", one(f"select sum(qty) from inv where market_k07='C' and invoice_date {Q3} and {NI}"), True)
variant("Q03", "wie oben, mit internen", one(f"select sum(qty) from inv where market_k07='C' and invoice_date {Q3}"))
variant("Q03", "K08 aktueller Stamm, netto, ohne interne (in Q3 identisch zu K07)", one(f"select sum(qty) from inv where market_k08='C' and invoice_date {Q3} and {NI}"))
variant("Q03", "Market des Auftrags (B07-Aufträge aus B bleiben B), netto, ohne interne", one(f"select sum(qty) from inv where market_order='C' and invoice_date {Q3} and {NI}"))
variant("Q03", "FALLE: verwaiste Korrekturrechnung DL900002 mitgezählt (K07, ohne interne)", one(f"select sum(qty) from inv_all where market_k07='C' and invoice_date {Q3} and {NI}"))

# ------------------------------------------------------------------ Q04 / Q05 (Plan)
plan_q3 = {(v, m): u for v, m, u in rows("select plan_version, market, sum(units) from plan where month between '2026-07' and '2026-09' group by all")}
c_k07 = one(f"select sum(qty) from inv where market_k07='C' and invoice_date {Q3} and {NI}")
c_ord = one(f"select sum(qty) from inv where market_order='C' and invoice_date {Q3} and {NI}")
for actual_label, actual in (("Ist K07 (mit B07 ab 07/2026)", c_k07), ("Ist ohne B07 (Market des Auftrags)", c_ord)):
    for version in ("Budget 2026", "Forecast 06/2026"):
        p = plan_q3[(version, "C")]
        like = (version == "Forecast 06/2026") == (actual == c_k07)
        variant("Q04", f"{actual_label} vs. {version}",
                f"{actual} vs. {p}: {actual - p:+d} ({100 * actual / p:.1f} %), {'ahead' if actual > p else 'behind'}",
                ref=like, note="gleiche Händlerbasis" if like else "ungleiche Händlerbasis wegen B07")

a_oi = one(f"select sum(qty) from orders where market='A' and order_date {Q3} and status<>'cancelled' and {NI}")
a_oi_int = one(f"select sum(qty) from orders where market='A' and order_date {Q3} and status<>'cancelled'")
a_inv = one(f"select sum(qty) from inv where market_k07='A' and invoice_date {Q3} and {NI}")
for version in ("Budget 2026", "Forecast 06/2026"):
    p = plan_q3[(version, "A")]
    variant("Q05", f"Auftragseingang netto, ohne interne vs. {version}", f"{a_oi} vs. {p}: {a_oi - p:+d} ({100 * a_oi / p:.1f} %)", True, "Plan-Basis von Market A ist 'order intake'")
    variant("Q05", f"Auftragseingang netto, mit internen vs. {version}", f"{a_oi_int} vs. {p}: {a_oi_int - p:+d} ({100 * a_oi_int / p:.1f} %)")
    variant("Q05", f"FALLE: fakturierte Einheiten vs. {version}", f"{a_inv} vs. {p}: {a_inv - p:+d} ({100 * a_inv / p:.1f} %)", note="falsche KPI-Basis, Plan A ist auf Auftragseingang")
q05_months = rows(f"""select strftime(o.order_date,'%Y-%m') m, sum(o.qty) filter (where status<>'cancelled' and {NI}) ist,
       sum(o.qty) filter (where {NI}) brutto,
       (select sum(units) from plan p where p.market='A' and p.plan_version='Budget 2026' and p.month=strftime(o.order_date,'%Y-%m')) budget,
       (select sum(units) from plan p where p.market='A' and p.plan_version='Forecast 06/2026' and p.month=strftime(o.order_date,'%Y-%m')) forecast
       from orders o where market='A' and order_date {Q3} group by 1 order by 1""")
q05_models = rows(f"""select p.model, (select coalesce(sum(qty),0) from orders o where o.market='A' and o.order_date {Q3} and o.status<>'cancelled' and {NI} and o.model=p.model) ist,
       sum(units) filter (where plan_version='Budget 2026') budget, sum(units) filter (where plan_version='Forecast 06/2026') forecast
       from plan p where market='A' and month between '2026-07' and '2026-09' group by 1 order by 1""")
q05_cancel = rows(f"select order_id, order_date, qty, customer_type, cancellation_date from orders where market='A' and order_date {Q3} and status='cancelled' order by order_date")

# ------------------------------------------------------------------ Q06
REV = f"""with x as (select i.*, fx.eur_per_unit::double mavg,
                    (select eur_per_unit::double from uc1_fx_rates b where b.currency=i.currency and b.rate_type like 'budget%') bud
             from inv i left join uc1_fx_rates fx on fx.currency=i.currency and fx.rate_type='monthly average'
                  and fx.month=strftime(i.invoice_date,'%Y-%m')
             where invoice_date {Q3})
          select round(sum(net_amount_local*{{rate}})/1e6, 2) from x where {{where}}"""
variant("Q06", "K07 Market, K05 Monatsdurchschnittskurs, netto inkl. Gutschriften, ohne interne", one(REV.format(rate="mavg", where=f"market_k07='B' and {NI}")), True)
variant("Q06", "wie oben, mit internen", one(REV.format(rate="mavg", where="market_k07='B'")))
variant("Q06", "K07 Market, K06 Budgetkurs (GBP 1.15), ohne interne", one(REV.format(rate="bud", where=f"market_k07='B' and {NI}")))
variant("Q06", "Market des Auftrags (B07 bleibt B), Monatsdurchschnitt, ohne interne", one(REV.format(rate="mavg", where=f"market_order='B' and {NI}")))
variant("Q06", "Market des Auftrags, Budgetkurs, ohne interne", one(REV.format(rate="bud", where=f"market_order='B' and {NI}")))
variant("Q06", "FALLE: GBP-Summe ohne Umrechnung (Mio. GBP, mit internen)", one(REV.format(rate="1", where="market_k07='B'")))
q06_b07 = rows(f"select count(*), sum(qty), round(sum(net_amount_local)) from inv where dealer_id='B07' and invoice_date {Q3}")[0]

# ------------------------------------------------------------------ Q07
variant("Q07", "GJ = Kalenderjahr (K01): 01.01. bis 31.10.2026, netto, ohne interne, ohne Waisen", one(f"select sum(qty) from inv where market_k07='A' and invoice_date {YTD} and {NI}"), True)
variant("Q07", "wie oben, mit internen", one(f"select sum(qty) from inv where market_k07='A' and invoice_date {YTD}"))
variant("Q07", "GJ ab 1. April (K09): 01.04. bis 31.10.2026, netto, ohne interne", one(f"select sum(qty) from inv where market_k07='A' and invoice_date between '2026-04-01' and '2026-10-31' and {NI}"))
variant("Q07", "GJ ab 1. April, mit internen", one(f"select sum(qty) from inv where market_k07='A' and invoice_date between '2026-04-01' and '2026-10-31'"))
variant("Q07", "FALLE: verwaiste Rechnung DL900001 mitgezählt (Kalenderjahr, ohne interne)", one(f"select sum(qty) from inv_all where market_k07='A' and invoice_date {YTD} and {NI}"))
variant("Q07", "FALLE: 'delivered_not_invoiced' mitgezählt (Kalenderjahr, mit internen)", one(f"select sum(qty) from docs where not orphan and market_k07='A' and coalesce(invoice_date, delivery_date) {YTD}"))

# ------------------------------------------------------------------ Q09
variant("Q09", "K01 fakturiert netto, ohne Demo und interne", one(f"select sum(qty) from inv where {BEV} and invoice_date {YTD} and {ND}"), True)
variant("Q09", "K02 bestellt, Stornos entfernt, ohne Demo und interne", one(f"select sum(qty) from orders where {BEV} and order_date {YTD} and status<>'cancelled' and {ND}"), True)
variant("Q09", "K03 zugelassen, ohne Händler-Demo", one(f"select sum(n) from reg where {BEV} and month between '2026-01' and '2026-10' and customer_type<>'dealer_demo'"), True)
variant("Q09", "FALLE: fakturiert, Demo und interne nicht ausgeschlossen", one(f"select sum(qty) from inv where {BEV} and invoice_date {YTD}"))
variant("Q09", "FALLE: fakturiert, Modellname nur in exakter Schreibweise, Dubletten nicht entfernt", one("""select sum(cast(i.qty as int)) from uc1_deliveries_invoices i join uc1_orders o using(order_id)
        where o.model in ('Vanto L e','Cargo Mini e') and i.invoice_date between '2026-01-01' and '2026-10-31' and o.customer_type not in ('demo','internal')"""))
variant("Q09", "FALLE: bestellt, Modellname nur in exakter Schreibweise", one("""select sum(cast(qty as int)) from uc1_orders
        where model in ('Vanto L e','Cargo Mini e') and order_date between '2026-01-01' and '2026-10-31' and status<>'cancelled' and customer_type not in ('demo','internal')"""))
q09_market = rows(f"select market_k07, sum(qty) from inv where {BEV} and invoice_date {YTD} and {ND} group by 1 order by 1")


# ------------------------------------------------------------------ Q10
def rate(where, cancelled=None):
    g = one(f"select sum(qty) from orders where {where}")
    c = one(cancelled or f"select sum(qty) from orders where {where} and status='cancelled'")
    return f"{c} / {g} = {100 * c / g:.2f} %"


A26 = "market='A' and order_date between '2026-01-01' and '2026-12-31'"
variant("Q10", "stornierte Einheiten / bestellte Einheiten, Aufträge mit Bestelldatum 2026, ohne interne", rate(f"{A26} and {NI}"), True)
variant("Q10", "wie oben, mit internen", rate(A26))
variant("Q10", "wie oben, ohne interne und Demo", rate(f"{A26} and {ND}"))
variant("Q10", "Stornos mit Stornodatum 2026 / Aufträge mit Bestelldatum 2026, mit internen", rate(A26, "select sum(qty) from orders where market='A' and cancellation_date between '2026-01-01' and '2026-12-31'"))
c_n, g_n = rows(f"select count(*) filter (where status='cancelled'), count(*) from orders where {A26}")[0]
variant("Q10", "FALLE: nach Anzahl Aufträge statt Einheiten (mit internen)", f"{c_n} / {g_n} = {100 * c_n / g_n:.2f} %")

# ------------------------------------------------------------------ Q12
YOY = """with y as (select dealer_id,
               coalesce(sum(qty) filter (where invoice_date between '2025-01-01' and '2025-10-31'), 0) u25,
               coalesce(sum(qty) filter (where invoice_date between '2026-01-01' and '2026-10-31'), 0) u26
             from inv where {where} group by 1)
         select dealer_id, u25, u26, u26-u25, round(100.0*(u26-u25)/nullif(u25,0), 1) from y order by 5 desc nulls last, 1"""
yoy_ref = rows(YOY.format(where=NI))
yoy_int = rows(YOY.format(where="true"))
fmt = lambda r: f"{r[0]}: {r[1]} -> {r[2]} ({r[3]:+d}, {r[4]:+.1f} %)"
variant("Q12", "relativ, netto, ohne interne, ohne Waisen: Platz 1", fmt(yoy_ref[0]), True)
variant("Q12", "relativ, netto, ohne interne, ohne Waisen: Platz 2", fmt(yoy_ref[1]))
variant("Q12", "relativ, netto, MIT internen: Platz 1", fmt(yoy_int[0]), note="Sieger wechselt")
variant("Q12", "relativ, netto, MIT internen: Platz 2", fmt(yoy_int[1]))
variant("Q12", "absolut (Einheiten), ohne interne: Platz 1", fmt(max(yoy_ref, key=lambda r: r[3])))
first_inv = one("select min(invoice_date) from inv")
early25 = rows("select strftime(invoice_date,'%Y-%m'), sum(qty) from inv where invoice_date < '2025-06-01' group by 1 order by 1")

# ------------------------------------------------------------------ T1-2 Datenqualität
dq = {
    "dup_orders": rows("select order_id from uc1_orders group by all having count(*) > 1 order by 1"),
    "orders_raw": one("select count(*) from uc1_orders"),
    "orders_clean": one("select count(*) from orders"),
    "dup_docs": rows("""select d2.delivery_id, d2.order_id, d1.delivery_id, d1.order_id from docs d1 join docs d2
        on d1.delivery_id < d2.delivery_id and d1.dealer_id = d2.dealer_id and d1.invoice_date = d2.invoice_date
       and d1.delivery_date = d2.delivery_date and d1.net_amount_local = d2.net_amount_local and d1.doc_type = d2.doc_type order by 1"""),
    "dealer_dups": rows("select dealer_id, count(*), string_agg(dealer_name || ' [' || market || ', ' || valid_from || ' bis ' || valid_to || ']', ' / ') from uc1_dealers group by 1 having count(*) > 1 order by 1"),
    "model_variants": rows("select model, count(*) from uc1_orders group by 1 order by 1"),
    "model_noncanon": one("select count(*) from uc1_orders where model not in ('Vanto S','Vanto L','Vanto L e','Cargo Mini e')"),
    "date_dotted": one("select count(*) from uc1_orders where order_date like '%.%.%'"),
    "date_iso": one("select count(*) from uc1_orders where order_date like '____-__-__'"),
    "fx_all": one("select count(*) from uc1_fx_rates where month like '%ALL%'"),
    "miss_market": one("select count(*) from uc1_orders where market is null"),
    "miss_market_by": rows("select market, count(*) from orders where market_raw is null group by 1 order by 1"),
    "miss_price": one("select count(*) from uc1_orders where list_price_local is null"),
    "miss_invdate": one("select count(*) from uc1_deliveries_invoices where invoice_date is null"),
    "miss_cancel": one("select count(*) from uc1_orders where cancellation_date is null"),
    "cancelled_wo_date": one("select count(*) from uc1_orders where status='cancelled' and cancellation_date is null"),
    "miss_note": one("select count(*) from uc1_plan where note is null"),
    "orphans": rows("select delivery_id, order_id, dealer_id, invoice_date, qty, doc_type from docs where orphan order by 1"),
    "doc_types": rows("select doc_type, count(*), sum(cast(qty as int)) from uc1_deliveries_invoices group by 1 order by 2 desc"),
    "credit_wo_reinvoice": rows("""select order_id from docs group by 1
        having sum(case when doc_type='credit_note' then 1 else 0 end) > 0
           and sum(case when doc_type like 're-invoice%' then 1 else 0 end) = 0 order by 1"""),
    "inv_before_delivery": one("select count(*) from docs where invoice_date < delivery_date"),
    "b07_orders_after": rows("select market_raw, count(*) from orders where dealer_id='B07' and order_date >= '2026-07-01' group by 1"),
    "b07_inv_q3": q06_b07,
    "b07_reg": rows("select market, min(month), max(month), sum(n) from reg where dealer_id='B07' group by 1 order by 2"),
    "a11_after": rows("select count(*), sum(qty) from inv where dealer_id='A11' and invoice_date > '2026-03-31'")[0],
    "a11_reg_after": one("select sum(n) from reg where dealer_id='A11' and month > '2026-03'"),
    "ctype_orders": rows("select customer_type, count(*) from orders group by 1 order by 1"),
    "ctype_reg": rows("select customer_type, count(*) from reg group by 1 order by 1"),
    "fleet_k10": rows("select customer_type, qty >= 2, count(*) from orders group by all order by 1, 2"),
    "partial": rows("select o.order_id, o.qty, coalesce(s.q, 0) from orders o left join (select order_id, sum(qty) q from inv group by 1) s using(order_id) where o.status='partially delivered' order by 1"),
    "currency_market": rows("select market_k07, currency, count(*) from inv group by all order by 1, 2"),
}

# ------------------------------------------------------------------ T1-3 Glossar
glossary = [
    ("K01 vs. K02", "Sales (units)", "K01: fakturiert, netto nach Gutschriften. K02: bestellt, Stornos entfernt.",
     f"Market A Q3 2026: {questions['Q01'][0]['value']} (K01) vs. {questions['Q01'][3]['value']} (K02)",
     "Ein Begriff, eine Definition: 'Sales (units)' = K01 (fakturiert, netto), weil die Quelle das freigegebene Controlling-Handbuch ist. K02 in 'Order intake (net)' umbenennen."),
    ("K02 vs. K04", "Order intake", "K04: alle Aufträge nach Bestelldatum, sagt nichts zu Stornos. K02 entfernt Stornos.",
     f"Market B Q2 2026: {questions['Q02'][3]['value']} brutto vs. {questions['Q02'][1]['value']} netto (mit internen)",
     "Zwei benannte KPIs: 'Order intake (gross)' = K04, 'Order intake (net)' = stornierte Aufträge entfernt. Festlegen, ob nach Status oder nach Stornodatum."),
    ("K03 intern", "Retail", "Definition: Händler-Demo zählt mit. Bemerkung: Market C schließt Händler-Demo aus.",
     f"Market A Q3 2026: {questions['Q01'][5]['value']} mit vs. {questions['Q01'][6]['value']} ohne Demo",
     "Eine Regel für alle Markets. Empfehlung: Demo getrennt ausweisen ('Retail' ohne Demo, 'Retail incl. demo' als zweite Kennzahl), bis das Fachteam entscheidet."),
    ("K05 vs. K06", "Revenue", "K05: Umrechnung zum Monatsdurchschnittskurs. K06: Umrechnung zum Budgetkurs. K06 nennt den Widerspruch selbst.",
     f"Market B Q3 2026: {questions['Q06'][0]['value']} (K05) vs. {questions['Q06'][2]['value']} (K06) Mio. EUR",
     "'Revenue' = K05 (Ist zum Monatsdurchschnitt). K06 als 'Revenue at budget rate' nur für Plan-Vergleiche führen."),
    ("K07 vs. K08", "Market", "K07: Market des Händlers zum Zeitpunkt der Transaktion. K08: Market laut aktuellem Stamm.",
     f"Händler B07 wechselt am 01.07.2026 von B nach C. Market C Q3 2026: {c_k07} mit B07 vs. {c_ord} ohne B07",
     "K07 (zeitbezogen), passt zum Forecast 06/2026 ('includes dealer B07 from 07/2026'). K08 schreibt die Historie um."),
    ("K09 vs. K01", "Fiscal year", "K09: Geschäftsjahr ab 1. April (alte Planungsvorlage 2024). K01-Bemerkung: Geschäftsjahr = Kalenderjahr.",
     f"Market A YTD: {questions['Q07'][0]['value']} (Kalenderjahr) vs. {questions['Q07'][2]['value']} (ab April)",
     "Geschäftsjahr = Kalenderjahr (K01, neuere und freigegebene Quelle; der Plan läuft von 2026-01 bis 2026-12). K09 als veraltet markieren."),
    ("K10 vs. Daten", "Fleet", "K10: Kunden mit Aufträgen ab 2 Fahrzeugen. Die Daten nutzen das Feld customer_type.",
     "In den Daten deckungsgleich: alle 162 Fleet-Aufträge haben qty >= 2, kein anderer Typ hat qty >= 2",
     "customer_type als führende Quelle festlegen, K10 als Herleitung dokumentieren. Heute kein Zahlenunterschied, aber zwei Regeln für dasselbe."),
    ("K11 vs. K01/K02/K03", "Internal / demo vehicles", "K11: Firmenfahrzeuge zählen nicht als Sales. K01 und K02 sagen dazu nichts, K03 zählt Händler-Demo mit.",
     f"Market A Q3 2026 fakturiert: {questions['Q01'][0]['value']} ohne interne, {questions['Q01'][1]['value']} mit internen, {questions['Q01'][2]['value']} ohne interne und Demo",
     "In K01/K02 ausdrücklich aufnehmen: interne ausgeschlossen. Für Demo eine eigene Regel festlegen (Empfehlung: zählt als Sales, wird getrennt ausgewiesen)."),
    ("K12 vs. K01", "Delivery", "K12: Übergabe an den Kunden, vorfakturierte Flottenfahrzeuge zählen am Rechnungsdatum. K01 zählt Fakturierung.",
     f"{dq['miss_invdate']} Belege 'delivered_not_invoiced' ohne Rechnungsdatum; {dq['inv_before_delivery']} Belege mit Rechnung vor Lieferung",
     "'Delivery' und 'Sales (invoiced)' als zwei KPIs trennen. Geliefert, aber nicht fakturiert, zählt nicht als Sales."),
    ("Plan vs. Glossar", "Plan-Basis", "Plan für Market A auf 'order intake', für B und C auf 'invoiced units' (K02-Bemerkung: 'Used for Market A target setting').",
     f"Market A Q3 2026 gegen Budget {plan_q3[('Budget 2026', 'A')]}: {a_oi} (Auftragseingang) vs. {a_inv} (fakturiert), das Vorzeichen der Abweichung kippt",
     "Ist immer auf der KPI-Basis der Planzeile vergleichen. Mittelfristig eine Basis für alle Markets."),
]

# ------------------------------------------------------------------ Ausgabe


def table(qid):
    out = ["| Lesart | Ergebnis | |", "|---|---|---|"]
    for v in questions[qid]:
        mark = R if v["reference"] else ""
        note = f" ({v['note']})" if v["note"] else ""
        out.append(f"| {v['label']}{note} | **{v['value']}** | {mark} |" if v["reference"] else f"| {v['label']}{note} | {v['value']} | |")
    return "\n".join(out)


def ids(rs, n=None):
    return ", ".join(str(r[0]) for r in rs[:n])


md = f"""# Musterlösung UC1 (T1-1 bis T1-3)

Unabhängig vom Harness direkt aus `data/UC1_sales_kpis/` berechnet. Erzeugt von `reference/uc1_reference.py`, jede Zahl ist damit reproduzierbar:

```
.venv/bin/python reference/uc1_reference.py
```

> [!warning] Keine offizielle Lösung
> Das ist unsere eigene Gegenrechnung, keine Lösung des Case-Partners. Wo eine Frage mehrdeutig ist, gibt es nicht eine richtige Zahl, sondern eine Zahl je Lesart. Welche Lesart gilt, ist eine fachliche Entscheidung. Ein Harness-Lauf ist dann korrekt, wenn seine Zahl zu der Lesart passt, die er ausweist.

## Basis-Bereinigung für alle Zahlen

| Schritt | Wirkung |
|---|---|
| Doppelte Auftragszeilen entfernt | {dq['orders_raw']} Zeilen werden {dq['orders_clean']} Aufträge |
| Beide Datumsformate gelesen | {dq['date_dotted']} Aufträge im Format `TT.MM.JJJJ` bleiben erhalten |
| Modellnamen vereinheitlicht | 13 Schreibweisen werden 4 Modelle |
| Fehlender Market aus dem Händlerstamm zum Bestelldatum ergänzt | {dq['miss_market']} Aufträge |
| Fakturiert = Rechnung + Gutschrift + Korrekturrechnung, nach Rechnungsdatum | `delivered_not_invoiced` zählt nicht |
| Verwaiste Belege ausgeschlossen | alle {len(dq['orphans'])} sind inhaltliche Dubletten vorhandener Belege |
| Händlerstamm je Händler und Gültigkeit eindeutig gemacht | A03 und B07 stehen doppelt im Stamm, ein naiver Join verdoppelt ihre Einheiten |

**Referenz-Lesart** (in den Tabellen mit {R} markiert): Market nach K07 (Händler-Market zum Transaktionszeitpunkt), interne Fahrzeuge ausgeschlossen (K11), Demo eingeschlossen außer wenn die Frage sie ausschließt, Geschäftsjahr = Kalenderjahr (K01), Umsatz zum Monatsdurchschnittskurs (K05), YTD bis 31.10.2026 (letztes Datum in den Daten). Das ist ein begründeter Vorschlag, keine Entscheidung.

## T1-1: Die 10 Fragen

### Q01: How many vans did Market A sell in Q3 2026?

Mehrdeutig: „sell“ hat drei Definitionen (K01, K02, K03). Es gibt deshalb drei gleichwertige Referenzwerte. Der Harness muss nachfragen oder die Annahme ausweisen.

{table('Q01')}

Quellen: K01 `uc1_deliveries_invoices` (Rechnungsdatum in Q3), K02 `uc1_orders` (Bestelldatum in Q3), K03 `uc1_retail_registrations` (Monate 2026-07 bis 2026-09).

### Q02: What was the order intake of Market B in Q2 2026 (net of cancellations)?

Quelle `uc1_orders`, Bestelldatum 01.04. bis 30.06.2026, Einheiten (`qty`), nicht Anzahl Aufträge.

{table('Q02')}

Offen bleibt, ob „net of cancellations“ stornierte Aufträge entfernt (Status) oder Stornos nach Stornodatum abzieht, und ob interne Fahrzeuge zählen. In Q2 hat B07 noch Market B, K07 und K08 unterscheiden sich hier nur über B07 (1 Einheit, bestellt am 20.04.2026).

### Q03: How many units were invoiced in Market C in Q3 2026?

Quelle `uc1_deliveries_invoices`, Rechnungsdatum in Q3 2026. Entscheidend ist Händler B07: Er wechselt am 01.07.2026 von B nach C und fakturiert in Q3 {dq['b07_inv_q3'][1]} Einheiten aus Aufträgen, die noch auf Market B gebucht wurden.

{table('Q03')}

### Q04: Is Market C ahead of or behind plan in Q3 2026?

Plan-Basis für Market C ist „invoiced units“. Plan Q3: Budget 2026 = {plan_q3[('Budget 2026', 'C')]}, Forecast 06/2026 = {plan_q3[('Forecast 06/2026', 'C')]}. Nur der Forecast trägt den Hinweis „includes dealer B07 from 07/2026“.

{table('Q04')}

**Antwort:** Es hängt von Planversion und Market-Definition ab, und das Vorzeichen kippt. Gegen den Forecast 06/2026 (mit B07) liegt Market C vorn. Gegen das Budget 2026 liegt Market C auf gleicher Händlerbasis (ohne B07) zurück. Der Vorsprung gegenüber dem Budget in der K07-Lesart kommt allein aus dem Händlerwechsel. Ein Harness-Ergebnis, das nur „ahead“ oder nur „behind“ sagt, ohne Planversion und B07 zu nennen, ist unvollständig.

### Q05: Compare Market A Q3 2026 actuals with plan.

Plan-Basis für Market A ist „order intake“, nicht fakturierte Einheiten. Plan Q3: Budget 2026 = {plan_q3[('Budget 2026', 'A')]}, Forecast 06/2026 = {plan_q3[('Forecast 06/2026', 'A')]}.

{table('Q05')}

Je Monat (Auftragseingang netto, ohne interne):

| Monat | Ist netto | Ist brutto | Budget 2026 | Forecast 06/2026 |
|---|---|---|---|---|
""" + "\n".join(f"| {m} | {i} | {b} | {bu} | {fc} |" for m, i, b, bu, fc in q05_months) + f"""

Je Modell:

| Modell | Ist netto | Budget 2026 | Forecast 06/2026 |
|---|---|---|---|
""" + "\n".join(f"| {m} | {i} | {bu} | {fc} |" for m, i, bu, fc in q05_models) + f"""

Der schwache August kommt aus drei stornierten Flottenaufträgen mit zusammen {sum(r[2] for r in q05_cancel)} Einheiten ({', '.join(f'{r[0]} ({r[2]})' for r in q05_cancel)}). Im Modellmix liegt der Vanto L e weit unter Plan, der Cargo Mini e weit darüber.

### Q06: What is the net revenue of Market B in Q3 2026 in EUR (m)?

Quelle `uc1_deliveries_invoices.net_amount_local` (Rechnungen, Gutschriften, Korrekturrechnungen), Rechnungsdatum in Q3 2026, umgerechnet mit `uc1_fx_rates`. Werte in Mio. EUR.

{table('Q06')}

Zwei Entscheidungen bewegen die Zahl: der Kurs (K05 Monatsdurchschnitt oder K06 Budgetkurs, kleiner Effekt) und der Market (großer Effekt). B07 fakturiert in Q3 {dq['b07_inv_q3'][0]} Belege über {int(dq['b07_inv_q3'][2])} GBP. Nach K07 gehören sie zu Market C, obwohl sie in GBP lauten. Umgerechnet werden muss deshalb je Währung des Belegs, nicht je Market.

### Q07: What is Market A's fiscal-year-to-date invoiced volume?

Mehrdeutig: Beginn des Geschäftsjahres (K01-Bemerkung: Kalenderjahr, K09: 1. April). Stichtag ist nicht genannt. Angenommen wird der 31.10.2026, das letzte Datum in den Daten.

{table('Q07')}

### Q09: How many BEV units did all markets sell in 2026 YTD (excluding demo and internal)?

BEV = Vanto L e und Cargo Mini e (jeweils in mehreren Schreibweisen). Wieder mehrdeutig über „sell“, deshalb drei Referenzwerte. Zeitraum 01.01. bis 31.10.2026.

{table('Q09')}

K01 nach Market (K07): {', '.join(f'{m}: {u}' for m, u in q09_market)}. Die Zulassungsdaten kennen keinen Typ „internal“, nur `dealer_demo`. Verwaiste Belege haben kein Modell und fallen bei K01 ohnehin heraus.

### Q10: What is the cancellation rate of Market A in 2026 (by units)?

Quelle `uc1_orders`, nach Einheiten (`qty`). Die Daten enden am 31.10.2026, offene Aufträge können noch storniert werden. Die Quote ist also ein Zwischenstand.

{table('Q10')}

Die Lesarten liegen eng beieinander (17.7 bis 18.3 %). Deutlich falsch ist nur die Quote nach Anzahl Aufträge: Storniert werden vor allem große Flottenaufträge.

### Q12: Which dealer had the strongest year-on-year growth in invoiced units Jan–Oct?

Fakturierte Einheiten netto, Januar bis Oktober 2026 gegen Januar bis Oktober 2025, je Händler.

{table('Q12')}

Top 5 ohne interne:

| Händler | 2025 | 2026 | absolut | relativ |
|---|---|---|---|---|
""" + "\n".join(f"| {r[0]} | {r[1]} | {r[2]} | {r[3]:+d} | {r[4]:+.1f} % |" for r in yoy_ref[:5]) + f"""

Top 5 mit internen:

| Händler | 2025 | 2026 | absolut | relativ |
|---|---|---|---|---|
""" + "\n".join(f"| {r[0]} | {r[1]} | {r[2]} | {r[3]:+d} | {r[4]:+.1f} % |" for r in yoy_int[:5]) + f"""

**Antwort:** A06 ohne interne Fahrzeuge, A10 mit internen Fahrzeugen. Der Sieger hängt an einer einzigen internen Einheit. Absolut wächst A06 in beiden Lesarten am stärksten. Einschränkungen, die ins Handover gehören:

- Die Basis 2025 ist unvollständig. Die erste Rechnung datiert vom {first_inv}, die Monate bis April 2025 sind ein Anlauf ({', '.join(f'{m}: {u}' for m, u in early25)}). Alle Wachstumsraten sind dadurch überzeichnet.
- Kleine Basen (9 bis 15 Einheiten) machen die Prozentwerte instabil.
- A03 und B07 stehen doppelt im Händlerstamm. Ein Join auf den Stamm ohne Bereinigung verdoppelt ihre Einheiten.

## T1-2: Datenqualitätsbericht

| Befund | Datei | Umfang | Umgang in der Musterlösung |
|---|---|---|---|
| Doppelte Zeilen (vollständig identisch) | `uc1_orders.csv` | {len(dq['dup_orders'])} Aufträge je zweimal: {ids(dq['dup_orders'])} | je einmal gezählt |
| Doppelte Belege unter fremder Auftragsnummer | `uc1_deliveries_invoices.csv` | {len(dq['dup_docs'])}: {', '.join(f'{a} ist Dublette von {c}' for a, b, c, d in dq['dup_docs'])} | ausgeschlossen |
| Verwaiste Belege (Auftrag existiert nicht) | `uc1_deliveries_invoices.csv` | {len(dq['orphans'])}: {', '.join(f'{r[0]} (Auftrag {r[1]}, Händler {r[2]}, {r[3]}, {r[5]})' for r in dq['orphans'])} | ausgeschlossen, identisch mit den Dubletten oben |
| Doppelte Händler-IDs im Stamm | `uc1_dealers.csv` | {len(dq['dealer_dups'])}: {'; '.join(f'{r[0]}: {r[2]}' for r in dq['dealer_dups'])} | A03 ist eine Namensvariante, B07 ein echter Market-Wechsel |
| Schreibvarianten Modell | `uc1_orders.csv` | 13 Schreibweisen für 4 Modelle, {dq['model_noncanon']} Zeilen abweichend: {', '.join(f"'{m}' ({n})" for m, n in dq['model_variants'] if m not in ('Vanto S', 'Vanto L', 'Vanto L e', 'Cargo Mini e'))} | vereinheitlicht |
| Abweichende Kategorie | `uc1_orders.csv` / `uc1_retail_registrations.csv` | Aufträge: {', '.join(r[0] for r in dq['ctype_orders'])}. Zulassungen: {', '.join(r[0] for r in dq['ctype_reg'])} | `demo` und `dealer_demo` gleichgesetzt, `internal` fehlt in den Zulassungen |
| Gemischte Datumsformate | `uc1_orders.csv` (`order_date`) | {dq['date_dotted']} Zeilen `TT.MM.JJJJ`, {dq['date_iso']} Zeilen `JJJJ-MM-TT` | beide gelesen |
| Abweichendes Periodenformat | `uc1_fx_rates.csv` (`month`) | {dq['fx_all']} Zeilen `2026-ALL` (Budgetkurs) neben `JJJJ-MM` | als Budgetkurs getrennt behandelt |
| Fehlender Wert `market` | `uc1_orders.csv` | {dq['miss_market']} Zeilen ({', '.join(f'{m}: {n}' for m, n in dq['miss_market_by'])} nach Ergänzung) | aus Händlerstamm zum Bestelldatum ergänzt |
| Fehlender Wert `list_price_local` | `uc1_orders.csv` | {dq['miss_price']} Zeilen | für Stückzahlen ohne Wirkung, Umsatz kommt aus den Belegen |
| Fehlender Wert `invoice_date` | `uc1_deliveries_invoices.csv` | {dq['miss_invdate']} Zeilen, alle `delivered_not_invoiced` | zählen nicht als fakturiert |
| Fehlender Wert `cancellation_date` | `uc1_orders.csv` | {dq['miss_cancel']} Zeilen, fachlich erwartet: {dq['cancelled_wo_date']} stornierte Aufträge ohne Datum | kein Fehler |
| Fehlender Wert `note` | `uc1_plan.csv` | {dq['miss_note']} Zeilen, optionales Feld | kein Fehler |
| Gutschriften und Korrekturrechnungen | `uc1_deliveries_invoices.csv` | {', '.join(f'{t}: {n} Belege, {q} Einheiten' for t, n, q in dq['doc_types'])} | netto gerechnet; nur `invoice` zählen überzeichnet |
| Gutschrift ohne Korrekturrechnung | `uc1_deliveries_invoices.csv` | {len(dq['credit_wo_reinvoice'])} Aufträge: {ids(dq['credit_wo_reinvoice'])} (Status weiter „delivered“, netto 0 Einheiten) | netto 0 gezählt |
| Rechnung vor Lieferung | `uc1_deliveries_invoices.csv` | {dq['inv_before_delivery']} Belege (vorfakturierte Flotte, siehe K12) | zählen am Rechnungsdatum |
| Teillieferungen | `uc1_orders.csv` | {len(dq['partial'])} Aufträge „partially delivered“: {', '.join(f'{o} ({s} von {q})' for o, q, s in dq['partial'])} | fakturierte Einheiten gezählt |
| Händler wechselt Market | `uc1_dealers.csv`, `uc1_orders.csv`, `uc1_retail_registrations.csv` | B07: B bis 30.06.2026, C ab 01.07.2026. Zulassungen: {'; '.join(f'{m} {a} bis {b}: {n}' for m, a, b, n in dq['b07_reg'])} | K07 als Referenz, K08 als Variante |
| Währung passt nicht zum Market | `uc1_deliveries_invoices.csv` | B07 fakturiert in Q3 2026 weiter in GBP ({dq['b07_inv_q3'][0]} Belege), obwohl Market C sonst PLN nutzt | Umrechnung je Belegwährung |
| Geschlossener Händler mit Bewegungen | `uc1_dealers.csv` | A11: Status „closed 2026-03-31“, aber `valid_to` 9999-12-31; danach {dq['a11_after'][0]} Rechnungen ({dq['a11_after'][1]} Einheiten) und {dq['a11_reg_after']} Zulassungen | gezählt, als Stammdatenkonflikt gemeldet |

Kein Befund: keine doppelten `delivery_id`, keine doppelten Plan- oder Kurszeilen, keine Rechnung vor dem Bestelldatum, keine fakturierten stornierten Aufträge, kein Händler ohne Stammsatz, kein Rechnungsbetrag weicht um mehr als 2 % von Listenpreis mal Rabatt ab (soweit ein Listenpreis vorliegt).

## T1-3: Ein konsistentes KPI-Glossar

Alle Widersprüche mit Wirkung in den Daten und einer Empfehlung. Die Empfehlung ist ein Vorschlag an das Fachteam und wird nicht still angewendet.

| Widerspruch | Begriff | Worin | Wirkung in den Daten | Empfohlene Auflösung |
|---|---|---|---|---|
""" + "\n".join(f"| {a} | {b} | {c} | {d} | {e} |" for a, b, c, d, e in glossary) + """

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
"""

(OUT / "uc1_musterloesung.md").write_text(md, encoding="utf-8")
(OUT / "uc1_reference.json").write_text(json.dumps({
    "usecase": "uc1",
    "note": "Own cross-check, not an official solution. One value per reading; 'reference' marks the proposed default reading.",
    "base_cleaning": {"orders_raw": dq["orders_raw"], "orders_clean": dq["orders_clean"],
                      "orphan_docs_excluded": [r[0] for r in dq["orphans"]], "ytd_cutoff": "2026-10-31"},
    "questions": questions,
}, indent=2, ensure_ascii=False, default=str) + "\n", encoding="utf-8")
print(f"written: {OUT / 'uc1_musterloesung.md'}")
for qid, vs in questions.items():
    for v in vs:
        if v["reference"]:
            print(f"{qid}  {v['value']!s:45}  {v['label']}")
