import unittest
import numpy as np
import pandas as pd
from src.analytics import calculate, signals, seasonality
from src.transform import LABELS

class AnalyticsTest(unittest.TestCase):
    def setUp(self):
        self.data=pd.DataFrame([dict(date=d,series_id=s,index_type=k,source_label=l,index_value=100*1.01**i) for k,labels in LABELS.items() for s,l in labels.items() for i,d in enumerate(pd.date_range('2013-01-01',periods=84,freq='MS'))])
    def test_growth(self):
        k=calculate(self.data); last=k[k.date.eq(k.date.max())]
        for col in ['yoy_pct','ytd_pct','rolling12_pct','trend3_pct']:
            np.testing.assert_allclose(last[col],100*(1.01**12-1))
        np.testing.assert_allclose(last.acceleration_pp,0,atol=1e-10)
        s=signals(k); self.assertTrue(s[s.series_id.eq('C16')].implicit_price_pct.isna().all())
        self.assertEqual(len(seasonality(k)),240)
    def test_duplicate(self):
        with self.assertRaises(ValueError): calculate(pd.concat([self.data,self.data.iloc[:1]]))
    def test_missing(self):
        with self.assertRaises(ValueError): calculate(self.data.iloc[1:])
if __name__=='__main__': unittest.main()
