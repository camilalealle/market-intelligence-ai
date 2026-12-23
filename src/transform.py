import pandas as pd
import numpy as np
import re
from io import BytesIO
MONTHS={m:i for i,m in enumerate('enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre'.split(),1)}
TOTALS=['Total comercio minorista sin otros vehículos','Total comercio minorista sin vehículos','Total comercio minorista sin otros vehículos y sin combustibles','Total comercio minorista sin combustibles ni vehículos']
LABELS = {'nominal': {'C01': '1. Alimentos (víveres en general) y bebidas no alcohólicas', 'C02': '2. Bebidas alcohólicas, cigarros, cigarrillos y productos del tabaco', 'C03': '3. Prendas de vestir y textiles', 'C04': '4. Calzado, artículos de cuero y sucedáneos del cuero', 'C05': '5. Productos farmacéuticos y medicinales', 'C06': '6. Productos de aseo personal, cosméticos y perfumería', 'C07': '7. Electrodomésticos, muebles para el hogar', 'C08': '8. Artículos y utensilios de uso doméstico', 'C09': '9. Productos para el aseo del hogar', 'C10': '10. Equipo de informática y telecomunicaciones para uso personal o doméstico', 'C11': '11. Libros, papelería, periódicos, revistas y útiles escolares', 'C12': '12. Artículos de ferretería, vidrios y pinturas', 'C13': '13. Otras mercancías para uso personal o doméstico, no especificadas anteriormente', 'C14': '14. Repuestos, partes, accesorios y lubricantes para vehículos', 'C15': '15. Combustibles para vehículos automotores', 'C16': '16. Vehículos automotores y motocicletas', 'T01': 'Total comercio minorista sin otros vehículos', 'T02': 'Total comercio minorista sin vehículos', 'T03': 'Total comercio minorista sin otros vehículos y sin combustibles', 'T04': 'Total comercio minorista sin combustibles ni vehículos'}, 'real': {'C01': '1. Alimentos (víveres en general) y bebidas no alcohólicas', 'C02': '2. Bebidas alcohólicas, cigarros, cigarrillos y productos del tabaco', 'C03': '3. Prendas de vestir y textiles', 'C04': '4. Calzado, artículos de cuero y sucedáneos del cuero', 'C05': '5. Productos farmacéuticos y medicinales', 'C06': '6. Productos de aseo personal, cosméticos y perfumería', 'C07': '7. Electrodomésticos, muebles para el hogar', 'C08': '8. Artículos y utensilios de uso doméstico', 'C09': '9. Productos para el aseo del hogar', 'C10': '10. Equipo de informática y telecomunicaciones para uso personal o doméstico', 'C11': '11. Libros, papelería, periódicos, revistas y útiles escolares', 'C12': '12. Artículos de ferretería, vidrios y pinturas', 'C13': '13. Otras mercancías para uso personal o doméstico, no especificadas anteriormente', 'C14': '14. Repuestos, partes, accesorios y lubricantes para vehículos', 'C15': '15. Combustibles para vehículos automotores', 'C16': '16. Vehículos automotores y motocicletas principalmente de uso de los hogares*', 'T01': 'Total comercio minorista sin otros vehículos', 'T02': 'Total comercio minorista sin vehículos', 'T03': 'Total comercio minorista sin otros vehículos y sin combustibles', 'T04': 'Total comercio minorista sin combustibles ni vehículos'}}

def transform(data,period):
    frames=[]
    for sheet,kind in [('1.1','nominal'),('1.2','real')]:
        raw=pd.read_excel(BytesIO(data),sheet_name=sheet,header=None,engine='openpyxl')
        h=next(i for i,row in raw.iterrows() if {'Año','Mes'}<=set(row.dropna().astype(str).str.strip()))
        df=raw.iloc[h+1:].copy(); df.columns=raw.iloc[h].astype(str).str.strip()
        df=df.loc[:,df.columns.notna() & ~df.columns.isin(['','nan','NaN','None'])].copy()
        if df.columns.duplicated().any(): raise ValueError('Encabezados duplicados')
        df['Mes']=df['Mes'].astype(str).str.strip().str.lower(); df=df[df.Mes.isin(MONTHS)].copy()
        df['Año']=pd.to_numeric(df['Año'],errors='coerce').ffill()
        df['date']=pd.to_datetime({'year':df['Año'],'month':df.Mes.map(MONTHS),'day':1})
        expected=pd.date_range('2013-01-01',period+'-01',freq='MS')
        if not pd.DatetimeIndex(df.date.sort_values()).equals(expected): raise ValueError('Fechas incompletas o duplicadas')
        cols=[c for c in df if c not in ['Año','Mes','date']]; ids={}
        for c in cols:
            if c in TOTALS: sid=f'T{TOTALS.index(c)+1:02d}'
            else:
                m=re.match(r'^(\d+)\.\s',c)
                if not m: raise ValueError(f'Columna inesperada: {c}')
                sid=f'C{int(m[1]):02d}'
            if LABELS[kind].get(sid)!=c: raise ValueError(f'Etiqueta modificada: {c}')
            ids[c]=sid
        if len(ids)!=20 or set(ids.values())!={f'T{i:02d}' for i in range(1,5)}|{f'C{i:02d}' for i in range(1,17)}: raise ValueError('Catálogo inesperado')
        vals=df[cols].apply(pd.to_numeric,errors='coerce')
        if not np.isfinite(vals.to_numpy()).all() or (vals<=0).any().any(): raise ValueError('Índices inválidos')
        vals['date']=df.date; long=vals.melt(id_vars='date',var_name='source_label',value_name='index_value'); long['series_id']=long.source_label.map(ids); long['index_type']=kind
        frames.append(long)
    out=pd.concat(frames,ignore_index=True)
    if out.duplicated(['date','series_id','index_type']).any(): raise ValueError('Clave duplicada')
    return out.sort_values(['date','series_id','index_type'])
