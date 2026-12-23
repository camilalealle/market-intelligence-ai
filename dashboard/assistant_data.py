"""Read-only compact data contract for the public assistant; no additional dependencies."""
from pathlib import Path
import json
import math

IDS = ["T01"] + [f"C{i:02d}" for i in range(1, 17)]
FIELDS = ("index_value", "yoy_pct", "trend3_pct", "acceleration_pp",
          "ytd_pct", "rolling12_pct", "signal", "anomaly")
SOURCE = "https://www.dane.gov.co/index.php/estadisticas-por-tema/comercio-interno/encuesta-mensual-de-comercio-emc"


def _unique(rows, keys):
    out = {}
    for row in rows:
        key = tuple(row[k] for k in keys)
        if key in out:
            raise ValueError(f"Duplicate assistant key: {key}")
        out[key] = row
    return out


def build_assistant_data(payload, target: Path):
    period = payload["snapshot"]["period"]
    snapshot = payload["snapshot"]
    real = _unique([r for r in snapshot["market"] if r["index_type"] == "real"]
                   + snapshot["categories"], ("series_id",))
    nominal = _unique([r for r in snapshot["market"] if r["index_type"] == "nominal"],
                      ("series_id",))
    history = _unique([r for r in payload["market_kpis"] if r["series_id"] in IDS],
                      ("series_id", "date", "index_type"))
    predicted = _unique(payload["forecasts"], ("series_id", "horizon"))
    performance = _unique(payload["forecast_report"]["series"], ("series_id",))
    result = {"schema": 1, "period": period, "source": SOURCE, "series": {}}
    dates = sorted({d for s, d, kind in history if s == "T01" and kind == "real"})[-24:]
    if len(dates) != 24 or dates[-1][:7] != period:
        raise ValueError("Assistant history mismatch")
    for sid in IDS:
        r = real[(sid,)]
        last = {k: r.get(k) for k in FIELDS}
        last["nominal_yoy_pct"] = nominal[(sid,)]["yoy_pct"] if sid == "T01" else r["nominal_yoy_pct"]
        if r["date"][:7] != period or not math.isfinite(last["yoy_pct"]):
            raise ValueError(f"Assistant latest data invalid: {sid}")
        hist = []
        for date in dates:
            a, n = history[(sid, date, "real")], history[(sid, date, "nominal")]
            hist.append({"period": date[:7], "real_index": a["index_value"],
                         "real_yoy": a["yoy_pct"], "nominal_yoy": n["yoy_pct"]})
        if not math.isclose(hist[-1]["real_yoy"], last["yoy_pct"], abs_tol=1e-7):
            raise ValueError(f"Assistant KPI mismatch: {sid}")
        if not math.isclose(hist[-1]["nominal_yoy"], last["nominal_yoy_pct"], abs_tol=1e-7):
            raise ValueError(f"Assistant nominal KPI mismatch: {sid}")
        f = [predicted[(sid, h)] for h in range(1, 7)]
        fields = ("forecast", "lower95", "upper95", "yoy_pct", "yoy_lower95_pct", "yoy_upper95_pct")
        forecasts = [{"period": r["date"][:7], **{k: r[k] for k in fields}} for r in f]
        season = sorted(({"month": r["month"], "index": r["seasonal_index"]}
                         for r in payload["seasonality"] if r["series_id"] == sid), key=lambda x: x["month"])
        if [r["month"] for r in season] != list(range(1, 13)):
            raise ValueError(f"Assistant seasonal data mismatch: {sid}")
        p = performance[(sid,)]
        result["series"][sid] = {"source_label": r["source_label"], "latest": last,
                                 "history": hist, "forecast": forecasts, "seasonality": season,
                                 "performance": {k: p[k] for k in ("model", "mae", "baseline_mae", "coverage95")}}
    target.write_text(json.dumps(result, ensure_ascii=False, allow_nan=False, separators=(",", ":")), encoding="utf-8")
    return result
