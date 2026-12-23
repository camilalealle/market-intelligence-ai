import numpy as np,pandas as pd,warnings,time
from statsmodels.tsa.holtwinters import ExponentialSmoothing
from statsmodels.tsa.statespace.sarimax import SARIMAX
from src.forecast import predict
warnings.filterwarnings('ignore')
y=pd.read_csv('data/processed/market_indices.csv').query("series_id=='T01' and index_type=='real'").sort_values('date').index_value.to_numpy(); n=len(y)
for model in ['seasonal_naive','seasonal_drift','log_seasonal_regression','holt_winters','sarima']:
 t=time.monotonic(); e=[]; failed=0
 for o in range(n-48,n-5,6):
  try:
   if model=='holt_winters': p=np.exp(ExponentialSmoothing(np.log(y[:o]),trend='add',damped_trend=True,seasonal='add',seasonal_periods=12).fit().forecast(6))
   elif model=='sarima':
    f=SARIMAX(np.log(y[:o]),order=(0,1,1),seasonal_order=(0,1,1,12)).fit(disp=False,maxiter=80)
    if not f.mle_retvals['converged']: raise ValueError('nonconvergence')
    p=np.exp(f.forecast(6))
   else:p=predict(y[:o],model)
   e.extend(y[o:o+6]-p)
  except Exception: failed+=1
 print(model,len(e),np.mean(np.abs(e)),failed,round(time.monotonic()-t,2),flush=True)
