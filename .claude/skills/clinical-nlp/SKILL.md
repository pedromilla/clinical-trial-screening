---
name: clinical-nlp
description: Extracción de información clínica desde notas en español - normalización, segmentación con offsets, entidades del protocolo, valores numéricos con unidad, negación, temporalidad (actual, histórico, fechas imprecisas), contradicciones y citas literales verificables. Usar al crear o modificar extractores en src/isec/extractors.py, el vocabulario del YAML del protocolo o al revisar errores por criterio; no para PII (privacy-by-design) ni para métricas (model-evaluation).
---
# clinical-nlp

## Principios
- Extraer → interpretar → evaluar criterio → decidir: cuatro pasos separados.
- Cada extractor devuelve estado, valor crudo, valor normalizado, unidad, cita, motivo y banderas.
- Toda cita es la oración (o cláusula) del texto protegido que respalda el estado, copiada por
  offsets, y se valida como subcadena literal del original.

## Normalización
- Comparar en minúsculas y sin tildes, pero citar siempre el texto original por offsets.
- Decimales con coma o punto (`8,4` = `8.4`). Unidades: `%`, `mL/min`, `años`, `UI`.
- Abreviaturas: DM2, DM tipo 2, HbA1c, Hb glicosilada/glicada, VFG/TFG/eGFR, ERC.

## Negación y temporalidad
- Disparadores previos en la misma cláusula: no, sin, niega, descarta, ausencia de.
- Disparadores posteriores: negativo, (-), descartado.
- Histórico: suspendió, previo, anteriormente, antecedente de, terminó, hace N (con fecha).
- Actual: actualmente, en uso, cursa, en tratamiento con, lista de medicamentos vigente.
- Fechas: mes+año o año → intervalo [inicio, fin]; comparar ambos extremos con el umbral.
- Falsos amigos: «resistencia a la insulina» no es uso de insulina; «estudio» de imagen o de
  laboratorio no es estudio clínico; «test de embarazo negativo» descarta embarazo.

## Ambigüedad
- Dos evidencias del mismo criterio con estados distintos → `sin_informacion` + `contradiction`.
- Valor sin unidad fuera de rango plausible o unidad distinta a la del protocolo → `sin_informacion`.
- Nunca inferir un valor que no está escrito.
