"""Independent cross-check against DANE's published variations (comparable rows only)."""
from io import BytesIO
import re
import numpy as np
import pandas as pd
from src.transform import MONTHS


def validate(kpis, official_bytes):
    raw=pd.read_excel(BytesIO(official_bytes),sheet_name='1.1',header=None)
    latest=kpis.date.max()
    month=next(k for k,v in MONTHS.items() if v==latest.month)
    if not any(re.search(rf'\b{month}\s+{latest.year}p?\b',str(v),re.I) for v in raw.iloc[:10,0]):
        raise ValueError('Official annex period mismatch')
    mapping={3:'C02',4:'C03',5:'C04',6:'C05',7:'C06',8:'C07',9:'C08',10:'C09',13:'C11',14:'C12',15:'C13',16:'C14',17:'C15',18:'C16'}
    checks=[]
    for _,row in raw.iterrows():
        label=str(row.iloc[0]).strip(); m=re.match(r'^(\d+)\.\s',label)
        sid=mapping.get(int(m[1])) if m else None
        if label.startswith('Total comercio minorista sin vehículos automotores ni motocicletas'): sid='T02'
        if label.startswith('Total comercio minorista sin combustibles ni vehículos'): sid='T04'
        if sid is None: continue
        for kind,offset in [('nominal',0),('real',1)]:
            g=kpis[(kpis.date.eq(latest)) & kpis.series_id.eq(sid) & kpis.index_type.eq(kind)].iloc[0]
            for metric,col in [('yoy_pct',1),('ytd_pct',4),('rolling12_pct',7)]:
                published=float(row.iloc[col+offset]); calculated=float(g[metric]); error=abs(published-calculated)
                checks.append(dict(series_id=sid,index_type=kind,metric=metric,official=published,calculated=calculated,absolute_error_pp=error))
    if len(checks)!=96 or len({(c['series_id'],c['index_type'],c['metric']) for c in checks})!=96:
        raise ValueError('Unexpected official comparison coverage')
    max_error=max(c['absolute_error_pp'] for c in checks)
    if not np.isfinite(max_error) or any(not np.isfinite(c['absolute_error_pp']) or c['absolute_error_pp']>0.05 for c in checks):
        raise ValueError(f'Official variation mismatch: {max_error:.6f} pp')
    return {'period':latest.strftime('%Y-%m'),'status':'passed','checks':len(checks),'tolerance_pp':0.05,'max_absolute_error_pp':max_error,'excluded_series':['C01','C10','T01','T03'],'details':checks}
