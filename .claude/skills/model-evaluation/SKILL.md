---
name: model-evaluation
description: Evaluación conservadora de un clasificador de elegibilidad de 3 clases contra un baseline - métrica principal de seguridad (candidatos no descartados), matriz de confusión, precisión/recall/F1 por clase, macro-F1, carga de revisión, cobertura automática, exactitud por criterio, validez de citas, intervalos de Wilson, análisis de errores y verificación de CA1-CA7. Usar al construir src/isec/evaluation.py, docs/VALIDATION_REPORT.md o al interpretar resultados; no para auditar datos crudos (data-audit).
---
# model-evaluation

## Diseño
- Conjunto dev = notas sin etiqueta (construir reglas). Test = 30 etiquetadas (solo medir).
- Congelar v1 con commit antes de medir; registrar hash del commit en `data/output/run_manifest.json`.
- Cualquier cambio posterior = v2 post hoc, reportado aparte y rotulado como no independiente.
- Prohibido: IDs o etiquetas dentro de la predicción; ajustar umbrales mirando el test.

## Métricas y por qué
- **Principal — descartes erróneos de candidatos** (candidato real → `no_candidato`) y
  **recall de no descarte** = candidatos reales no descartados / candidatos reales. Es el error
  irreversible: el médico nunca ve al candidato.
- **Recall estricto de candidatos** (predicho `posible_candidato`): mide utilidad, no seguridad.
- **Carga de revisión** (% `revisar`) y **cobertura automática** (1 − carga): contrapeso para que
  «todo a revisar» no parezca seguro y útil a la vez.
- Accuracy, precisión/recall/F1 por clase y macro-F1: comparabilidad con baseline.
- Por criterio: acuerdo de estado con la etiqueta y matriz por criterio.
- Validez de citas: % literales y sin PII (debe ser 100 % por construcción; se verifica igual).
- Con n = 30, reportar conteos crudos e intervalos de Wilson 95 %; no generalizar.

## Análisis de errores
- Para cada error: nota, criterio, esperado vs predicho, causa raíz (extracción, negación,
  temporalidad, regla, etiqueta discutible), riesgo y acción propuesta.
- Casos adversariales sintéticos se reportan en sección separada; nunca suman al conjunto real.
