import argparse, hashlib, json, os, tempfile
from pathlib import Path
from src.extract import extract
from src.transform import transform
from src.analytics import calculate, signals, seasonality, write_outputs
from src.validate import validate

def main():
    p=argparse.ArgumentParser(); p.add_argument('--local',action='store_true'); p.add_argument('--period'); args=p.parse_args()
    raw=Path('data/raw'); raw.mkdir(parents=True,exist_ok=True)
    if args.local:
        if not args.period: p.error('--local requiere --period AAAA-MM')
        period=args.period; files={f.name:f.read_bytes() for f in raw.glob('*.xlsx') if 'SeriesIndiceEmpalmados' in f.name or 'ComercioMinorista' in f.name}
    else: period,files=extract()
    series=[v for k,v in files.items() if 'seriesindiceempalmados' in k.lower()]
    if len(series)!=1: raise ValueError('Se requiere un histórico único')
    out=transform(series[0],period)
    dest=Path('data/processed'); dest.mkdir(parents=True,exist_ok=True)
    official=[v for k,v in files.items() if 'comerciominorista' in k.lower()]
    if len(official)!=1: raise ValueError('Se requiere un anexo minorista único')
    kpis=calculate(out); sig=signals(kpis); seasonal=seasonality(kpis)
    report=validate(kpis,official[0])
    with tempfile.TemporaryDirectory(dir=dest) as staging:
        stage=Path(staging)
        write_outputs(kpis,sig,seasonal,report,stage)
        out.to_csv(stage/'market_indices.csv',index=False)
        for file in sorted(stage.iterdir()): os.replace(file,dest/file.name)
    print(json.dumps({'official_checks':report['checks'],'max_error_pp':report['max_absolute_error_pp']},indent=2))
    target=dest/'market_indices.csv'
    if not args.local:
        for name,data in files.items(): (raw/name).write_bytes(data)
    print(json.dumps({'period':period,'rows':len(out),'series':out.series_id.nunique(),'sha256':hashlib.sha256(series[0]).hexdigest(),'output':str(target)},indent=2))
if __name__=='__main__': main()
