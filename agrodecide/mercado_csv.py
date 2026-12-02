"""Read-only market price catalogue backed by the versioned SIPSA CSV dataset."""
import csv
from datetime import date
from pathlib import Path

DEFAULT_DATASET = Path(__file__).resolve().parents[1] / "ml" / "sipsa_tomate_chonto_bazurto_2026.csv"
PRODUCT_NAME = "Tomate chonto"
MARKET_NAME = "Bazurto, Barranquilla"
REQUIRED_COLUMNS = {"inicio_semana", "fin_semana", "precio_medio_cop_kg", "pagina_pdf", "fuente"}

class MercadoCSV:
    """Serve validated weekly market prices from the repository CSV."""
    def __init__(self, dataset_path=None):
        self.dataset_path = Path(dataset_path) if dataset_path else DEFAULT_DATASET

    def _rows(self):
        if not self.dataset_path.is_file():
            raise RuntimeError(f"No se encontró el dataset SIPSA: {self.dataset_path}")
        with self.dataset_path.open("r", encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream)
            if not reader.fieldnames or not REQUIRED_COLUMNS.issubset(reader.fieldnames):
                raise RuntimeError("El CSV SIPSA no contiene las columnas requeridas.")
            result = []
            for line_number, row in enumerate(reader, start=2):
                try:
                    start, end = date.fromisoformat(row["inicio_semana"]), date.fromisoformat(row["fin_semana"])
                    price, page = int(row["precio_medio_cop_kg"]), int(row["pagina_pdf"])
                    if end < start or price <= 0 or page < 1: raise ValueError
                except (TypeError, ValueError):
                    raise RuntimeError(f"Fila SIPSA inválida: {line_number}.") from None
                result.append({"product_name":PRODUCT_NAME,"market_name":MARKET_NAME,
                    "start_date":start.isoformat(),"end_date":end.isoformat(),
                    "average_price_cop_kg":price,"source_pdf_page":page,"source_url":row["fuente"]})
        return sorted(result,key=lambda item:item["start_date"])

    def productos(self):
        return [{"product_name":PRODUCT_NAME,"market_name":MARKET_NAME,"unit":"COP/kg",
                 "records":len(self._rows()),"source":"DANE - SIPSA semanal"}]

    def consultar(self, product=None, start_date=None, end_date=None, limit=100):
        if not isinstance(limit,int) or not 1 <= limit <= 500:
            raise ValueError("limit debe estar entre 1 y 500.")
        if product and product.strip().casefold() not in {PRODUCT_NAME.casefold(),"tomate","tomate chonto"}:
            return {"items":[],"count":0,"product_name":product,"market_name":MARKET_NAME,"unit":"COP/kg"}
        try:
            start=date.fromisoformat(start_date) if start_date else None
            end=date.fromisoformat(end_date) if end_date else None
        except ValueError:
            raise ValueError("Las fechas from y to deben usar YYYY-MM-DD.") from None
        if start and end and start>end: raise ValueError("from no puede ser posterior a to.")
        rows=self._rows()
        if start: rows=[r for r in rows if date.fromisoformat(r["end_date"])>=start]
        if end: rows=[r for r in rows if date.fromisoformat(r["start_date"])<=end]
        rows=rows[-limit:]
        return {"items":rows,"count":len(rows),"product_name":PRODUCT_NAME,
            "market_name":MARKET_NAME,"unit":"COP/kg","source":"DANE - SIPSA semanal",
            "dataset":self.dataset_path.name}
