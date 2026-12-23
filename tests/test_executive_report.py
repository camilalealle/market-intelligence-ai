"""Synthetic regression tests; run before the dashboard is built."""
import copy
import json
import tempfile
import unittest
from pathlib import Path
from dashboard.executive_report import CATEGORIES, alert_reading, build_report, content, derive_brief, render_html

def fixture():
    period="2026-10"
    series={}
    for i,sid in enumerate(["T01",*CATEGORIES]):
        yoy=8.0 if sid=="T01" else i-7.0
        latest={"index_value":123.0,"yoy_pct":yoy,"nominal_yoy_pct":yoy+2,
                "ytd_pct":4.0,"rolling12_pct":3.0,"trend3_pct":yoy,
                "acceleration_pp":-5.0 if sid=="C01" else 1.0,
                "signal":"deepening_contraction" if sid=="C01" else "stable_momentum",
                "anomaly":sid=="C16"}
        history=[{"period":"2026-09","real_yoy":yoy-1},{"period":period,"real_yoy":yoy}]
        forecasts=[{"period":f"{y}-{m:02d}","forecast":120+i,"yoy_pct":3.0,
                    "yoy_lower95_pct":-1.0,"yoy_upper95_pct":7.0}
                   for y,m in [(2026,11),(2026,12),(2027,1),(2027,2),(2027,3),(2027,4)]]
        series[sid]={"source_label":sid,"latest":latest,"history":history,"forecast":forecasts}
    return {"schema":1,"period":period,"series":series}, {"status":"passed","period":period,"checks":96,"excluded_series":["C01"]}, {"period":period,"series":[{"series_id":"T01","mae":5.0,"baseline_mae":6.0,"n":48,"coverage95":0.95}]}

class ExecutiveReportTests(unittest.TestCase):
    def test_derive_and_priorities(self):
        f=derive_brief(*fixture())
        self.assertEqual(len(f["ranked"]),16)
        self.assertEqual(f["positive"],9)
        self.assertEqual(f["negative"],6)
        self.assertEqual(f["flat"],1)
        self.assertEqual(f["ranked"][0]["series_id"],"C16")
        self.assertEqual(f["ranked"][-1]["series_id"],"C01")
        self.assertEqual(f["alerts"][0]["series_id"],"C16")
        self.assertEqual(f["alerts"][0]["priority"],"review")
        self.assertEqual(f["alerts"][1]["series_id"],"C01")
        self.assertEqual(f["forecast_mixed"],6)
        self.assertEqual(f["forecast_positive"],6)
        self.assertEqual(f["market"]["change_yoy_pp"],1)

    def test_unsupported_period_and_bounds_fail(self):
        d,v,p=fixture();v["period"]="2026-09"
        with self.assertRaises(ValueError):derive_brief(d,v,p)
        d,v,p=fixture();d["series"]["T01"]["forecast"][0]["yoy_upper95_pct"]=0
        with self.assertRaises(ValueError):derive_brief(d,v,p)
        d,v,p=fixture();d["series"]["C01"]["history"][-1]["real_yoy"]=100
        with self.assertRaises(ValueError):derive_brief(d,v,p)

    def test_bilingual_output_and_deterministic_alert_feed(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);build_report(*fixture(),p)
            es=(p/"report.html").read_text(encoding="utf-8");en=(p/"report-en.html").read_text(encoding="utf-8")
            self.assertIn("El comercio real crece 8,0%",es)
            self.assertIn("Real retail grows 8.0%",en)
            self.assertIn("6 de 6 meses",es);self.assertIn("6 of 6 months",en)
            self.assertIn("report-en.html",es);self.assertIn("window.print()",es)
            feed=json.loads((p/"market_alerts.json").read_text(encoding="utf-8"))
            self.assertEqual(feed["count"],len(feed["alerts"]))
            old=(p/"market_alerts.json").read_bytes()
            build_report(*fixture(),p)
            self.assertEqual(old,(p/"market_alerts.json").read_bytes())
            self.assertIn("Informe ejecutivo · 2026-10",(p/"executive_summary.md").read_text(encoding="utf-8"))

    def test_clear_reading_and_growth_lists(self):
        d,v,p=fixture()
        c02=d["series"]["C02"]
        c02["latest"].update(yoy_pct=1.5,trend3_pct=-2.6,acceleration_pp=-10.4,signal="deepening_contraction")
        c02["history"][-1]["real_yoy"]=1.5
        c02["history"][-2]["real_yoy"]=-3.1
        f=derive_brief(d,v,p)
        alert=next(a for a in f["alerts"] if a["series_id"]=="C02")
        self.assertIn("Volvió a crecer",alert_reading(alert))
        self.assertIn("aún negativo",alert_reading(alert))
        self.assertIn("Growth returned",alert_reading(alert,True))
        self.assertTrue(all(r["yoy_pct"]>0 for r in content(f)["growing"]))
        self.assertTrue(all(r["yoy_pct"]<0 for r in content(f)["falling"]))
        self.assertNotIn("Contracción intensificada",render_html(f))
        self.assertIn("Promedio 3 meses",render_html(f))

    def test_no_alerts_and_flat_market(self):
        d,v,p=fixture()
        for series in d["series"].values():
            r=series["latest"];r["yoy_pct"]=0;r["signal"]="stable_momentum";r["anomaly"]=False
            series["history"][-1]["real_yoy"]=0
        f=derive_brief(d,v,p)
        self.assertEqual(len(f["alerts"]),0)
        self.assertEqual(f["flat"],16)
        self.assertIn("Ninguna categoría activa",render_html(f))
        self.assertIn("no registra cambio interanual",render_html(f))

if __name__=="__main__":
    unittest.main()
