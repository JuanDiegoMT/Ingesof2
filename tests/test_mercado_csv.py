"""Unit tests for CSV-backed SIPSA market data."""
import csv
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from agrodecide.mercado_csv import MercadoCSV

class MercadoCSVTests(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/"prices.csv"
        with self.path.open("w",encoding="utf-8",newline="") as stream:
            writer=csv.DictWriter(stream,fieldnames=["inicio_semana","fin_semana","precio_medio_cop_kg","pagina_pdf","fuente"])
            writer.writeheader()
            writer.writerows([
                {"inicio_semana":"2026-01-03","fin_semana":"2026-01-09","precio_medio_cop_kg":"3000","pagina_pdf":"5","fuente":"https://example.test/1.pdf"},
                {"inicio_semana":"2026-01-10","fin_semana":"2026-01-16","precio_medio_cop_kg":"3500","pagina_pdf":"6","fuente":"https://example.test/2.pdf"}])
        self.service=MercadoCSV(self.path)

    def test_product_metadata(self):
        product=self.service.productos()[0]
        self.assertEqual(product["product_name"],"Tomate chonto")
        self.assertEqual(product["records"],2)
        self.assertEqual(product["unit"],"COP/kg")

    def test_prices_are_sorted_and_normalized(self):
        result=self.service.consultar()
        self.assertEqual(result["count"],2)
        self.assertEqual(result["items"][0]["average_price_cop_kg"],3000)
        self.assertEqual(result["items"][1]["market_name"],"Bazurto, Barranquilla")

    def test_date_filter_and_limit(self):
        result=self.service.consultar(start_date="2026-01-10",limit=1)
        self.assertEqual(result["count"],1)
        self.assertEqual(result["items"][0]["start_date"],"2026-01-10")

    def test_unknown_product_returns_empty_collection(self):
        self.assertEqual(self.service.consultar(product="yuca")["items"],[])

    def test_rejects_invalid_date_range(self):
        with self.assertRaises(ValueError): self.service.consultar(start_date="2026-02-01",end_date="2026-01-01")

    def test_rejects_invalid_limit(self):
        with self.assertRaises(ValueError): self.service.consultar(limit=0)

    def test_rejects_malformed_csv_row(self):
        with self.path.open("a",encoding="utf-8") as stream:
            stream.write("not-a-date,2026-01-20,100,2,https://example.test/bad.pdf\n")
        with self.assertRaises(RuntimeError): self.service.consultar()

if __name__=="__main__": unittest.main()
