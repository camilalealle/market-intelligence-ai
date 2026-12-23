"""Exploratory retrospective comparison; does not modify production data."""
import argparse
import hashlib
import json
import warnings
from pathlib import Path
from time import perf_counter

import numpy as np
import pandas as pd
from statsmodels.tsa.holtwinters import ExponentialSmoothing
from statsmodels.tsa.statespace.sarimax import SARIMAX
from statsmodels.tools.sm_exceptions import ConvergenceWarning
from src.forecast import H, MODELS, predict

CANDIDATES = (*MODELS, "holt_winters", "sarima")
BASE = "seasonal_naive"
SERIES = {f"C{i:02d}" for i in range(1, 17)} | {"T01"}

def fit_forecast(y, model):
    if model in MODELS:
        p = predict(y, model)
    else:
        z = np.log(y)
        with warnings.catch_warnings():
            warnings.simplefilter("error", ConvergenceWarning)
            if model == "holt_winters":
                fitted = ExponentialSmoothing(
                    z, trend="add", damped_trend=True, seasonal="add",
                    seasonal_periods=12,
                ).fit()
            elif model == "sarima":
                fitted = SARIMAX(
                    z, order=(0, 1, 1), seasonal_order=(0, 1, 1, 12),
                ).fit(disp=False, maxiter=80)
                if not fitted.mle_retvals.get("converged", False):
                    raise ValueError("SARIMA did not converge")
            else:
                raise ValueError(f"Unknown model: {model}")
            p = np.exp(fitted.forecast(H))
    p = np.asarray(p)
    if p.shape != (H,) or not np.isfinite(p).all() or (p <= 0).any():
        raise ValueError("Invalid forecast")
    return p

def evaluate(source, dest, candidates=CANDIDATES):
    start = perf_counter()
    source, dest = Path(source), Path(dest)
    df = pd.read_csv(source)
    df = df.loc[(df.index_type == "real") & df.series_id.isin(SERIES)].copy()
    if set(df.series_id) != SERIES or df.duplicated(["date", "series_id"]).any():
        raise ValueError("Unexpected series or duplicate observations")
    df["date"] = pd.to_datetime(df["date"])
    rows, failures, choices = [], [], []
    latest = df.date.max()
    for sid, g in df.groupby("series_id"):
        g = g.sort_values("date")
        dates = pd.DatetimeIndex(g.date)
        y = g.index_value.to_numpy(float)
        n = len(y)
        if (n < 120 or dates[-1] != latest or
            not dates.equals(pd.date_range("2013-01-01", latest, freq="MS")) or
            not np.isfinite(y).all() or (y <= 0).any()):
            raise ValueError(f"Invalid history: {sid}")
        # Twelve disjoint target blocks. First four supply trailing evaluation
        # history for policy selection; last eight are common outer blocks.
        origins = list(range(n-72, n-H+1, H))
        forecasts, success = {}, {}
        for o in origins:
            for model in candidates:
                try:
                    forecasts[o, model] = fit_forecast(y[:o], model)
                    success[o, model] = True
                except (ValueError, RuntimeError, FloatingPointError, np.linalg.LinAlgError, ConvergenceWarning) as exc:
                    if model == BASE:
                        raise
                    forecasts[o, model] = forecasts[o, BASE].copy()
                    success[o, model] = False
                    failures.append(dict(series_id=sid, origin=dates[o-1].strftime("%Y-%m-%d"), model=model, error=str(exc)))
        for j in range(4, len(origins)):
            o = origins[j]
            prior = origins[j-4:j]
            prior_mae = {
                m: float(np.concatenate([np.abs(y[i:i+H] - forecasts[i,m]) for i in prior]).mean())
                for m in candidates
                if all(success[i,m] for i in prior)
            }
            # Predeclared conservative policy: change from baseline only if
            # previous 24 months show >=10% improvement. No outer targets
            # enter model selection at this origin.
            best = min(prior_mae, key=prior_mae.get)
            chosen = best if prior_mae[best] < 0.9 * prior_mae[BASE] else BASE
            used = chosen if success[o,chosen] else BASE
            scale = np.abs(y[12:o] - y[:o-12]).mean()
            if scale <= 0:
                raise ValueError(f"Zero MASE scale: {sid}")
            choices.append(dict(series_id=sid, origin=dates[o-1].strftime("%Y-%m-%d"), selected=chosen, used=used, prior_mae=float(prior_mae[chosen]), prior_baseline_mae=float(prior_mae[BASE])))
            for model in (*candidates, "conservative_policy"):
                used_model = used if model == "conservative_policy" else model
                p = forecasts[o,used_model]
                for h in range(H):
                    error = float(y[o+h] - p[h])
                    rows.append(dict(series_id=sid, origin=dates[o-1].strftime("%Y-%m-%d"), target=dates[o+h].strftime("%Y-%m-%d"), horizon=h+1, model=model, actual=float(y[o+h]), forecast=float(p[h]), error=error, absolute_error=abs(error), scaled_absolute_error=abs(error)/scale, fallback=(chosen!=used if model=="conservative_policy" else not success[o,model])))
        print(f"Completed {sid}", flush=True)
    results = pd.DataFrame(rows)
    def summarize(g):
        return {"n": int(len(g)), "mae": float(g.absolute_error.mean()),
                "rmse": float(np.sqrt(np.mean(g.error**2))),
                "mase": float(g.scaled_absolute_error.mean()), "bias": float(g.error.mean()),
                "fallback_predictions": int(g.fallback.sum())}
    fixed = {m:summarize(g) for m,g in results.groupby("model")}
    series_rows = []
    for (sid,model),g in results.groupby(["series_id","model"]):
        series_rows.append({"series_id":sid,"model":model,**summarize(g)})
    metrics = pd.DataFrame(series_rows)
    for model, item in fixed.items():
        a=metrics[metrics.model.eq(model)].set_index("series_id").mae
        b=metrics[metrics.model.eq(BASE)].set_index("series_id").mae
        item["series_beating_baseline"] = int((a<b-1e-9).sum())
        item["series_equal_baseline"] = int(np.isclose(a,b,atol=1e-9,rtol=0).sum())
    report = {
        "period": latest.strftime("%Y-%m"), "source_sha256":hashlib.sha256(source.read_bytes()).hexdigest(),
        "models":fixed, "t01":{m:summarize(g) for m,g in results[results.series_id.eq("T01")].groupby("model")},
        "policy_selection_counts":pd.DataFrame(choices).selected.value_counts().to_dict(),
        "failure_count":len(failures),
        "outer_blocks_per_series":8, "horizon":H,
        "outer_target_start":results.target.min(), "outer_target_end":results.target.max(),
        "note":"Exploratory retrospective comparison of revised historical data, not independent prospective validation. Nonconverged/invalid candidate forecasts use Seasonal Naive; failure count includes inner training blocks. Policy uses preceding four disjoint blocks only; the 10% threshold is a proposed heuristic, not a statistical test."
    }
    if len(results) != 17*8*6*(len(candidates)+1):
        raise ValueError("Unexpected evaluation count")
    dest.mkdir(parents=True, exist_ok=True)
    results.to_csv(dest/"model_errors.csv",index=False)
    metrics.to_csv(dest/"metrics_by_series.csv",index=False)
    pd.DataFrame(choices).to_csv(dest/"policy_choices.csv",index=False)
    pd.DataFrame(failures,columns=["series_id","origin","model","error"]).to_csv(dest/"fit_failures.csv",index=False)
    (dest/"comparison_report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    print(json.dumps(report,indent=2,ensure_ascii=False))
    print(f"Elapsed seconds: {perf_counter()-start:.1f}")
    return report

if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source",default="data/processed/market_indices.csv")
    parser.add_argument("--dest",default="data/forecast_model_comparison")
    parser.add_argument("--reduced", action="store_true", help="Compare Seasonal Naive, seasonal drift and Holt-Winters only")
    args=parser.parse_args()
    candidates=(BASE,"seasonal_drift","holt_winters") if args.reduced else CANDIDATES
    evaluate(args.source,args.dest,candidates)
