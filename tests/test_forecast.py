import unittest
import numpy as np
from src.forecast import predict, errors, MODELS

class ForecastTests(unittest.TestCase):
    def test_seasonal(self):
        y=np.tile(np.arange(1.,13.),10)
        for m in MODELS: np.testing.assert_allclose(predict(y,m),np.arange(1.,7.),rtol=1e-8)
    def test_origin(self):
        y=np.arange(1.,121.)
        e=errors(y,'seasonal_naive',96,120)
        self.assertEqual(e.shape,(19,6))
        np.testing.assert_allclose(e,12)
    def test_invalid(self):
        with self.assertRaises(ValueError): predict(np.zeros(60),'seasonal_naive')
