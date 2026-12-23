"""Forecast entry point; legacy candidate helpers preserved for pilot reproducibility."""
from pathlib import Path
import numpy as np

H=6
MODELS=('seasonal_naive','seasonal_drift','log_seasonal_regression')

def predict(y, model):
    y=np.asarray(y,dtype=float)
    if len(y)<36 or not np.isfinite(y).all() or (y<=0).any():
        raise ValueError('Forecast requires positive finite monthly history')
    base=y[-12:-12+H]
    if model=='seasonal_naive': return base.copy()
    if model=='seasonal_drift':
        drift=np.median(np.log(y[-12:]/y[-24:-12]))
        return base*np.exp(0.5*drift)
    if model!='log_seasonal_regression': raise ValueError(model)
    # Fixed 60-month window, linear log trend and monthly fixed effects.
    n=len(y); t=np.arange(max(0,n-60),n+H)
    X=np.column_stack([np.ones(len(t)),(t-n)/12,*[(t%12==m).astype(float) for m in range(1,12)]])
    beta=np.linalg.lstsq(X[:-H],np.log(y[-(len(t)-H):]),rcond=None)[0]
    return np.exp(X[-H:]@beta)

def errors(y, model, start, stop):
    # Each origin forecasts six months entirely within its assigned target block.
    return np.array([y[o:o+H]-predict(y[:o],model) for o in range(start,stop-H+1)])

def run(source=Path("data/processed/market_indices.csv"), dest=Path("data/processed"), force=False):
    from src.forecast_engine import run as run_engine
    return run_engine(source, dest, force)

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Refresh validated market forecasts")
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    run(force=args.force)
