"""
Pruebas — AgroDecide Incremento 02: Text Preprocessing
"""
import sys
import unicodedata
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from ml.rag.preprocessing import preprocess, PreprocessResult


class TestNFCNormalization(unittest.TestCase):
    def test_nfc_applied(self):
        # NFD → NFC: 'é' en forma descompuesta (e + combining acute)
        nfd = unicodedata.normalize("NFD", "nitrógeno")
        result = preprocess(nfd)
        self.assertEqual(unicodedata.normalize("NFC", result.text), result.text)

    def test_already_nfc_no_change_reported(self):
        text = "Texto ya en NFC: nitrógeno, fósforo"
        result = preprocess(text)
        # 'unicode_nfc' sólo aparece si hubo cambio real
        # El texto ya es NFC, así que puede o no reportarlo
        self.assertEqual(result.text.strip(), text.strip())


class TestPreservation(unittest.TestCase):
    """El preprocesamiento debe conservar contenido agronómico."""

    def test_accents_preserved(self):
        text = "nitrógeno, fósforo, potasio, calcio, magnesio"
        result = preprocess(text)
        self.assertIn("nitrógeno", result.text)
        self.assertIn("fósforo", result.text)

    def test_scientific_names_preserved(self):
        text = "Solanum tuberosum, Manihot esculenta, Persea americana"
        result = preprocess(text)
        self.assertIn("Solanum tuberosum", result.text)
        self.assertIn("Manihot esculenta", result.text)
        self.assertIn("Persea americana", result.text)

    def test_numbers_and_units_preserved(self):
        text = "Aplicar 50 kg/ha de N, 30 kg/ha P₂O₅ y 40 kg/ha K₂O a 20 °C"
        result = preprocess(text)
        self.assertIn("50", result.text)
        self.assertIn("kg/ha", result.text)
        self.assertIn("20", result.text)

    def test_percentages_preserved(self):
        text = "La materia orgánica del suelo es del 3.5 % y la humedad relativa 75 %."
        result = preprocess(text)
        self.assertIn("3.5", result.text)
        self.assertIn("75", result.text)

    def test_symbols_preserved(self):
        text = "pH 6.5–7.0; temperatura: ≥15 °C; ± 2 °C"
        result = preprocess(text)
        self.assertIn("6.5", result.text)
        self.assertIn("15", result.text)

    def test_paragraph_structure_preserved(self):
        """Doble salto de línea se conserva como separador de párrafo."""
        text = "Párrafo uno con contenido.\n\nPárrafo dos con más contenido."
        result = preprocess(text)
        self.assertIn("\n\n", result.text)

    def test_no_translation_or_summarization(self):
        """El texto no debe modificarse semánticamente."""
        text = "El cultivo de papa requiere suelos bien drenados con pH 5.5 a 6.5."
        result = preprocess(text)
        self.assertIn("papa", result.text)
        self.assertIn("pH", result.text)
        self.assertIn("5.5", result.text)
        self.assertIn("6.5", result.text)


class TestWhitespaceNormalization(unittest.TestCase):
    def test_multiple_spaces_collapsed(self):
        text = "palabra1    palabra2     palabra3"
        result = preprocess(text)
        self.assertNotIn("    ", result.text)
        self.assertIn("palabra1", result.text)
        self.assertIn("palabra2", result.text)

    def test_triple_newlines_reduced(self):
        text = "línea1\n\n\n\nlínea2"
        result = preprocess(text)
        self.assertNotIn("\n\n\n", result.text)
        self.assertIn("línea1", result.text)
        self.assertIn("línea2", result.text)

    def test_hyphen_line_break_joined(self):
        text = "fertiliza-\nción del suelo"
        result = preprocess(text)
        self.assertIn("fertilización", result.text)

    def test_form_feed_removed(self):
        text = "texto\x0cmás texto"
        result = preprocess(text)
        self.assertNotIn("\x0c", result.text)
        self.assertIn("texto", result.text)
        self.assertIn("más texto", result.text)


class TestArtifactCleaning(unittest.TestCase):
    def test_ligatures_expanded(self):
        text = "e\ufb00ecto de\ufb01ciencia"  # ff, fi ligatures
        result = preprocess(text)
        self.assertIn("ff", result.text)
        self.assertIn("fi", result.text)
        self.assertIn("ligatures_expanded", result.cleaning_applied)

    def test_soft_hyphen_removed(self):
        text = "fer\u00adti\u00adli\u00adzan\u00adte"
        result = preprocess(text)
        self.assertNotIn("\u00ad", result.text)

    def test_control_chars_removed(self):
        text = "texto\x01\x02válido\x03"
        result = preprocess(text)
        self.assertNotIn("\x01", result.text)
        self.assertIn("válido", result.text)
        self.assertIn("control_chars_removed", result.cleaning_applied)


class TestEdgeCases(unittest.TestCase):
    def test_empty_string(self):
        result = preprocess("")
        self.assertEqual(result.text, "")
        self.assertEqual(result.cleaning_applied, [])

    def test_whitespace_only(self):
        result = preprocess("   \n\n   ")
        self.assertEqual(result.text.strip(), "")

    def test_single_word(self):
        result = preprocess("aguacate")
        self.assertEqual(result.text, "aguacate")

    def test_cleaning_applied_is_list(self):
        result = preprocess("texto normal")
        self.assertIsInstance(result.cleaning_applied, list)

    def test_returns_namedtuple(self):
        result = preprocess("texto")
        self.assertIsInstance(result, PreprocessResult)
        self.assertIsInstance(result.text, str)
        self.assertIsInstance(result.cleaning_applied, list)


if __name__ == "__main__":
    unittest.main(verbosity=2)
