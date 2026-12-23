"""Deterministic, bilingual executive briefing built from validated public data."""
from html import escape
from pathlib import Path
import json
import math

NAMES_ES = ["Alimentos y bebidas sin alcohol", "Alcohol y tabaco", "Vestuario y textiles",
    "Calzado y cuero", "Farmacéuticos", "Aseo personal y cosméticos", "Electrodomésticos y muebles",
    "Utensilios domésticos", "Aseo del hogar", "Informática y telecomunicaciones", "Libros y papelería",
    "Ferretería y pinturas", "Otras mercancías", "Repuestos de vehículos", "Combustibles",
    "Vehículos y motocicletas de uso personal"]
NAMES_EN = ["Food and non-alcoholic beverages", "Alcohol and tobacco", "Clothing and textiles",
    "Footwear and leather", "Pharmaceuticals", "Personal care and cosmetics", "Appliances and furniture",
    "Household utensils", "Household cleaning", "IT and telecommunications", "Books and stationery",
    "Hardware and paints", "Other merchandise", "Vehicle parts", "Motor fuels",
    "Personal-use vehicles and motorcycles"]
CATEGORIES = [f"C{i:02d}" for i in range(1, 17)]
SOURCE = "https://www.dane.gov.co/index.php/estadisticas-por-tema/comercio-interno/encuesta-mensual-de-comercio-emc"
SITE = "https://camilalealle.github.io/market-intelligence-ai/"
SIGNALS = {
    "slowing_expansion": ("Expansión desacelerada", "Slowing expansion"),
    "deepening_contraction": ("Contracción intensificada", "Deepening contraction"),
    "accelerating_expansion": ("Expansión acelerada", "Accelerating expansion"),
    "easing_contraction": ("Contracción moderándose", "Easing contraction"),
    "stable_momentum": ("Impulso estable", "Stable momentum"),
    "neutral": ("Neutral", "Neutral"),
    "insufficient_history": ("Historial insuficiente", "Insufficient history"),
}
TAGS = {
    "anomaly": ("Anomalía", "Anomaly"),
    "slowing_expansion": SIGNALS["slowing_expansion"],
    "deepening_contraction": SIGNALS["deepening_contraction"],
    "accelerating_expansion": SIGNALS["accelerating_expansion"],
    "real_contraction": ("Caída real interanual", "Real YoY decline"),
}

def label(sid, en=False):
    return ("Total excluding other vehicles" if en else "Total sin otros vehículos") if sid == "T01" else (NAMES_EN if en else NAMES_ES)[int(sid[1:])-1]

def number(v, en=False, suffix="%", signed=False):
    if v is None or not math.isfinite(v):
        return "—"
    # Avoid displaying negative zero from tiny rounded changes.
    value = 0.0 if abs(v) < 0.05 else v
    text = f"{value:+.1f}" if signed and value > 0 else f"{value:.1f}"
    return (text if en else text.replace(".", ",")) + suffix

def month(period, en=False):
    months = ("Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec" if en else "Ene Feb Mar Abr May Jun Jul Ago Sep Oct Nov Dic").split()
    year, m = period.split("-")
    return f"{months[int(m)-1]} {year}"

def require_number(v, field):
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        raise ValueError(f"Missing or invalid report measure: {field}")
    return v

def derive_brief(data, verification, forecast_report):
    """Compute report facts once; render all outputs from the same facts."""
    period = data["period"]
    if (data.get("schema") != 1 or verification.get("status") != "passed"
        or verification.get("period") != period or forecast_report.get("period") != period
        or not isinstance(verification.get("checks"), int) or verification["checks"] <= 0
        or set(data["series"]) != {"T01", *CATEGORIES}):
        raise ValueError("Executive report does not match validated data period/scope")
    year, m = map(int, period.split("-"))
    if not 1 <= m <= 12:
        raise ValueError("Invalid executive report month")
    def shift_period(offset):
        y, mm = divmod(year * 12 + m - 1 + offset, 12)
        return f"{y:04d}-{mm+1:02d}"
    latest = {}
    for sid, series in data["series"].items():
        r = series["latest"]
        hist = series["history"]
        if len(hist) < 2 or hist[-1]["period"] != period or hist[-2]["period"] != shift_period(-1):
            raise ValueError(f"Executive report prior period mismatch: {sid}")
        for key in ("index_value", "yoy_pct", "nominal_yoy_pct", "trend3_pct", "acceleration_pp", "ytd_pct", "rolling12_pct"):
            require_number(r[key],f"{sid}.{key}")
        prior = require_number(hist[-2]["real_yoy"],f"{sid}.prior_yoy")
        if not math.isclose(r["yoy_pct"], hist[-1]["real_yoy"],abs_tol=1e-7):
            raise ValueError(f"Executive report KPI mismatch: {sid}")
        if sid != "T01" and (r.get("signal") not in SIGNALS or r.get("anomaly") not in (True, False, None)):
            raise ValueError(f"Invalid signal data: {sid}")
        latest[sid] = {"series_id":sid, "source_label":series["source_label"], **r,
                       "prior_real_yoy":prior, "change_yoy_pp":r["yoy_pct"]-prior}
    ranked = sorted((latest[sid] for sid in CATEGORIES), key=lambda r: (-r["yoy_pct"], r["series_id"]))
    positive = sum(r["yoy_pct"] > 0 for r in ranked)
    negative = sum(r["yoy_pct"] < 0 for r in ranked)
    alerts = []
    for r in ranked:
        tags = []
        if r["anomaly"] is True: tags.append("anomaly")
        if r["signal"] in ("slowing_expansion", "deepening_contraction", "accelerating_expansion"):
            tags.append(r["signal"])
        if r["yoy_pct"] < 0: tags.append("real_contraction")
        if not tags: continue
        priority = ("review" if "anomaly" in tags else "watch" if any(t != "accelerating_expansion" for t in tags) else "opportunity")
        alerts.append({"period":period, "priority":priority, "tags":tags,
                       "series_id":r["series_id"], "name_es":label(r["series_id"]), "name_en":label(r["series_id"],True),
                       "source_label":r["source_label"], "yoy_pct":r["yoy_pct"], "prior_real_yoy":r["prior_real_yoy"], "trend3_pct":r["trend3_pct"],
                       "acceleration_pp":r["acceleration_pp"], "anomaly":r["anomaly"]})
    alerts.sort(key=lambda r: ({"review":0,"watch":1,"opportunity":2}[r["priority"]],
                               -r["acceleration_pp"] if r["priority"]=="opportunity" else r["acceleration_pp"],
                               r["series_id"]))
    forecasts = data["series"]["T01"]["forecast"]
    if [r["period"] for r in forecasts] != [shift_period(h) for h in range(1,7)]:
        raise ValueError("Executive report forecast horizon mismatch")
    for r in forecasts:
        for key in ("forecast","yoy_pct","yoy_lower95_pct","yoy_upper95_pct"):
            require_number(r[key],f"forecast.{key}")
        if not r["yoy_lower95_pct"] <= r["yoy_pct"] <= r["yoy_upper95_pct"]:
            raise ValueError("Invalid executive report forecast bounds")
    perf = next(x for x in forecast_report["series"] if x["series_id"]=="T01")
    for k in ("mae","baseline_mae","coverage95","n"):
        require_number(perf[k],f"performance.{k}")
    if not 0 <= perf["coverage95"] <= 1 or perf["n"] <= 0 or min(perf["mae"],perf["baseline_mae"])<0:
        raise ValueError("Invalid executive report forecast evaluation")
    return {"period":period, "previous":shift_period(-1), "market":latest["T01"], "ranked":ranked,
            "positive":positive,"negative":negative,"flat":len(ranked)-positive-negative,
            "alerts":alerts,"forecasts":forecasts,"performance":perf,"checks":verification["checks"],
            "excluded":verification["excluded_series"],"forecast_positive":sum(x["yoy_pct"]>0 for x in forecasts),
            "forecast_mixed":sum(x["yoy_lower95_pct"]<=0<=x["yoy_upper95_pct"] for x in forecasts)}

def alert_reading(a,en=False):
    """Make the observed month and rolling-trend interpretation distinct."""
    t=lambda es,eng:eng if en else es
    current,prior,trend,accel=(a["yoy_pct"],a["prior_real_yoy"],a["trend3_pct"],a["acceleration_pp"])
    if current>0 and trend<0:
        text=t("Volvió a crecer este mes; promedio de 3 meses aún negativo." if prior<=0 else "Crece este mes; promedio de 3 meses negativo.",
               "Growth returned this month; 3-month average remains negative." if prior<=0 else "Growing this month; 3-month average is negative.")
    elif current<0 and trend>0:
        text=t("Cae este mes, aunque el promedio de 3 meses es positivo.","Declining this month, despite a positive 3-month average.")
    elif trend>0 and accel<0:
        text=t("Crece en promedio, pero pierde impulso.","Average growth remains positive but is slowing.")
    elif trend<0 and accel<0:
        text=t("El promedio pasó de crecimiento a caída." if trend-accel>=0 else "El promedio de 3 meses se deteriora.",
               "The rolling average shifted from growth to decline." if trend-accel>=0 else "The 3-month average is deteriorating.")
    elif current<0 and accel>0:
        text=t("Sigue en caída interanual, pero mejora la tendencia.","Still declining year over year, but momentum improves.")
    elif current<0:
        text=t("Ventas reales por debajo del mismo mes del año anterior.","Real sales below the same month last year.")
    elif trend>0 and accel>0:
        text=t("El crecimiento promedio se acelera.","Average growth is accelerating.")
    else:
        text=t("Revisar el comportamiento reciente.","Review recent performance.")
    if a["anomaly"] is True:
        text=t("Dato atípico. ","Unusual observation. ")+text
    return text

def content(f,en=False):
    t=lambda es,eng:eng if en else es
    n=lambda v,s="%",signed=False:number(v,en,s,signed)
    m=f["market"];p=f["performance"]
    title=t("El comercio real crece ","Real retail grows ")+n(m["yoy_pct"]) if m["yoy_pct"]>0 else (
        t("El comercio real se contrae ","Real retail contracts ")+n(abs(m["yoy_pct"]))) if m["yoy_pct"]<0 else t("El comercio real no registra cambio interanual","Real retail is unchanged year over year")
    prior_month=month(f["previous"],en)
    delta=m["change_yoy_pp"]
    if abs(delta)<0.05:
        change=t(f"La tasa real se mantuvo prácticamente igual frente a {prior_month.lower()}.",f"Real growth was essentially unchanged versus {prior_month}.")
    elif delta>0:
        change=t(f"La tasa real subió {n(abs(delta),' pp')} frente a {prior_month.lower()}.",f"Real growth rose {n(abs(delta),' pp')} versus {prior_month}.")
    else:
        change=t(f"La tasa real bajó {n(abs(delta),' pp')} frente a {prior_month.lower()}.",f"Real growth fell {n(abs(delta),' pp')} versus {prior_month}.")
    lead=t(f"{f['positive']} de 16 categorías crecen y {f['negative']} caen.",f"{f['positive']} of 16 categories grow and {f['negative']} decline.")+" "+change
    # The ranking lists deliberately distinguish actual growth from decline.
    growing=[r for r in f["ranked"] if r["yoy_pct"]>0][:3]
    falling=sorted((r for r in f["ranked"] if r["yoy_pct"]<0),key=lambda r:(r["yoy_pct"],r["series_id"]))[:3]
    risks=[a for a in f["alerts"] if a["priority"] in ("review","watch")]
    opportunities=[a for a in f["alerts"] if a["priority"]=="opportunity"]
    watch_text=t(f"{len(risks)} categorías requieren seguimiento.",f"{len(risks)} categories warrant monitoring.")
    if opportunities:watch_text+=" "+t(f"{len(opportunities)} muestran expansión acelerada sin otra alerta.",f"{len(opportunities)} show accelerating expansion without another alert.")
    if not f["alerts"]:watch_text=t("Ninguna categoría activa los criterios de seguimiento definidos.","No category triggers the defined watch criteria.")
    forecast_text=t(
        f"El pronóstico central es positivo en {f['forecast_positive']} de 6 meses. En {f['forecast_mixed']} de 6 meses, el rango del 95% incluye crecimiento cero.",
        f"The central forecast is positive in {f['forecast_positive']} of 6 months. In {f['forecast_mixed']} of 6 months, the 95% range includes zero growth.")
    uncertainty=t("En esos meses no hay una dirección de crecimiento segura." if f["forecast_mixed"] else "La incertidumbre permanece: las bandas no garantizan resultados.",
                  "Growth direction is uncertain in those months." if f["forecast_mixed"] else "Uncertainty remains: the bands are not guarantees.")
    evaluation=t(
        f"Backtest del agregado: MAE {n(p['mae'],' pts')} vs. {n(p['baseline_mae'],' pts')} del referente estacional; cobertura observada {n(p['coverage95']*100)} en {p['n']} casos. No es validación prospectiva.",
        f"Aggregate backtest: MAE {n(p['mae'],' pts')} vs. {n(p['baseline_mae'],' pts')} for the seasonal baseline; observed coverage {n(p['coverage95']*100)} across {p['n']} cases. Not prospective validation.")
    recs=[
        (t("Validar las señales","Verify the signals"),t("Inteligencia comercial / categorías · 5 días hábiles","Market intelligence / category teams · 5 business days"),
         t("Contrastar las categorías relevantes con ventas internas comparables. Registrar cuáles alertas se confirman antes de tomar decisiones.","Compare relevant categories with comparable internal sales. Record confirmed alerts before taking decisions.")),
        (t("Planear con escenarios","Plan with scenarios"),t("Planeación · próxima publicación","Planning · next release"),
         t("Revisar el rango del pronóstico y medir el error al llegar el dato real; no usar el índice como una meta de ventas de la empresa.","Review the forecast range and measure error when the actual data arrive; do not use the index as a company sales target."))
    ]
    cards=[
        (t("Ventas reales · interanual","Real sales · YoY"),n(m["yoy_pct"],signed=True),n(m["change_yoy_pp"]," pp",True)+t(" vs. mes anterior"," vs. prior month"),m["yoy_pct"]),
        (t("Ventas nominales · interanual","Nominal sales · YoY"),n(m["nominal_yoy_pct"],signed=True),t("Sin ajuste por precios","Not price-adjusted"),m["nominal_yoy_pct"]),
        (t("Real acumulado anual","Real year-to-date"),n(m["ytd_pct"],signed=True),t("Enero al último dato","January to latest data"),m["ytd_pct"]),
        (t("Categorías que crecen","Growing categories"),f"{f['positive']} / 16",t(f"{f['negative']} caen · {f['flat']} sin cambio",f"{f['negative']} decline · {f['flat']} unchanged"),None),
    ]
    trust=t(
        f"{f['checks']} contrastes oficiales superados. Datos aptos para describir el mercado; las señales son reglas de seguimiento, no causas. No son ventas en pesos, marcas ni participación de mercado. Los datos pueden revisarse.",
        f"{f['checks']} official comparisons passed. Data are suitable for describing the market; signals are monitoring rules, not causes. Not currency sales, brands or market share. Data may be revised.")
    limitations=t(
        f"Agregado T01: comercio minorista sin otros vehículos. Índices base 2019=100. Exclusiones del contraste directo por alcance: {', '.join(f['excluded'])}. La confianza es alta para los índices observados y menor para escenarios futuros.",
        f"T01 aggregate: retail excluding other vehicles. Base 2019=100. Excluded from direct comparison due to scope: {', '.join(f['excluded'])}. Confidence is high for observed indices and lower for future scenarios.")
    return {"t":t,"n":n,"title":title,"lead":lead,"growing":growing,"falling":falling,"watch":watch_text,
            "forecast":forecast_text,"uncertainty":uncertainty,"evaluation":evaluation,"recs":recs,"cards":cards,
            "trust":trust,"limitations":limitations}

STYLE = """
:root{font:15px system-ui,sans-serif;color:#17283c;background:#eef3f7}*{box-sizing:border-box}body{margin:0}header{background:#132b43;color:#fff;padding:22px max(4vw,18px)}header .top{display:flex;justify-content:space-between;gap:10px;align-items:center;flex-wrap:wrap}header small{color:#a9d8d5;letter-spacing:1.3px;font-weight:650}h1{font-size:clamp(25px,4vw,38px);margin:10px 0 4px}header p{color:#d6e2ec;margin:0}.actions{display:flex;flex-wrap:wrap;gap:7px}header a,header button{font:inherit;text-decoration:none;color:white;background:transparent;border:1px solid #8da4bb;border-radius:6px;padding:7px 11px;cursor:pointer}.wrap{max-width:1120px;margin:auto;padding:17px}.lead{margin:0 0 12px;font-size:15px;line-height:1.45}.cards{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px;margin-bottom:13px}.card,section{padding:14px;background:white;border:1px solid #dce5ed;border-radius:9px}.card small{color:#52677b;display:block}.card strong{display:block;font-size:27px;margin:5px 0}.card .neutral{color:#132b43}.pos{color:#087c80;font-weight:650}.neg{color:#b54747;font-weight:650}.neutral{color:#52677b}section{margin:10px 0;break-inside:avoid}h2{font-size:18px;margin:0 0 8px}h3{font-size:15px;margin:0 0 6px}p{line-height:1.45;margin:6px 0}.muted{font-size:12px;color:#52677b}.split{display:grid;grid-template-columns:1fr 1fr;gap:10px}.split section{margin:0}.ranklist{list-style:none;padding:0;margin:0}.ranklist li{display:flex;justify-content:space-between;gap:14px;align-items:center;border-bottom:1px solid #e6edf3;padding:6px 0}.ranklist li:last-child{border:0}.ranklist strong{white-space:nowrap}table{border-collapse:collapse;width:100%;font-size:13px}th,td{text-align:left;padding:8px;border-bottom:1px solid #e1e9ef;vertical-align:middle}th{color:#34495e;background:#edf3f6;font-size:12px}td.numeric{font-variant-numeric:tabular-nums;white-space:nowrap}td.reading{min-width:190px}.scroll{overflow:auto}.forecast{border-left:4px solid #087c80}.forecast-summary{display:grid;grid-template-columns:1fr 1fr;gap:10px;align-items:center}.forecast-next{background:#f0f8f7;border-radius:6px;padding:10px}.forecast-next strong{font-size:25px;display:block;margin:3px 0}.rec{display:grid;grid-template-columns:1fr 1fr;gap:10px}.rec article{border-left:3px solid #087c80;padding:2px 8px;break-inside:avoid}.rec p{font-size:13px}.trust{font-size:12px;border-left:3px solid #7186a0}.links{display:flex;gap:12px;flex-wrap:wrap;margin-top:8px}.links a,a{color:#087c80}details{margin-top:9px;font-size:13px}summary{cursor:pointer;color:#087c80;font-weight:650}footer{padding:14px;text-align:center;color:#52677b;font-size:12px}
@media(max-width:700px){.wrap{padding:12px}.cards{grid-template-columns:repeat(2,minmax(0,1fr))}.split,.rec,.forecast-summary{grid-template-columns:1fr}.card strong{font-size:23px}.scroll table{min-width:630px}}
@media print{@page{size:A4;margin:10mm}body,:root{background:white;font-size:11px;color:#17283c}header{padding:0 0 7px;background:white;color:#17283c;border-bottom:2px solid #087c80}header small,header p{color:#52677b}h1{font-size:23px}.wrap{padding:8px 0;max-width:none}.actions,.links,footer,details{display:none}.card,section{padding:8px;margin:5px 0}.lead{font-size:12px;margin-bottom:5px}.card strong{font-size:18px}.cards{gap:5px;margin-bottom:5px}.split,.rec,.forecast-summary{gap:6px}.rec p,table,.trust{font-size:10px}.muted,th{font-size:9px}h2{font-size:14px;margin-bottom:4px}h3{font-size:12px}th,td{padding:5px 4px}.ranklist li{padding:4px 0}.forecast-next{padding:6px}.forecast-next strong{font-size:18px}p{line-height:1.35;margin:4px 0}.trust{break-inside:avoid}section{break-inside:avoid}}
"""

def consumer_reading(f,en=False):
    """Short context, not a causal or forecast claim. Independently dated source."""
    c=f.get("consumer")
    if c is None: return None
    t=lambda es,eng:eng if en else es
    if not c.get("history"):
        return t("Confianza del consumidor temporalmente no disponible; el análisis del comercio sigue disponible.",
                 "Consumer confidence temporarily unavailable; the retail analysis remains available.")
    hist=c["history"];cur,prev=hist[-1],hist[-2]
    n=lambda v,s="%":number(v,en,s,True)
    text=t(f"{month(c['period'],en)}: balance de confianza {n(cur['icc'])} ({n(cur['icc']-prev['icc'],' pp')} frente al mes anterior).",
           f"{month(c['period'],en)}: confidence balance {n(cur['icc'])} ({n(cur['icc']-prev['icc'],' pp')} versus previous month).")
    aligned=next((r for r in hist if r["period"]==f["period"]),None)
    if aligned and c["period"]!=f["period"]:
        text+=" "+t(f"En {month(f['period'],en)} (mes del comercio), fue {n(aligned['icc'])}.",f"In {month(f['period'],en)} (retail reference month), it was {n(aligned['icc'])}.")
    if c["status"]=="retained":
        text+=" "+t("Actualización no verificada; último dato validado.","Refresh not verified; last validated observation.")
    return text+" "+t("Es una medida de opinión, no de ventas; no establece causalidad.","This measures opinion, not sales; it does not establish causality.")

def render_html(f,en=False):
    c=content(f,en);t=c["t"];n=c["n"];e=lambda x:escape(str(x),quote=True)
    def color(v):return "pos" if v is not None and v>0 else "neg" if v is not None and v<0 else "neutral"
    def card(x):
        return f'<div class="card"><small>{e(x[0])}</small><strong class="{color(x[3])}">{e(x[1])}</strong><small>{e(x[2])}</small></div>'
    def ranklist(rows,empty):
        if not rows:return f'<p class="muted">{e(empty)}</p>'
        return '<ul class="ranklist">'+''.join(f'<li><span>{e(label(r["series_id"],en))}</span><strong class="{color(r["yoy_pct"])}">{e(n(r["yoy_pct"],signed=True))}</strong></li>' for r in rows)+'</ul>'
    def table(headers,rows,classes):
        return '<div class="scroll"><table><thead><tr>'+''.join(f'<th>{e(h)}</th>' for h in headers)+'</tr></thead><tbody>'+''.join('<tr>'+''.join(f'<td class="{e(k)}">{e(v)}</td>' for v,k in zip(row,cls))+'</tr>' for row,cls in zip(rows,classes))+'</tbody></table></div>'
    consumer=consumer_reading(f,en)
    source=f.get('consumer',{}).get('source')
    consumer_html='' if consumer is None else f'<section><h2>{e(t("Confianza del consumidor","Consumer confidence"))}</h2><p>{e(consumer)}</p>'+ (f'<p class="muted"><a href="{e(source)}">Fedesarrollo · EOC</a></p>' if source else '')+'</section>'
    active=f["alerts"][:4]
    rows=[(label(a["series_id"],en),n(a["yoy_pct"],signed=True),n(a["trend3_pct"],signed=True),n(a["acceleration_pp"]," pp",True),alert_reading(a,en)) for a in active]
    classes=[("", "numeric "+color(a["yoy_pct"]), "numeric "+color(a["trend3_pct"]), "numeric "+color(a["acceleration_pp"]),"reading") for a in active]
    watch_table=table([t("Categoría","Category"),t("Último mes (interanual)","Latest month (YoY)"),t("Promedio 3 meses","3-month avg. YoY"),t("Cambio de tendencia","Trend change"),t("Qué significa","What it means")],rows,classes) if rows else ""
    forecast_rows=[(month(r["period"],en),n(r["yoy_pct"],signed=True),n(r["yoy_lower95_pct"],signed=True)+" / "+n(r["yoy_upper95_pct"],signed=True)) for r in f["forecasts"]]
    forecast=table([t("Mes","Month"),t("Real interanual previsto","Forecast real YoY"),t("Banda 95%","95% band")],forecast_rows,[("","numeric "+color(r["yoy_pct"]),"numeric") for r in f["forecasts"]])
    next_=f["forecasts"][0]
    recs=''.join(f'<article><h3>{e(title)}</h3><p>{e(action)}</p><p class="muted">{e(owner)}</p></article>' for title,owner,action in c["recs"])
    return f'''<!doctype html><html lang="{t("es","en")}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{e(t("Informe ejecutivo","Executive briefing"))} | {e(f["period"])}</title><style>{STYLE}</style></head><body>
<header><div class="top"><small>MARKET INTELLIGENCE AI / COLOMBIA</small><div class="actions"><a href="index.html">{e(t("Volver al dashboard","Back to dashboard"))}</a><a href="{t("report-en.html","report.html")}">{t("English","Español")}</a><button onclick="window.print()">{e(t("Imprimir / Guardar PDF","Print / Save PDF"))}</button></div></div><h1>{e(c["title"])}</h1><p>{e(t("Informe mensual · Variación real interanual","Monthly briefing · Real year-over-year change"))} · {e(month(f["period"],en))} · DANE EMC</p></header>
<main class="wrap"><p class="lead">{e(c["lead"])}</p><div class="cards">{''.join(card(x) for x in c["cards"])}</div>
<div class="split"><section><h2>{e(t("Dónde crece más","Strongest growth"))}</h2>{ranklist(c["growing"],t("Ninguna categoría registra crecimiento real.","No category shows real growth."))}<p class="muted">{e(t("Hasta tres categorías con mayor crecimiento real interanual.","Up to three categories with the highest real YoY growth."))}</p></section>
<section><h2>{e(t("Dónde caen las ventas","Where sales decline"))}</h2>{ranklist(c["falling"],t("Ninguna categoría registra caída real.","No category shows a real decline."))}<p class="muted">{e(t("Hasta tres categorías con las mayores caídas reales interanuales.","Up to three categories with the largest real YoY declines."))}</p></section></div>
{consumer_html}
<section><h2>{e(t("Qué debemos vigilar","What to watch"))}</h2><p>{e(c["watch"])}</p>{watch_table}<p class="muted">{e(t("Último mes y promedio móvil de 3 meses: variación real respecto al año anterior. Cambio de tendencia: diferencia frente al promedio de los 3 meses previos (pp). Se muestran hasta cuatro prioridades;","Latest month and 3-month mean: real YoY growth. Trend change compares the preceding 3-month mean (pp). Up to four priorities are shown;"))} <a href="market_alerts.json">{e(t("ver todas","see all"))}</a>.</p></section>
<section class="forecast"><h2>{e(t("Qué podemos esperar","What to expect"))}</h2><div class="forecast-summary"><div><p><strong>{e(c["forecast"])}</strong></p><p>{e(c["uncertainty"])}</p></div><div class="forecast-next"><small>{e(t("Próximo dato previsto · ","Next forecast observation · ")+month(next_["period"],en))}</small><strong class="{color(next_["yoy_pct"])}">{e(n(next_["yoy_pct"],signed=True))}</strong><span>{e(t("Rango 95%: ","95% band: ")+n(next_["yoy_lower95_pct"],signed=True)+" / "+n(next_["yoy_upper95_pct"],signed=True))}</span></div></div><p class="muted">{e(t("Pronósticos del índice real agregado, seis meses desde el último dato publicado. Bandas empíricas de incertidumbre, no garantías.","Aggregate real-index forecasts for six months after the latest published observation. Empirical uncertainty bands, not guarantees."))}</p>
<details><summary>{e(t("Ver pronóstico completo y validación","View full forecast and validation"))}</summary>{forecast}<p class="muted">{e(c["evaluation"])}</p></details></section>
<section><h2>{e(t("Qué haría ahora","Suggested next actions"))}</h2><div class="rec">{recs}</div></section>
<section class="trust"><h2>{e(t("Fuente y alcance","Source and scope"))}</h2><p>{e(c["trust"])}</p><p class="muted">{e(c["limitations"])}</p><div class="links"><a href="{SOURCE}">DANE · EMC</a><a href="market_kpis.csv">KPIs CSV</a><a href="forecasts.csv">{t("Pronósticos CSV","Forecasts CSV")}</a><a href="model_performance.csv">{t("Métricas CSV","Metrics CSV")}</a><a href="market_alerts.json">{t("Alertas JSON","Alerts JSON")}</a></div></section></main><footer>Market Intelligence AI · Camila Leal Ledesma</footer></body></html>'''

def render_markdown(f):
    c=content(f);n=c["n"]
    lines=[f"# Informe ejecutivo · {f['period']}",f"**{c['title']}**",c["lead"],"",
           "## Dónde crece más"]
    lines += [f"- {label(r['series_id'])}: {n(r['yoy_pct'],signed=True)}" for r in c["growing"]] or ["- Ninguna categoría muestra crecimiento real."]
    lines+=["","## Dónde caen las ventas"]
    lines += [f"- {label(r['series_id'])}: {n(r['yoy_pct'],signed=True)}" for r in c["falling"]] or ["- Ninguna categoría muestra caída real."]
    consumer=consumer_reading(f)
    if consumer is not None:
        lines += ["","## Confianza del consumidor",consumer]
        if f.get("consumer",{}).get("source"): lines.append(f"[Fedesarrollo · EOC]({f['consumer']['source']})")
    lines+=["","## Qué vigilar",c["watch"],"",
            "| Categoría | Último mes | Promedio 3m | Cambio de tendencia | Lectura |","|---|---:|---:|---:|---|"]
    for a in f["alerts"][:4]:
        lines.append(f"| {label(a['series_id'])} | {n(a['yoy_pct'],signed=True)} | {n(a['trend3_pct'],signed=True)} | {n(a['acceleration_pp'],' pp',True)} | {alert_reading(a)} |")
    if not f["alerts"]:lines.append("| Sin alertas | — | — | — | — |")
    lines+=["","## Qué podemos esperar",c["forecast"],c["uncertainty"],"",
            "| Mes | Real interanual | Banda 95% |","|---|---:|---:|"]
    for r in f["forecasts"]:lines.append(f"| {r['period']} | {n(r['yoy_pct'],signed=True)} | {n(r['yoy_lower95_pct'],signed=True)} / {n(r['yoy_upper95_pct'],signed=True)} |")
    lines+=["","## Qué haría ahora"]
    for title,owner,action in c["recs"]:lines.append(f"- **{title}** · {owner}. {action}")
    lines+=["","## Fuente y alcance",c["trust"],"",c["limitations"],"",f"[Informe ejecutivo]({SITE}report.html) · [Fuente oficial]({SOURCE}) · [Alertas]({SITE}market_alerts.json)",""]
    return "\n".join(lines)

def build_report(data,verification,forecast_report,out:Path,consumer=None):
    facts=derive_brief(data,verification,forecast_report)
    if consumer is not None: facts["consumer"]=consumer
    (out/"report.html").write_text(render_html(facts),encoding="utf-8")
    (out/"report-en.html").write_text(render_html(facts,True),encoding="utf-8")
    (out/"executive_summary.md").write_text(render_markdown(facts),encoding="utf-8")
    feed={"schema":1,"period":facts["period"],"source":SOURCE,"count":len(facts["alerts"]),
          "definition":"Screening rules, not statistically significant or causal claims; published DANE data may be revised.",
          "alerts":facts["alerts"]}
    (out/"market_alerts.json").write_text(json.dumps(feed,ensure_ascii=False,allow_nan=False,indent=2)+"\n",encoding="utf-8")
    return facts
