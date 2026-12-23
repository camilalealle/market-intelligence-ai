"""Six-month market forecasts, rolling model selection and empirical uncertainty."""
from functools import lru_cache
import hashlib
import json
import os
from pathlib import Path
import tempfile
import warnings

import numpy as np
import pandas as pd
import scipy
import statsmodels
from statsmodels.tools.sm_exceptions import ConvergenceWarning
from statsmodels.tsa.holtwinters import ExponentialSmoothing
from src.forecast import H, predict

CANDIDATES = ("seasonal_naive", "seasonal_drift", "holt_winters")
BASE = CANDIDATES[0]
SERIES = {f"C{i:02d}" for i in range(1, 17)} | {"T01"}
SELECTION_MONTHS = 24
CALIBRATION_MONTHS = 36
TEST_MONTHS = 48
MIN_GAIN = .10
FILES = ("forecasts.csv", "model_performance.csv", "forecast_backtest.csv")
METHOD_VERSION = "rolling-policy-v1"

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def signature(source):
    return {
        "source_sha256": sha(source),
        "method_version": METHOD_VERSION,
        "implementation_sha256": hashlib.sha256(
            Path(__file__).read_bytes() + Path(__file__).with_name("forecast.py").read_bytes()
        ).hexdigest(),
        "dependencies": {"numpy": np.__version__, "pandas": pd.__version__,
                         "scipy": scipy.__version__, "statsmodels": statsmodels.__version__},
    }

def cached_report(dest, sig):
    try:
        report = json.loads((dest / "forecast_report.json").read_text(encoding="utf-8"))
        if all(report.get(k) == v for k, v in sig.items()) and all(
            sha(dest / f) == report["artifact_sha256"][f] for f in FILES
        ):
            return report
    except (OSError, KeyError, ValueError, TypeError):
        pass
    return None

def fit_forecast(y, model):
    if model != "holt_winters":
        out = predict(y, model)
    else:
        # Same fixed specification used in candidate comparison; no test tuning.
        with warnings.catch_warnings():
            warnings.simplefilter("error", ConvergenceWarning)
            fit = ExponentialSmoothing(
                np.log(y), trend="add", damped_trend=True,
                seasonal="add", seasonal_periods=12
            ).fit()
            out = np.exp(fit.forecast(H))
    out = np.asarray(out, dtype=float)
    if out.shape != (H,) or not np.isfinite(out).all() or (out <= 0).any():
        raise ValueError("Invalid forecast")
    return out

class RollingPolicy:
    """All fits and model selections at origin o use only y[:o]."""
    def __init__(self, y, fit_fn=fit_forecast):
        self.y = np.asarray(y, dtype=float)
        self.fit_fn = fit_fn
        self.failures = 0
        if not np.isfinite(self.y).all() or (self.y <= 0).any():
            raise ValueError("Invalid index values")

    @lru_cache(maxsize=None)
    def fit(self, o, model):
        if o < 36 or o > len(self.y):
            raise ValueError(f"Invalid forecast origin: {o}")
        try:
            return self.fit_fn(self.y[:o], model), True
        except (ValueError, RuntimeError, FloatingPointError, np.linalg.LinAlgError,
                ConvergenceWarning):
            if model == BASE:
                raise
            self.failures += 1
            return self.fit(o, BASE)[0], False

    @lru_cache(maxsize=None)
    def policy(self, o):
        # Four nonoverlapping completed six-month blocks, all prior to o.
        prior = range(o - SELECTION_MONTHS, o, H)
        scores = {}
        for model in CANDIDATES:
            pairs = [self.fit(i, model) for i in prior]
            if all(ok for _, ok in pairs):
                scores[model] = float(np.mean(np.concatenate([
                    np.abs(self.y[i:i + H] - p)
                    for i, (p, _) in zip(prior, pairs)
                ])))
        best = min(scores, key=scores.get)
        chosen = best if scores[best] < (1-MIN_GAIN) * scores[BASE] else BASE
        p, ok = self.fit(o, chosen)
        return p, chosen, chosen if ok else BASE, scores

    def bands(self, o):
        p, _, _, _ = self.policy(o)
        # Calibration uses rolling origins whose entire target window is
        # observed by o, including their own historical model selection.
        # Normalize by the trailing 12-month median known at each origin,
        # not by the predicted/actual value: near-zero pandemic observations
        # would otherwise create uninformatively explosive relative bands.
        relative_errors = np.array([
            np.abs(self.y[i:i + H] - self.policy(i)[0]) / np.median(self.y[i-12:i])
            for i in range(o - CALIBRATION_MONTHS, o - H + 1)
        ])
        q80, q95 = empirical_ranks(relative_errors)
        scale = np.median(self.y[o-12:o])
        return np.maximum(0,p-q80*scale), p+q80*scale, np.maximum(0,p-q95*scale), p+q95*scale

    def clear(self):
        self.fit.cache_clear()
        self.policy.cache_clear()

def empirical_ranks(errors):
    if errors.ndim != 2 or errors.shape[1] != H or not np.isfinite(errors).all() or (errors < 0).any():
        raise ValueError("Invalid calibration residuals")
    n = len(errors)
    if n < 19:
        raise ValueError("Insufficient calibration residuals")
    sorted_errors = np.sort(errors, axis=0)
    return tuple(sorted_errors[min(n, int(np.ceil((n+1)*level)))-1] for level in (.80, .95))

def load_data(source):
    df = pd.read_csv(source)
    d = df.loc[df.index_type.eq("real") & df.series_id.isin(SERIES)].copy()
    d["date"] = pd.to_datetime(d.date, errors="raise")
    if set(d.series_id) != SERIES or d.duplicated(["date", "series_id"]).any():
        raise ValueError("Unexpected forecast series or duplicate dates")
    expected = pd.date_range("2013-01-01", d.date.max(), freq="MS")
    if len(expected) < 36 + SELECTION_MONTHS + CALIBRATION_MONTHS + TEST_MONTHS:
        raise ValueError("Insufficient monthly history")
    for sid, g in d.groupby("series_id"):
        if not pd.DatetimeIndex(g.sort_values("date").date).equals(expected):
            raise ValueError(f"Missing or unexpected periods: {sid}")
    if not np.isfinite(d.index_value).all() or (d.index_value <= 0).any():
        raise ValueError("Invalid market index")
    return d, expected

def summarize(g):
    err = g.actual - g.forecast
    base_err = g.actual - g.baseline
    mae = float(err.abs().mean())
    base = float(base_err.abs().mean())
    return dict(n=int(len(g)), mae=mae, baseline_mae=base,
                improvement_pct=100*(1-mae/base) if base > 0 else None,
                rmse=float(np.sqrt(np.mean(err**2))), mase=float(g.scaled_abs_error.mean()),
                bias_actual_minus_forecast=float(err.mean()),
                coverage80=float(g.covered80.mean()), coverage95=float(g.covered95.mean()),
                mean_relative_width80=float(((g.upper80-g.lower80)/g.forecast).mean()),
                mean_relative_width95=float(((g.upper95-g.lower95)/g.forecast).mean()))

def calculate(source):
    d, dates = load_data(source)
    n = len(dates)
    forecasts, backtest, performance, series_reports = [], [], [], []
    for sid, g in d.groupby("series_id"):
        y = g.sort_values("date").index_value.to_numpy(float)
        engine = RollingPolicy(y)
        rows = []
        for o in range(n-TEST_MONTHS, n-H+1, H):
            p, chosen, used, _ = engine.policy(o)
            l80, u80, l95, u95 = engine.bands(o)
            base = engine.fit(o, BASE)[0]
            scale = np.abs(y[12:o]-y[:o-12]).mean()
            if scale <= 0:
                raise ValueError(f"Zero seasonal scale: {sid}")
            for j in range(H):
                actual = float(y[o+j])
                rows.append(dict(series_id=sid, origin=dates[o-1].strftime("%Y-%m-%d"),
                                 date=dates[o+j].strftime("%Y-%m-%d"), horizon=j+1,
                                 selected_model=chosen, model=used,
                                 actual=actual, forecast=float(p[j]), baseline=float(base[j]),
                                 lower80=float(l80[j]), upper80=float(u80[j]),
                                 lower95=float(l95[j]), upper95=float(u95[j]),
                                 scaled_abs_error=float(abs(actual-p[j])/scale),
                                 covered80=bool(l80[j]<=actual<=u80[j]),
                                 covered95=bool(l95[j]<=actual<=u95[j])))
        metrics = summarize(pd.DataFrame(rows))
        backtest.extend(rows)
        p, chosen, used, scores = engine.policy(n)
        l80, u80, l95, u95 = engine.bands(n)
        for j in range(H):
            prev = y[-12+j]
            forecasts.append(dict(series_id=sid, origin=dates[-1].strftime("%Y-%m-%d"),
                                  date=(dates[-1]+pd.offsets.MonthBegin(j+1)).strftime("%Y-%m-%d"),
                                  horizon=j+1, selected_model=chosen, model=used, forecast=float(p[j]),
                                  lower80=float(l80[j]), upper80=float(u80[j]),
                                  lower95=float(l95[j]), upper95=float(u95[j]),
                                  yoy_pct=float(100*(p[j]/prev-1)),
                                  yoy_lower95_pct=float(100*(l95[j]/prev-1)),
                                  yoy_upper95_pct=float(100*(u95[j]/prev-1))))
        performance.append(dict(series_id=sid, selected_model=chosen, model=used,
                                selection_mae=scores[chosen], selection_baseline_mae=scores[BASE],
                                fit_failures=engine.failures, **metrics))
        series_reports.append({**performance[-1], "selection_scores":scores})
        print(f"Forecast validated: {sid} | {used}", flush=True)
        engine.clear()
    arrays = tuple(pd.DataFrame(x) for x in (forecasts, performance, backtest))
    f, p, b = arrays
    if len(f)!=len(SERIES)*H or len(b)!=len(SERIES)*TEST_MONTHS or len(p)!=len(SERIES):
        raise ValueError("Unexpected forecast output dimensions")
    for df,keys in ((f,["series_id","date"]),(b,["series_id","date"])):
        if df.duplicated(keys).any() or not (pd.to_datetime(df.date)>pd.to_datetime(df.origin)).all():
            raise ValueError("Invalid forecast keys or period")
        vals=df[["lower95","lower80","forecast","upper80","upper95"]].to_numpy(float)
        if not np.isfinite(vals).all() or (vals<0).any() or (vals[:,2]<=0).any() or (np.diff(vals,axis=1)<0).any():
            raise ValueError("Invalid prediction bounds")
    overall = summarize(b)
    report = dict(period=dates[-1].strftime("%Y-%m"), horizon=H,
                  selection_months=SELECTION_MONTHS, calibration_months=CALIBRATION_MONTHS,
                  calibration_origins=CALIBRATION_MONTHS-H+1, calibration_scale="trailing_12_month_median", test_months=TEST_MONTHS,
                  test_origins=TEST_MONTHS//H, candidates=list(CANDIDATES),
                  selection_min_improvement_pct=100*MIN_GAIN, overall=overall,
                  series=series_reports,
                  series_beating_baseline=int((p.mae < p.baseline_mae-1e-9).sum()),
                  by_horizon={str(h):summarize(g) for h,g in b.groupby("horizon")},
                  limitations="Retrospective evaluation on revised, previously inspected series. Empirical intervals based on absolute errors scaled by the preceding 12-month median use overlapping calibration origins; nominal coverage is not guaranteed. The horizon starts after the latest published data month, not the current calendar month.")
    return arrays, report

def run(source=Path("data/processed/market_indices.csv"), dest=Path("data/processed"), force=False):
    source, dest = Path(source), Path(dest)
    dest.mkdir(parents=True,exist_ok=True)
    sig=signature(source)
    if not force and cached_report(dest,sig):
        print("Forecast unchanged: validated cached outputs reused.")
        return
    arrays,report=calculate(source)
    with tempfile.TemporaryDirectory(dir=dest) as tmp:
        stage=Path(tmp)
        for df,name in zip(arrays,FILES):
            df.to_csv(stage/name,index=False,float_format="%.10f")
        report.update(sig)
        report["artifact_sha256"]={f:sha(stage/f) for f in FILES}
        (stage/"forecast_report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2,allow_nan=False)+"\n",encoding="utf-8")
        for name in (*FILES,"forecast_report.json"):
            os.replace(stage/name,dest/name)
    print(f"Forecast: {len(arrays[0])} predictions | {len(arrays[2])} historical evaluations")
    print(json.dumps(report["overall"],indent=2))
