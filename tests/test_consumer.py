import copy
import json
import tempfile
import unittest
from pathlib import Path
from src.consumer import discover, issue, validate_rows, refresh, load
from dashboard.executive_report import consumer_reading

BASE="https://www.fedesarrollo.org.co"
PDF="https://repository.fedesarrollo.org.co/server/api/core/bitstreams/58e2e4f1-7a06-4a61-909b-a4522cf5a3ac/content"
def sample():
    return {"schema":1,"status":"validated","period":"2002-01","source":BASE+"/publicaciones/encuesta-de-opinion-del-consumidor-resultados-enero-de-2002",
            "annex":PDF,"observations":3,"history":[{"period":"2001-11","icc":-17.7,"iec":-12.3,"ice":-25.9},
                     {"period":"2001-12","icc":-9.8,"iec":-0.2,"ice":-24.3},
                     {"period":"2002-01","icc":-3.3,"iec":3.5,"ice":-13.6}]}
class ConsumerTests(unittest.TestCase):
    def test_discover_uses_period_not_order(self):
        html='''<a href="/publicaciones/encuesta-de-opinion-del-consumidor-resultados-octubre-de-2026">Oct</a>
        <a href="https://evil.invalid/publicaciones/encuesta-de-opinion-del-consumidor-resultados-diciembre-de-2026">Invalid</a>
        <a href="/publicaciones/encuesta-de-opinion-del-consumidor-resultados-noviembre-de-2026">Nov</a>'''
        period,url=discover(html)
        self.assertEqual(period,"2026-11")
        self.assertIn("noviembre",url)
        with self.assertRaises(ValueError): discover("<html></html>")
    def test_issue_and_ambiguity(self):
        html=f'<p>En noviembre de 2026, el Índice de Confianza del Consumidor (ICC) registró un balance de -1,7%.</p><a href="{PDF}">EOC Noviembre 2026 Histórico</a>'
        self.assertEqual(issue("2026-11",BASE,html),(PDF,-1.7))
        with self.assertRaises(ValueError):issue("2026-10",BASE,html)
        with self.assertRaises(ValueError):issue("2026-11",BASE,html.replace("Histórico","Infografía"))
    def test_quality(self):
        s=sample();validate_rows(s["history"],s["period"])
        for change in ("missing","duplicate","wrong_balance","out_of_bounds"):
            rows=copy.deepcopy(s["history"])
            if change=="missing":rows.pop(1)
            if change=="duplicate":rows[1]["period"]=rows[0]["period"]
            if change=="wrong_balance":rows[1]["icc"]=20
            if change=="out_of_bounds":rows[1]["ice"]=101
            with self.subTest(change=change),self.assertRaises(ValueError):validate_rows(rows,s["period"])
    def test_retention_and_regression(self):
        def failed():raise OSError("synthetic failure")
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"consumer.json"
            self.assertEqual(refresh(p,failed)["status"],"unavailable")
            current=sample()
            self.assertEqual(refresh(p,lambda:current)["status"],"validated")
            self.assertEqual(refresh(p,failed)["status"],"retained")
            self.assertEqual(load(p)["history"],current["history"])
            old=copy.deepcopy(current);old["period"]="2001-12";old["history"].pop();old["observations"]=2
            self.assertEqual(refresh(p,lambda:old)["period"],"2002-01")
            self.assertEqual(refresh(p,lambda:current)["status"],"validated")
    def test_reading_distinct_periods_and_failure(self):
        c=sample();f={"period":"2001-12","consumer":c}
        self.assertIn("Ene 2002",consumer_reading(f))
        self.assertIn("Dic 2001",consumer_reading(f))
        self.assertIn("mes del comercio",consumer_reading(f))
        c["status"]="retained"
        self.assertIn("Actualización no verificada",consumer_reading(f))
        self.assertIn("Refresh not verified",consumer_reading(f,True))
        f["consumer"]={"status":"unavailable"}
        self.assertIn("temporalmente no disponible",consumer_reading(f))

if __name__=="__main__":unittest.main()
