"""Build a static dashboard from validated pipeline outputs; no new Python dependencies."""
import json
import hashlib
from pathlib import Path
import shutil
import pandas as pd
from assistant_data import build_assistant_data
from executive_report import build_report
import re
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from src.consumer import load as load_consumer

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
    prediction=json.loads((data/'forecast_report.json').read_text(encoding='utf-8'))
    if (prediction.get('method_version')!='rolling-policy-v1'
        or prediction['period']!=snapshot['period']
        or prediction['source_sha256']!=hashlib.sha256((data/'market_indices.csv').read_bytes()).hexdigest()):
        raise ValueError('Forecast source or period mismatch: run python -m src.forecast')
    for filename in ['forecasts.csv','model_performance.csv','forecast_backtest.csv']:
        if hashlib.sha256((data/filename).read_bytes()).hexdigest()!=prediction['artifact_sha256'][filename]:
            raise ValueError(f'Forecast artifact integrity mismatch: {filename}')
        shutil.copyfile(data/filename,out/filename)
    forecast=pd.read_csv(data/'forecasts.csv')
    series_ids={f'C{i:02d}' for i in range(1,17)}|{'T01'}
    expected_dates=set(pd.date_range(pd.Timestamp(snapshot['period']+'-01')+pd.offsets.MonthBegin(1),periods=6,freq='MS').strftime('%Y-%m-%d'))
    if (set(forecast.series_id)!=series_ids or len(forecast)!=102
        or forecast.duplicated(['series_id','date']).any()
        or not all(set(g.date)==expected_dates for _,g in forecast.groupby('series_id'))
        or {x['series_id'] for x in prediction['series']}!=series_ids):
        raise ValueError('Forecast series or horizon mismatch')
    payload['forecasts']=json.loads(forecast.to_json(orient='records'))
    payload['forecast_report']=prediction
    # Complementary consumer data has its own period and validation state.
    consumer=load_consumer(data/'consumer_confidence.json')
    payload['consumer']=consumer
    if consumer.get('history'):
        shutil.copyfile(data/'consumer_confidence.json',out/'consumer_confidence.json')
    elif (out/'consumer_confidence.json').exists():
        (out/'consumer_confidence.json').unlink()
    assistant_data=build_assistant_data(payload, out/'assistant_data.json')
    brief=build_report(assistant_data,report,prediction,out,consumer=consumer)
    print(f'Executive report generated: {brief["period"]} | {len(brief["alerts"])} screening alerts')
    config=json.loads((ROOT/'dashboard'/'assistant_config.json').read_text(encoding='utf-8-sig'))
    endpoint=config.get('endpoint','').strip().rstrip('/')
    if endpoint and not re.fullmatch(r'https://[a-z0-9-]+\.[a-z0-9-]+\.workers\.dev', endpoint):
        raise ValueError('Assistant endpoint must be an HTTPS workers.dev URL')
    payload['assistant_endpoint']=endpoint
    for name in ['index.html','style.css','app.js','assistant.js']:
        shutil.copyfile(ROOT/'dashboard'/name,out/name)
    (out/'data.js').write_text('window.MARKET_DATA='+json.dumps(payload,ensure_ascii=False,allow_nan=False)+';\n',encoding='utf-8')
    html=(out/'index.html').read_text(encoding='utf-8')
    for asset in ['style.css','app.js','assistant.js','data.js','market_kpis.csv','category_signals.csv','seasonality.csv','forecasts.csv','model_performance.csv','forecast_backtest.csv']:
        digest=hashlib.sha256((out/asset).read_bytes()).hexdigest()[:16]
        html=html.replace(f'"{asset}"',f'"{asset}?v={digest}"')
    (out/'index.html').write_text(html,encoding='utf-8')
    print(f'Dashboard built: {snapshot["period"]} | {len(payload["market_kpis"])} observations | {out}')

if __name__=='__main__': build()
