"""Build a static dashboard from validated pipeline outputs; no new Python dependencies."""
import json
from pathlib import Path
import shutil
import pandas as pd

ROOT=Path(__file__).resolve().parents[1]

def build():
    data=ROOT/'data/processed'; out=ROOT/'site'; out.mkdir(exist_ok=True)
    snapshot=json.loads((data/'market_snapshot.json').read_text(encoding='utf-8'))
    report=json.loads((data/'validation_report.json').read_text(encoding='utf-8'))
    if report['status']!='passed' or report['period']!=snapshot['period']:
        raise ValueError('Validation period mismatch')
    payload={'snapshot':snapshot,'validation':report}
    for name in ['market_kpis','category_signals','seasonality']:
        df=pd.read_csv(data/f'{name}.csv')
        if 'date' in df and df.date.max()[:7]!=snapshot['period']:
            raise ValueError(f'Stale {name}')
        payload[name]=json.loads(df.to_json(orient='records'))
        shutil.copyfile(data/f'{name}.csv',out/f'{name}.csv')
    for name in ['index.html','style.css','app.js']:
        shutil.copyfile(ROOT/'dashboard'/name,out/name)
    (out/'data.js').write_text('window.MARKET_DATA='+json.dumps(payload,ensure_ascii=False,allow_nan=False)+';\n',encoding='utf-8')
    print(f'Dashboard built: {snapshot["period"]} | {len(payload["market_kpis"])} observations | {out}')

if __name__=='__main__': build()
