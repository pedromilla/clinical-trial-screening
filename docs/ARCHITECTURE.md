# Arquitectura — ISEC

## Principio
Cuatro pasos separados que nunca se mezclan: **extraer** (qué dice el texto) → **interpretar**
(negación, temporalidad, aplicabilidad) → **evaluar criterio** (estado contra el umbral del YAML) →
**decidir** (motor determinista). Ningún modelo generativo participa; ninguna regla vive en la UI.

## Flujo

```
data/input/notas_clinicas.csv
   │ 1 ingesta + 2 esquema (pydantic)                      io.py
   ▼
nota original (solo en memoria)
   │ 3 detección PII + 4 redacción                         privacy.py
   ▼
texto protegido ([NOMBRE], [TELEFONO], [CORREO], [RUT])
   │ 5 normalización con offsets + segmentación            text.py
   │ 6 extracción de entidades y valores                   extractors.py
   │ 7 negación · 8 temporalidad (intervalos de fecha)     text.py, temporal.py
   ▼
CriterionResult × 7 (estado, valor, unidad, cita, motivo, banderas)
   │ 9 evidencia + 10 validación de cita (literal en original, sin PII)   evidence.py
   ▼
   │ 11 estados finales (cita inválida → sin_informacion)
   │ 12 motor de decisión + prioridad de revisión          engine.py
   ▼
Assessment (resultado, E11, pendientes, prioridad)
   │ 13 aviso ≤ 60 palabras (solo PAC-###)                 notices.py
   │ 14 registro de auditoría (SQLite, sin texto)          audit.py
   ▼
data/output/*.json  ──►  app/ (Streamlit, solo lectura + acciones del médico)
```

## Módulos (`src/isec/`)

| Módulo | Responsabilidad | No hace |
|---|---|---|
| `config.py` | Carga y valida `config/protocols/EST-01.yaml` | Lógica clínica |
| `io.py` | Lee CSV, valida esquema, calcula hashes | Interpretar texto |
| `privacy.py` | Detecta/redacta PII; escáner de fugas | Extracción clínica |
| `text.py` | Normaliza (minúsculas, sin tildes, mismo largo → offsets intactos), segmenta, negación | Decidir estados |
| `temporal.py` | Fechas «mes de año», «año», «hace N» → intervalos | Umbrales |
| `extractors.py` | Un extractor por criterio → `CriterionResult` | Resultado final |
| `evidence.py` | Valida citas (literal + sin PII); degrada a `sin_informacion` si falla | Extraer |
| `engine.py` | Resultado (`posible_candidato` / `no_candidato` / `revisar`) y prioridad | NLP, archivos |
| `notices.py` | Aviso ≤ 60 palabras con conteo y prueba | Contactar pacientes |
| `audit.py` | SQLite append-only: fecha, nota, resultado, estado del aviso, acción (incluida la objeción a un `no_candidato`) | Guardar texto |
| `baseline.py` | Regla simple de palabras clave (comparación) | Usarse en producción |
| `evaluation.py` | Métricas, matrices, por criterio, Wilson, errores | Cambiar predicciones |
| `pipeline.py` / `__main__.py` | Orquesta el lote y escribe salidas + manifiesto | Lógica propia |

## Modelo de salida (por criterio)

```json
{"criterion_id": "INC_HBA1C", "criterion_type": "inclusion", "status": "cumple",
 "extracted_value": "8,4", "normalized_value": 8.4, "unit": "%",
 "evidence": "Exámenes recientes: HbA1c 8,4 %, colesterol LDL 90 mg/dL.",
 "evidence_start": 112, "evidence_end": 170, "evidence_valid": true,
 "source_note_id": "NOTA-001", "reason": "HbA1c 8.4 % dentro de 7.5–10.0 %", "flags": []}
```

## Reglas del motor (`engine.py`, parámetros en YAML)

1. `no_candidato` si alguna inclusión es `no_cumple` o alguna exclusión es `cumple`, **con cita
   válida y sin bandera de contradicción**.
2. Si no, `revisar` si algún criterio es `sin_informacion`.
3. Si no, `posible_candidato` (inclusiones `cumple`; exclusiones `no_cumple` o `no_aplica`).
4. Error de procesamiento en una nota → `revisar` con motivo `processing_error`.

Prioridad de revisión (flujo de trabajo, no clínica): `alta` = 1 criterio pendiente sin
contradicción; `media` = 2 pendientes o una contradicción; `baja` = 3 o más.

## Separación protocolo / motor
`config/protocols/EST-01.yaml` contiene id, versión, fecha de referencia, umbrales, ventanas,
léxico y mapeo de etiquetas. Un protocolo nuevo con criterios del mismo tipo (rango numérico,
antigüedad de diagnóstico, uso de fármaco, condición actual, participación reciente) es un YAML
nuevo; un tipo de criterio nuevo requiere un extractor nuevo con sus pruebas.

## Persistencia y trazabilidad
- `data/output/assessments.json`, `notices.json`, `evaluation.json`, `privacy_report.json`,
  `run_manifest.json` (run_id, hora UTC, commit git, hash del protocolo y de las entradas).
- `data/runtime/audit.db` (SQLite): eventos de aviso y acciones del médico. Esquema versionado con `PRAGMA user_version`;
  la v1 agrega el evento `objected` y migra un archivo anterior en una transacción que copia filas e ids sin cambios.
- `logs/isec.log`: solo IDs, estados y conteos; filtro de logging que redacta patrones de PII.
- Minimización (DEC-018): ni el texto original ni el protegido se escriben a disco; `assessments.json` guarda
  solo citas validadas, valores extraídos y estados. La app no lee `data/input/`.
- Demo pública (DEC-025): `scripts/export_demo.py` copia a `demo/` las salidas protegidas que lee la app. Antes de
  escribir verifica todo: 0 fugas, informe de pytest más reciente que la ejecución, 0 fallas, errores u omitidas,
  CA1–CA7 ejecutadas y ningún patrón de dato personal, texto de nota, host ni ruta local en lo que publica (DEC-026). Sin `data/output/`, la app usa esa instantánea y un registro de
  decisiones temporal.

## Tecnologías
Python 3.11, pandas, pydantic 2, PyYAML, scikit-learn (solo métricas), Streamlit, Plotly, pytest.
App (DEC-027): `app/Home.py` solo navega; `app/views/` tiene «Mis pacientes» (inicio del médico), la guía rápida
y las 3 del «Panel del estudio»; `app/theme.py` concentra la paleta claro/oscuro, la barra superior y los gráficos comunes, en
espejo de `.streamlit/config.toml` (una prueba unitaria los compara). La tipografía se sirve desde
`app/static/fonts/` con `server.enableStaticServing`.
Sin GPU, sin servicios pagados, sin llamadas de red.
