"""Retrospective nested rolling-origin audit; does not change production forecasts."""
import json
from pathlib import Path
import numpy as np
import pandas as pd
from src.forecast import predict, MODELS, H


def audit(source=Path('data/processed/market_indices.csv')):
    df=pd.read_csv(source)
    df=df[(df.index_type=='real') & (df.series_id.str.startswith('C') | (df.series_id=='T01'))]
    rows=[]
    for sid,g in df.groupby('series_id'):
        g=g.sort_values('date'); y=g.index_value.to_numpy(float); n=len(y)
        # Nonoverlapping six-month outer target blocks. Inner target blocks
        # end before the outer origin; calibration is separate from selection.
        for o in range(n-48,n-H+1,H):
            a,b=o-48,o-24
            def residuals(m,start,end):
                return np.array([y[i:i+H]-predict(y[:i],m) for i in range(start,end-H+1)])
            winner=min(MODELS,key=lambda m:np.abs(residuals(m,a,b)).mean())
            cal=residuals(winner,b,o)
            # Finite-sample rank correction, empirical not distribution-free
            # for dependent rolling time-series errors.
            q=[]
            for level in (.8,.95):
                rank=min(len(cal),int(np.ceil((len(cal)+1)*level)))
                q.append(np.sort(np.abs(cal),axis=0)[rank-1])
            p=predict(y[:o],winner); base=predict(y[:o],'seasonal_naive'); actual=y[o:o+H]
            scale=np.mean(np.abs(y[12:o]-y[:o-12]))
            for h in range(H):
                e=actual[h]-p[h]; eb=actual[h]-base[h]
                rows.append(dict(series_id=sid,origin=str(g.date.iloc[o-1]),horizon=h+1,model=winner,error=e,baseline_error=eb,mase=abs(e)/scale if scale else np.nan,covered80=abs(e)<=q[0][h],covered95=abs(e)<=q[1][h]))
    r=pd.DataFrame(rows)
    def metrics(g):
        return dict(n=len(g),mae=float(g.error.abs().mean()),baseline_mae=float(g.baseline_error.abs().mean()),rmse=float(np.sqrt((g.error**2).mean())),mase=float(g.mase.mean()),bias=float(g.error.mean()),coverage80=float(g.covered80.mean()),coverage95=float(g.covered95.mean()))
    by_series={k:metrics(v) for k,v in r.groupby('series_id')}
    report=dict(overall=metrics(r),by_horizon={str(k):metrics(v) for k,v in r.groupby('horizon')},by_series=by_series,series_beating_baseline=sum(v['mae']<v['baseline_mae'] for v in by_series.values()),note='Retrospective nested audit; historical revised data and previously inspected periods; not independent prospective validation.')
    dest=Path('data/forecast_audit'); dest.mkdir(parents=True,exist_ok=True)
    r.to_csv(dest/'nested_errors.csv',index=False)
    (dest/'nested_report.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in report.items() if k!='by_series'},indent=2))
    return report

if __name__=='__main__': audit()
