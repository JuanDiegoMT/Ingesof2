# AgroDecide RAG — Incremento 01 & 02: Ingestion, Preprocessing & Chunking

## Propósito

Pipeline RAG para el corpus agrícola de AgroDecide:
- **Incremento 01:** descubre PDFs, verifica SHA-256, extrae texto por página (Poppler), genera `pages.jsonl`.
- **Incremento 02:** preprocesa texto (NFC, ligaduras, espacios), genera chunks con ventana deslizante de tokens usando el tokenizer real de `intfloat/multilingual-e5-small`, produce `chunks.jsonl`.

---

## Estructura de directorios

```
ml/rag/
├── config.yaml                        # Configuración del modelo RAG
├── ingestion.py                       # Pipeline ingesta (CLI)
├── preprocessing.py                   # Preprocesamiento conservador (Incremento 02)
├── chunking.py                        # Chunking con tokenizer (Incremento 02)
├── requirements-rag.txt               # Dependencias RAG (transformers, tokenizers)
├── __init__.py
├── README.md
├── data/
│   ├── raw/                           # PDFs originales (excluidos de git)
│   │   ├── aguacate/   (5 PDF)
│   │   ├── general/    (2 PDF)
│   │   ├── papa/       (5 PDF)
│   │   └── yuca/       (3 PDF)
│   ├── metadata/
│   │   ├── checksums.sha256                       # Baseline de integridad (versionado)
│   │   ├── document_manifest.json                 # Manifiesto oficial 15 docs (versionado)
│   │   ├── document_manifest_reconciled.json      # Sincronizado con última pipeline
│   │   ├── catalogo_mvp.csv                       # Catálogo (versionado)
│   │   ├── ingestion_report.json                  # Reporte última ingesta (no versionado)
│   │   ├── ingestion_report_v1_pre_cierre.json    # Histórico de auditoría
│   │   └── chunking_report.json                   # Reporte último chunking (no versionado)
│   ├── processed/                     # JSONL páginas (excluido de git)
│   │   └── pages.jsonl
│   └── chunks/                        # JSONL chunks (excluido de git)
│       └── chunks.jsonl
└── tests/
    ├── __init__.py
    ├── test_ingestion.py              # 38 pruebas (Incremento 01)
    ├── test_preprocessing.py          # 21 pruebas (Incremento 02)
    └── test_chunking.py               # 41 pruebas (Incremento 02)
```

---

## Dependencias

### Incremento 01
- Python 3.11+ (probado en 3.15.2 con sistema y 3.13.18 con venv)
- `pdfinfo` y `pdftotext` (Poppler v26.08.0)
- Sólo biblioteca estándar Python

### Incremento 02
Instalar en el venv del proyecto:
```bash
.venv/bin/pip install -r ml/rag/requirements-rag.txt
```

Versiones probadas:
- `transformers` 4.57.6
- `tokenizers` 0.22.2
- `PyYAML` 6.0.4

**No se descargan pesos del modelo** — sólo config + vocab del tokenizer
(`XLMRobertaTokenizerFast`, vocab_size=250002, max_length=512).
Caché en `~/.cache/huggingface/hub/`.

Verificar disponibilidad:
```bash
which pdfinfo pdftotext
.venv/bin/python -c "from transformers import AutoTokenizer; AutoTokenizer.from_pretrained('intfloat/multilingual-e5-small')"
```

---

## Uso de la CLI

### Incremento 01 — Ingesta

```bash
# Desde la raíz del repositorio

# Verificar hashes sin escribir nada:
python -m ml.rag.ingestion --dry-run

# Extracción completa:
python -m ml.rag.ingestion

# Con rutas personalizadas:
python -m ml.rag.ingestion \
    --raw-dir ml/rag/data/raw \
    --processed-dir ml/rag/data/processed \
    --metadata-dir ml/rag/data/metadata \
    --repo-root .
```

### Incremento 02 — Chunking

```bash
# Usar el venv del proyecto (tiene transformers):
.venv/bin/python -m ml.rag.chunking --dry-run

# Ejecución completa:
.venv/bin/python -m ml.rag.chunking

# Con rutas personalizadas:
.venv/bin/python -m ml.rag.chunking \
    --pages-file ml/rag/data/processed/pages.jsonl \
    --chunks-dir ml/rag/data/chunks \
    --metadata-dir ml/rag/data/metadata \
    --manifest ml/rag/data/metadata/document_manifest.json \
    --config ml/rag/config.yaml
```

### Códigos de salida (ambas CLIs)

| Código | Significado |
|--------|-------------|
| 0 | Éxito completo sin advertencias |
| 1 | Error fatal |
| 2 | Completado con advertencias recuperables |
| 3 | Dry-run completado (no se escribió nada) |

---

## Artefactos generados

### `ml/rag/data/processed/pages.jsonl`

Un registro JSON por página, UTF-8. Campos:

| Campo | Tipo | Descripción |
|-------|------|-------------|
| `document_id` | string | ID trazable al manifiesto |
| `document_sha256` | string | Hash del PDF fuente |
| `crop` | string | Cultivo (`papa`, `yuca`, `aguacate`, `general`) |
| `relative_path` | string | Ruta relativa a la raíz del repo (sin rutas absolutas) |
| `page_number` | int | Número físico de página (1-based) |
| `page_count` | int | Total de páginas del documento |
| `text` | string | Texto extraído; conserva unicode y tildes |
| `character_count` | int | Longitud de `text` |
| `extraction_status` | string | `ok` / `empty` / `sparse` / `error` |
| `extraction_method` | string | `pdftotext-poppler` |

### `ml/rag/data/metadata/document_manifest_reconciled.json`

Manifiesto actualizado con valores observados (sha256, page_count, file_size_bytes,
hash_status, local_status). **No reemplaza automáticamente el original.**

Para promoverlo:
```bash
cp ml/rag/data/metadata/document_manifest_reconciled.json \
   ml/rag/data/metadata/document_manifest.json
```

### `ml/rag/data/metadata/ingestion_report.json`

Reporte JSON con:
- `summary`: conteos globales
- `page_quality`: páginas vacías, escasas, candidatos OCR, errores
- `per_document`: hash, páginas y estado por documento
- `warnings`: lista de advertencias recuperables

---

## Resultados de la ejecución real (Incremento 01 — corpus definitivo)

**Corpus cerrado en cierre del Incremento 01.**
**Comando:**
```bash
python -m ml.rag.ingestion
```

| Métrica | Valor |
|---------|-------|
| PDFs procesados | **15 / 15** |
| Páginas totales observadas | **2444** — coincide con referencia ✓ |
| Hashes ok / cambiados / nuevos | 15 / 0 / 0 ✓ |
| Duplicados por contenido | 0 ✓ |
| Documentos no en disco | **0** ✓ |
| Páginas en JSONL | 2444 |
| Páginas con texto OK | 2353 (96.3 %) |
| Páginas vacías (`chunking_exclude=True`) | 70 (2.9 %) |
| Páginas escasas (`chunking_exclude=False`) | 21 (0.9 %) — conservadas para evaluación |
| Candidatos OCR | 21 |
| Errores de extracción | 0 |
| IDs temporales `NEW-*` en JSONL | 0 ✓ |

**Distribución por cultivo:**

| Cultivo | Páginas |
|---------|---------|
| papa | 740 |
| aguacate | 690 |
| general | 578 |
| yuca | 436 |

**IDs definitivos del corpus (15 documentos):**

| ID | Filename |
|----|----------|
| AGR-PAPA-001 | papa_criolla_manual_cultivo_unal_2024.pdf |
| AGR-PAPA-002 | papa_manejo_fitosanitario_ica.pdf |
| AGR-PAPA-004 | papa_gestion_riesgo_agroclimatico_agrosavia.pdf |
| AGR-PAPA-005 | papa_parda_pastusa_modelo_productivo_agrosavia.pdf |
| AGR-PAPA-006 | papa_perla_negra_modelo_productivo_agrosavia.pdf |
| AGR-YUCA-001 | yuca_manual_cultivo_consumo_fresco_agrosavia_2024.pdf |
| AGR-YUCA-002 | yuca_produccion_semilla_agrosavia_2022.pdf |
| AGR-YUCA-004 | yuca_modelo_productivo_variedades_industriales_agrosavia.pdf |
| AGR-AGUACATE-001 | aguacate_hass_modelo_productivo_agrosavia_2024.pdf |
| AGR-AGUACATE-002 | aguacate_hass_manejo_fitosanitario_ica.pdf |
| AGR-AGUACATE-003 | aguacate_hass_fertilizacion_agrosavia_2017.pdf |
| AGR-AGUACATE-004 | aguacate_hass_fertilizacion_riego_cauca_agrosavia.pdf |
| AGR-AGUACATE-005 | aguacate_hass_suelos_aptos_agrosavia.pdf |
| AGR-GENERAL-001 | general_gestion_sostenible_suelos_fao_colombia.pdf |
| AGR-GENERAL-002 | general_evapotranspiracion_riego_fao_2025.pdf |

**Advertencias tipográficas no fatales:**
51 warnings `Syntax Warning: Invalid Font Weight` de pdftotext en 5 documentos.
El texto de esas páginas se extrae correctamente; las advertencias indican fuentes
con metadatos malformados en los PDF originales. Los PDF no se modifican.

---

## Resultados del Incremento 02 — Chunking (corpus definitivo)

**Comando:**
```bash
.venv/bin/python -m ml.rag.chunking
```

| Métrica | Valor |
|---------|-------|
| Tokenizer | XLMRobertaTokenizerFast — `intfloat/multilingual-e5-small` |
| Vocab size | 250 002 |
| Parámetros | chunk_size=384, overlap=64, stride=320 |
| Páginas elegibles (input) | 2374 |
| Páginas procesadas | 2374 / 2374 ✓ |
| Páginas excluidas (chunking_exclude=True) | 70 |
| Páginas sin output | 0 |
| **Chunks generados** | **4 459** |
| Chunks vacíos | 0 ✓ |
| IDs duplicados | 0 ✓ |
| Chunks sobre presupuesto (>512 tokens con prefijo) | 0 ✓ |
| token_count máx (sin prefijo) | 385 ¹ |
| Tokens totales | 1 136 987 |
| Media de tokens por chunk | 255.0 |
| Mínimo de tokens | 1 ² |
| Contenido repetido (grupos) | 5 ³ |
| Idempotencia SHA-256 (2 ejecuciones) | ✓ |

¹ 71 chunks con 385 tokens (1 sobre chunk_size=384) por artefacto de decodificación
round-trip (`encode→decode→encode` no siempre es biyectivo). Todos quedan ≤ 389 con
prefijo, dentro del límite de 512.

² Chunks de 1–5 tokens son páginas escasas o residuos de stride en páginas cortas
(ej. portadas con una sola palabra tras normalización). Están correctamente incluidos
sin exclusión automática.

³ Páginas de portada idénticas en documentos distintos (legítimo por construcción).

**Distribución por cultivo:**

| Cultivo | Chunks |
|---------|--------|
| general | 1425 |
| aguacate | 1179 |
| papa | 1166 |
| yuca | 689 |

**Distribución por documento:**

| ID | Chunks |
|----|--------|
| AGR-GENERAL-002 | 937 |
| AGR-PAPA-005 | 303 |
| AGR-PAPA-006 | 253 |
| AGR-AGUACATE-004 | 253 |
| AGR-YUCA-004 | 262 |
| AGR-GENERAL-001 | 488 |
| (otros 9 documentos) | ~1962 |

---

## Pruebas automatizadas

```bash
# Incremento 01 (38 tests)
python -m unittest ml.rag.tests.test_ingestion -v

# Incremento 02 (62 tests: 21 preprocessing + 41 chunking)
.venv/bin/python -m unittest ml.rag.tests.test_preprocessing ml.rag.tests.test_chunking -v

# Suite completa (100 tests)
.venv/bin/python -m unittest ml.rag.tests.test_ingestion ml.rag.tests.test_preprocessing ml.rag.tests.test_chunking -v
```

**Resultado total: 100/100 OK** (4 tests de integración real omitidos en runs sin corpus).

Cobertura por caso (Incremento 02):
- Normalización NFC, preservación de tildes, nombres científicos, números, unidades
- Ligaduras tipográficas, caracteres de control, form feeds, guiones de partición
- Estructura de párrafos conservada
- `token_count_with_prefix ≤ 512` para chunk_size=384
- encode→decode cobertura de texto
- Chunks vacíos: 0; IDs duplicados: 0; sin IDs fantasma
- Idempotencia SHA-256 del corpus real
- Páginas excluidas no generan chunks; páginas escasas sí generan chunks
- Trazabilidad (page_start, page_end, document_sha256, relative_path)
- Aislamiento entre documentos
- Metadatos del manifiesto propagados (title, license, source_url)
- Dry-run sin escritura

---

Cobertura por caso (Incremento 01):
- SHA-256 (hash conocido, archivo vacío, determinismo)
- Carga de checksums baseline
- Descubrimiento de PDFs (crop inferido, rutas relativas)
- Verificación de hashes (ok, cambiado, nuevo, ausente en disco, duplicado)
- Clasificación de páginas (error, vacía, escasa, ok, advertencia no fatal)
- Reconciliación de manifiesto (preserva IDs, actualiza campos observados, marca ausentes, crea entradas nuevas sin metadata inventada)
- Pipeline completo con mocks (dry-run sin escritura, JSONL generado, idempotencia, páginas vacías con `chunking_exclude=True`, páginas escasas conservadas, error extractor → exit 2, trazabilidad de IDs, sin IDs fantasma, reporte, manifiesto reconciliado)
- Integración real con `pdfinfo`

---

## Decisiones de diseño

### Incremento 01 — Ingesta

**Poppler sobre PyMuPDF / pdfplumber:** Poppler ya estaba instalado en el sistema;
evitar dependencias globales nuevas fue un requerimiento explícito del incremento.

**Un proceso pdftotext por página:** Permite capturar stderr y código de salida
por página de forma independiente; el costo en tiempo (~60 s para 2444 páginas)
es aceptable para este incremento.

**Publicación atómica:** El JSONL se escribe en un archivo temporal y se mueve
(rename) al destino final sólo si la extracción completa no tuvo errores fatales.
Esto evita publicar resultados parciales como exitosos.

**Manifiesto reconciliado separado:** El manifiesto original no se sobrescribe
automáticamente; el reconciliado se genera en paralelo y requiere promoción
manual. Los IDs y metadatos editoriales se preservan siempre que el filename
coincida.

**Umbral de páginas escasas:** 50 caracteres tras strip. Las páginas por debajo
de este umbral se marcan `sparse` y se consideran candidatas a OCR, pero la
extracción no se interrumpe ni se ejecuta OCR automáticamente.

### Incremento 02 — Preprocesamiento y Chunking

**Preprocesamiento conservador:** NFC, ligaduras, control chars y espacios excesivos.
Sin eliminación de stopwords, stemming, ni reglas agresivas de headers/footers.
Cada transformación se registra en `cleaning_applied`.

**Tokenizer real sobre conteo de caracteres:** garantiza que cada chunk cabe dentro
del presupuesto real del modelo (512 tokens con prefijo `passage:` y tokens especiales).
El tokenizer se carga solo con config + vocab (sin pesos del modelo, sin PyTorch).

**Estrategia página-a-página:** cada página es una ventana independiente. Decisión
simple y reproducible para la primera versión. Limitación documentada: párrafos que
cruzan páginas pueden estar incompletos.

**Prefijo `passage:` no incluido en el texto almacenado:** se aplica solo al preparar
la entrada del embedding (Incremento 03). El campo `token_count_with_prefix` verifica
que cabe en el modelo.

**Contenido repetido ≠ ID duplicado:** dos chunks de documentos distintos con texto
idéntico (portadas, encabezados) tienen `chunk_id` únicos y `content_hash` iguales.
Son legítimos y se reportan separadamente.

**Artefacto encode→decode:** `encode(decode(ids))` puede producir 1 token más que el
original por subword splitting. 71 chunks tienen `token_count=385` (1 sobre chunk_size);
todos cumplen ≤ 512 con prefijo. No representa pérdida de contenido.

---

## Limitaciones y pendientes

- 70 páginas vacías (`chunking_exclude=True`) no generan chunks. 21 páginas escasas
  (`chunking_exclude=False`) generan chunks y están conservadas para evaluación OCR.
- Chunking opera página a página: párrafos que cruzan páginas pueden estar incompletos.
  Una futura versión podría concatenar páginas consecutivas con solapamiento.
- `text_extractable` en el manifiesto usa heurística de proporción; no reemplaza auditoría editorial.
- El corpus cubre 4 cultivos: papa, yuca, aguacate y general. No hay documentos de tomate.
- No se generaron embeddings ni se integró pgvector (fuera del alcance de los Incrementos 01-02).

## Auditoría histórica

El reporte de la ejecución previa al cierre se conserva en:
```
ml/rag/data/metadata/ingestion_report_v1_pre_cierre.json
```
