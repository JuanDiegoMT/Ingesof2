"""
AgroDecide — Incremento 02: Text Preprocessing
===============================================
Normalización conservadora de texto extraído por pdftotext.

Principios:
  - Preserva acentos, nombres científicos, números, unidades y símbolos.
  - Preserva párrafos (doble salto de línea) y estructura de tablas en la medida posible.
  - No traduce, resume, elimina stopwords ni aplica stemming.
  - No elimina encabezados, guiones ni pies de página mediante reglas agresivas.
  - Registra cada transformación aplicada en el campo `cleaning_applied`.
  - Unicode NFC como normalización canónica.
  - No modifica el texto fuente almacenado en pages.jsonl.
"""

import re
import unicodedata
from typing import NamedTuple


# ---------------------------------------------------------------------------
# Resultado de preprocesamiento
# ---------------------------------------------------------------------------

class PreprocessResult(NamedTuple):
    text: str                    # Texto normalizado
    cleaning_applied: list[str]  # Lista de transformaciones aplicadas


# ---------------------------------------------------------------------------
# Normalización NFC
# ---------------------------------------------------------------------------

def _normalize_nfc(text: str) -> tuple[str, bool]:
    """Aplica normalización Unicode NFC. Devuelve (texto, cambiado)."""
    nfc = unicodedata.normalize("NFC", text)
    return nfc, nfc != text


# ---------------------------------------------------------------------------
# Normalización de espacios en blanco
# ---------------------------------------------------------------------------

# Caracteres que pdftotext usa para relleno visual de columnas
_MULTI_SPACE_RE = re.compile(r'[^\S\n]{2,}')
# Salto de línea único → espacio (dentro de párrafo)
# Dos o más saltos consecutivos → doble salto (separador de párrafo)
_MULTI_NEWLINE_RE = re.compile(r'\n{3,}')
# Guiones de partición de palabra al final de línea: palabra- \n palabra → palabrapalabra
_HYPHEN_BREAK_RE = re.compile(r'(\w)-\n(\w)')
# Form feed que pdftotext inserta entre páginas (ya separadas antes de llegar aquí)
_FORM_FEED_RE = re.compile(r'\x0c')


def _normalize_whitespace(text: str) -> tuple[str, list[str]]:
    """
    Limpia espacios excesivos preservando estructura de párrafos.
    Devuelve (texto, lista_de_transformaciones).
    """
    applied = []

    # Eliminar form feeds residuales
    if _FORM_FEED_RE.search(text):
        text = _FORM_FEED_RE.sub('', text)
        applied.append('form_feed_removed')

    # Colapsar múltiples espacios/tabs en uno (no newlines)
    before = text
    text = _MULTI_SPACE_RE.sub(' ', text)
    if text != before:
        applied.append('multi_space_collapsed')

    # Reducir 3+ saltos de línea a 2 (preserva separación de párrafos)
    before = text
    text = _MULTI_NEWLINE_RE.sub('\n\n', text)
    if text != before:
        applied.append('excess_newlines_reduced')

    # Reunir palabras partidas con guión al final de línea
    before = text
    text = _HYPHEN_BREAK_RE.sub(r'\1\2', text)
    if text != before:
        applied.append('hyphen_line_break_joined')

    return text, applied


# ---------------------------------------------------------------------------
# Limpieza de artefactos de PDF
# ---------------------------------------------------------------------------

# Caracteres de control excepto \n y \t
_CONTROL_CHARS_RE = re.compile(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]')
# Reemplazos de codificación conocidos de pdftotext
_LIGATURE_MAP = {
    '\ufb00': 'ff', '\ufb01': 'fi', '\ufb02': 'fl',
    '\ufb03': 'ffi', '\ufb04': 'ffl', '\ufb05': 'st',
    '\u00ad': '',   # soft hyphen
}


def _clean_pdf_artifacts(text: str) -> tuple[str, list[str]]:
    """Elimina artefactos de codificación de PDF; preserva contenido."""
    applied = []

    # Sustituir ligaduras tipográficas por secuencias ASCII equivalentes
    before = text
    for lig, repl in _LIGATURE_MAP.items():
        if lig in text:
            text = text.replace(lig, repl)
    if text != before:
        applied.append('ligatures_expanded')

    # Eliminar caracteres de control (no newlines ni tabs)
    before = text
    text = _CONTROL_CHARS_RE.sub('', text)
    if text != before:
        applied.append('control_chars_removed')

    return text, applied


# ---------------------------------------------------------------------------
# Función principal de preprocesamiento
# ---------------------------------------------------------------------------

def preprocess(text: str) -> PreprocessResult:
    """
    Aplica preprocesamiento conservador al texto de una página.

    Transformaciones en orden:
      1. Normalización Unicode NFC
      2. Limpieza de artefactos de PDF (ligaduras, caracteres de control)
      3. Normalización de espacios en blanco

    El texto resultante conserva:
      - Tildes y caracteres especiales del español
      - Nombres científicos en latín
      - Números, unidades, fórmulas y porcentajes
      - Estructura de párrafos (doble newline)
      - Tablas (espacios de alineación reducidos pero no eliminados)
    """
    if not text:
        return PreprocessResult(text='', cleaning_applied=[])

    cleaning_applied: list[str] = []

    # 1. NFC
    text, changed = _normalize_nfc(text)
    if changed:
        cleaning_applied.append('unicode_nfc')

    # 2. Artefactos PDF
    text, pdf_ops = _clean_pdf_artifacts(text)
    cleaning_applied.extend(pdf_ops)

    # 3. Espacios en blanco
    text, ws_ops = _normalize_whitespace(text)
    cleaning_applied.extend(ws_ops)

    # Strip leading/trailing whitespace del texto completo
    stripped = text.strip()
    if stripped != text:
        cleaning_applied.append('leading_trailing_stripped')
        text = stripped

    return PreprocessResult(text=text, cleaning_applied=cleaning_applied)
