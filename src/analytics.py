"""Monthly market intelligence; rates in percent, differences in percentage points."""
import json
from pathlib import Path
import numpy as np
import pandas as pd
from src.transform import LABELS


def calculate(data):
    d = data.copy()
    d['date'] = pd.to_datetime(d.date)
    if d.duplicated(['date','series_id','index_type']).any():
        raise ValueError('Duplicate observation')
    expected = pd.date_range('2013-01-01', d.date.max(), freq='MS')
    frames = []
    for (sid, kind), g in d.groupby(['series_id','index_type']):
        g = g.sort_values('date').copy()
        if not pd.DatetimeIndex(g.date).equals(expected):
            raise ValueError(f'Incomplete series {sid}/{kind}')
        x = g.index_value
        if not np.isfinite(x).all() or (x <= 0).any():
            raise ValueError('Invalid index')
        g['yoy_pct'] = (x / x.shift(12) - 1)*100
        g['mom_pct'] = (x / x.shift(1) - 1)*100
        ytd = x.groupby(g.date.dt.year).cumsum()
        g['ytd_pct'] = (ytd / ytd.shift(12)-1)*100
        r = x.rolling(12).sum()
        g['rolling12_pct'] = (r/r.shift(12)-1)*100
        y = g.yoy_pct
        g['trend3_pct'] = y.rolling(3).mean()
        g['acceleration_pp'] = g.trend3_pct - g.trend3_pct.shift(3)
        g['volatility36_pp'] = y.rolling(36).std(ddof=1)
        prior = y.shift(1).rolling(36)
        median = prior.median()
        mad = prior.apply(lambda a: np.median(np.abs(a-np.median(a))), raw=True)
        g['robust_z'] = (0.67448975*(y-median)/mad.where(mad>0))
        frames.append(g)
    out = pd.concat(frames,ignore_index=True)
    if set(zip(out.series_id,out.index_type)) != {(s,k) for k,v in LABELS.items() for s in v}:
        raise ValueError('Unexpected series catalog')
    return out.sort_values(['date','series_id','index_type']).reset_index(drop=True)


def signals(kpis):
    real = kpis[kpis.index_type.eq('real')].copy()
    nominal = kpis[kpis.index_type.eq('nominal')][['date','series_id','yoy_pct']].rename(columns={'yoy_pct':'nominal_yoy_pct'})
    real = real.merge(nominal,on=['date','series_id'],validate='one_to_one')
    real['implicit_price_pct'] = ((1+real.nominal_yoy_pct/100)/(1+real.yoy_pct/100)-1)*100
    real.loc[real.series_id.eq('C16'),'implicit_price_pct'] = np.nan
    real = real[real.series_id.str.startswith('C')].copy()
    real['rank'] = real.groupby('date').yoy_pct.rank(method='min',ascending=False).astype('Int64')
    # Historical threshold uses only preceding observations, not the current month.
    real = real.sort_values(['series_id','date'])
    real['threshold_pp'] = real.groupby('series_id').acceleration_pp.transform(lambda s:s.abs().shift(1).rolling(36).quantile(.75)).clip(lower=1)
    a,t,h = real.acceleration_pp,real.trend3_pct,real.threshold_pp
    real['signal'] = np.select([a.isna()|t.isna()|h.isna(),a.abs()<h,(t>0)&(a>0),(t>0)&(a<0),(t<0)&(a>0),(t<0)&(a<0)],['insufficient_history','stable_momentum','accelerating_expansion','slowing_expansion','easing_contraction','deepening_contraction'],default='neutral')
    real['anomaly'] = real.robust_z.abs().ge(3.5).where(real.robust_z.notna()).astype('boolean')
    return real.sort_values(['date','rank','series_id'])


def seasonality(kpis):
    # Centered 12-month moving average removes trend; descriptive, not a forecast.
    rows=[]
    for sid,g in kpis[kpis.index_type.eq('real')].groupby('series_id'):
        g=g.sort_values('date'); x=g.index_value
        trend=(x.rolling(12).mean().shift(-5)+x.rolling(12).mean().shift(-6))/2
        ratio=x/trend
        m=ratio.groupby(g.date.dt.month).median(); m=m/m.mean()*100
        for month,value in m.items():
            rows.append({'series_id':sid,'month':int(month),'seasonal_index':value,'observations':int(ratio[g.date.dt.month.eq(month)].count())})
    return pd.DataFrame(rows)


def write_outputs(kpis, sig, seasonal, report, dest):
    dest=Path(dest); dest.mkdir(parents=True,exist_ok=True)
    latest=kpis.date.max()
    market=kpis[(kpis.date.eq(latest)) & kpis.series_id.eq('T01')]
    cats=sig[sig.date.eq(latest)]
    snapshot={'period':latest.strftime('%Y-%m'),'market_scope':'Total comercio minorista sin otros vehículos','market':json.loads(market.to_json(orient='records',date_format='iso')),'categories':json.loads(cats.to_json(orient='records',date_format='iso'))}
    for name,df in [('market_kpis',kpis),('category_signals',sig),('seasonality',seasonal)]:
        df.to_csv(dest/f'{name}.csv',index=False,date_format='%Y-%m-%d',float_format='%.10f')
    for name,obj in [('market_snapshot',snapshot),('validation_report',report)]:
        (dest/f'{name}.json').write_text(json.dumps(obj,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf-8')
