import json
import tempfile
import unittest
from pathlib import Path
import numpy as np
from src.forecast_engine import BASE, FILES, RollingPolicy, empirical_ranks, fit_forecast, cached_report, sha

class EngineTests(unittest.TestCase):
    def test_empirical_ranks(self):
        errors=np.broadcast_to(np.arange(1.,32.)[:,None],(31,6))
        q80,q95=empirical_ranks(errors)
        np.testing.assert_equal(q80,np.full(6,26.))
        np.testing.assert_equal(q95,np.full(6,31.))

    def test_no_future_leakage(self):
        def mock_fit(y,model):
            if model==BASE: return y[-12:-6].copy()
            if model=='seasonal_drift': return y[-12:-6]+4
            return y[-12:-6]+6
        y=100+np.arange(166.)/2+np.tile(np.arange(12.),14)[:166]
        changed=y.copy();changed[140:]*=9
        a,b=RollingPolicy(y,mock_fit),RollingPolicy(changed,mock_fit)
        try:
            np.testing.assert_allclose(a.policy(140)[0],b.policy(140)[0])
            self.assertEqual(a.policy(140)[1],b.policy(140)[1])
            for x,z in zip(a.bands(140),b.bands(140)):
                np.testing.assert_allclose(x,z)
        finally:
            a.clear();b.clear()

    def test_conservative_model_and_fallback(self):
        y=100+np.arange(120.)
        def fit(a,model):
            baseline=a[-12:-6]
            if model==BASE: return baseline.copy()
            if model=='seasonal_drift': return baseline+3
            if len(a)==120: raise ValueError('mock failure')
            return baseline+12
        model=RollingPolicy(y,fit)
        try:
            out,chosen,used,_=model.policy(120)
            self.assertEqual(chosen,'holt_winters')
            self.assertEqual(used,BASE)
            np.testing.assert_equal(out,y[-12:-6])
            self.assertEqual(model.failures,1)
        finally: model.clear()

    def test_holt_winters(self):
        y=100*np.exp(np.arange(84)*.002+np.tile(np.linspace(-.1,.1,12),7))
        p=fit_forecast(y,'holt_winters')
        self.assertEqual(p.shape,(6,))
        self.assertTrue(np.isfinite(p).all() and (p>0).all())

    def test_cache_integrity(self):
        with tempfile.TemporaryDirectory() as root:
            dest=Path(root)
            for f in FILES:(dest/f).write_text(f)
            sig={'source_sha256':'123'}
            r={**sig,'artifact_sha256':{f:sha(dest/f) for f in FILES}}
            (dest/'forecast_report.json').write_text(json.dumps(r))
            self.assertEqual(cached_report(dest,sig),r)
            (dest/FILES[0]).write_text('changed')
            self.assertIsNone(cached_report(dest,sig))
