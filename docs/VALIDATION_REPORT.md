# Informe de validación — ISEC sobre EST-01

Fecha: 2026-12-16 · Fuentes: `reports/metrics_v1.json` (v1 congelado, commit `c6bb0ad`),
`reports/metrics_v1.1.json` (v1.1, commit `e4b0842`), `reports/ood_probes_v1*.json`, `pytest`.
Todas las cifras salen de código ejecutado. Ninguna nota se reproduce aquí.

## 1. Metodología

| Elemento | Decisión |
|---|---|
| Conjunto de desarrollo | 30 notas **sin** etiqueta. Las reglas y el léxico se construyeron solo con ellas y con `criterios_EST-01.md`. |
| Conjunto de evaluación | 30 notas etiquetadas (10 candidatos, 14 no candidatos, 6 revisar). No se leyeron a nivel de frase antes de congelar v1. |
| Congelamiento | Según el procedimiento declarado, v1 se commiteó (`c6bb0ad`) antes de la primera evaluación. Evidencia verificable: `metrics_v1.json` registra `git_commit = c6bb0ad`, su corrida es posterior al commit, y la re-ejecución desde ese commit en un worktree aislado reproduce las mismas métricas. No hay prueba independiente de que no se evaluara antes del commit; desde v1.1 el manifiesto marca `+dirty` si `src/` o `config/` tienen cambios sin commit. |
| Cambios posteriores | v1.1 (`e4b0842`) incorpora hallazgos de revisores y sondas. Sus métricas sobre las 30 etiquetadas son **post hoc**, no una validación independiente. |
| Leakage | La prueba `test_prediction_code_has_no_label_or_note_specific_logic` verifica que los módulos de predicción no leen etiquetas ni mencionan IDs de nota. |
| Baseline | Regla de palabras clave (`baseline.py`): una exclusión clave no negada en la misma oración → `no_candidato`; si menciona DM2 y HbA1c → `posible_candidato`; si no → `revisar`. Sin números ni fechas. Corre sobre el mismo texto protegido. |
| Incertidumbre | Con n = 30 se reportan conteos y Wilson 95 %. No se generaliza. |

Numeración de criterios de aceptación: este informe usa la del enunciado oficial y `ejemplos_aceptacion.json`
(CA2 = citas literales, CA3 = datos personales; DEC-024). Los snapshots `reports/metrics_v1*.json` se generaron con
la numeración anterior (CA2 y CA3 intercambiados) y no se modifican porque son evidencia histórica.

## 2. Métrica principal y por qué

El error irreversible es **descartar a un candidato**: si el sistema dice `no_candidato`, el médico
nunca recibe el aviso. Por eso la métrica principal es:

- **Descartes erróneos de candidatos** (candidato etiquetado → `no_candidato`) y
- **Recall de no descarte** = candidatos no descartados / candidatos.

Contrapeso obligatorio: **tasa de revisión** (y su complemento, cobertura automática). Un sistema que
mande todo a revisar tendría recall de no descarte 100 % y sería inútil; la tasa de revisión lo delata.
Accuracy, F1 por clase y macro-F1 se informan para comparar con el baseline, no como sustituto del
análisis de errores.

## 3. Resultados comparativos (30 notas etiquetadas)

| Métrica | Asistente v1 (congelado) | Asistente v1.1 (post hoc) | Regla de palabras clave |
|---|---:|---:|---:|
| **Candidatos descartados por error** | **0 / 10** | **0 / 10** | **5 / 10** |
| Recall de no descarte (IC 95 % Wilson) | 1,00 (0,72–1,00) | 1,00 (0,72–1,00) | 0,50 (0,24–0,76) |
| Recall estricto de candidatos | 1,00 (0,72–1,00) | 1,00 (0,72–1,00) | 0,50 (0,24–0,76) |
| Descartes injustificados (cualquier clase → no_candidato) | 0 | 0 | 5 |
| Tasa de revisión | 0,20 | 0,20 | 0,07 |
| Cobertura automática | 0,80 | 0,80 | 0,93 |
| Accuracy (IC 95 %) | 1,00 (0,89–1,00) | 1,00 (0,89–1,00) | 0,43 (0,27–0,61) |
| Macro-F1 | 1,00 | 1,00 | 0,39 |

F1 por clase de la regla: posible candidato 0,385 · revisar 0,25 · no candidato 0,538.
El asistente obtiene 1,00 en las tres clases.

Matrices de confusión (filas = etiqueta, columnas = predicción; orden candidato, revisar, no candidato):

| | Asistente | Regla |
|---|---|---|
| Etiqueta candidato | 10 · 0 · 0 | 5 · 0 · **5** |
| Etiqueta revisar | 0 · 6 · 0 | 5 · 1 · 0 |
| Etiqueta no candidato | 0 · 0 · 14 | 6 · 1 · 7 |

La cobertura más alta de la regla no es una ventaja: la logra declarando candidatos a 11 notas que no
lo son (5 que debían revisarse y 6 que debían descartarse).

**Sensibilidad del baseline (hallazgo de la Revisión 3, re-verificado con código):** si a la misma regla se le
agrega negación **posterior** («negativo», «descartado», «niega» o «ausente» hasta 60 caracteres después de la
palabra clave), los descartes erróneos bajan de 5 a 2 y la exactitud sube de 13/30 a 14/30. Los 2 descartes
restantes son estudios terminados fuera de la ventana de 6 meses, un caso de temporalidad. La brecha en
descartes es, por tanto, de 0 frente a 2 contra un baseline mejorado. La brecha en exactitud (30/30 frente a
14/30) se mantiene, porque la regla no distingue la falta de un dato y no lee números ni fechas. El baseline
oficial sigue siendo el de DEC-012; esta variante se informa solo como análisis de sensibilidad.

## 4. Resultados por criterio (asistente vs etiqueta, n = 30)

| Criterio | Acuerdo | Comentario |
|---|---:|---|
| Edad | 30/30 | 3 fuera de rango detectados |
| Antigüedad del diagnóstico | 30/30 | incluye 1 sin fecha → `sin_informacion` y fechas < 1 año |
| HbA1c | 30/30 | incluye CA4 (falta HbA1c → `sin_informacion`) |
| Embarazo | 30/30 | 22 `no_aplica` por sexo o edad > 50 |
| Insuficiencia renal (VFG) | 30/30 | 2 VFG < 30 |
| Uso de insulina | 30/30 | incluye CA5 (insulina en lista de medicamentos) |
| Otro estudio | 30/30 | participación actual y estudio terminado fuera de la ventana |

Citas: 410 de 410 citas de texto (60 notas) son subcadenas literales del original y no contienen datos personales.
Por construcción, una cita que no pase la validación degrada el criterio a `sin_informacion`.

## 5. Errores observados

### 5.1 Asistente en las 30 etiquetadas
Ninguna discrepancia, ni en resultado ni en criterio. **Esto no valida el sistema**: las notas de
evaluación comparten las plantillas de las de desarrollo (30 plantillas de oración en dev). Para
encontrar errores reales se usaron sondas y revisiones independientes (§6).

### 5.2 Regla de palabras clave (17 errores de 30)

| Tipo | n | Causa raíz | Ejemplo de patrón |
|---|---:|---|---|
| Falso descarte de candidato | 3 | Negación **posterior** al término | «Test de embarazo negativo» |
| Falso descarte de candidato | 2 | Sin temporalidad: estudio terminado fuera de la ventana de 6 meses | «Participó en un estudio que terminó en enero de 2025» |
| No candidato aceptado como candidato | 6 | No lee números ni fechas | HbA1c fuera de rango (2), VFG < 30 (2), edad fuera de rango (1), DM2 diagnosticada hace < 1 año (1) |
| No candidato enviado a revisar | 1 | Sin la palabra clave «tipo 2» no reconoce el diagnóstico | |
| Revisar aceptado como candidato | 5 | No distingue ausencia de dato: falta información de estudio, embarazo, insulina, diagnóstico o VFG | |

## 6. Casos adversariales y sondas (sintéticos, separados del paquete)

### 6.1 Casos adversariales (`tests/fixtures/adversarial_cases.yaml`)
82 casos escritos según el protocolo: incertidumbre (B01–B21), negación, temporalidad, terceros y
contradicciones (C01–C32), datos personales en distintas posiciones (P01–P09) y regresiones de las
revisiones independientes (R01–R20). **82/82 pasan en v1.1**, más 82 verificaciones de citas literales
y una prueba global de que ningún caso «revisar» termina en `no_candidato`.

### 6.2 Sondas fuera de vocabulario (`tests/fixtures/ood_probes.yaml`)
16 redacciones realistas escritas **antes** de ejecutarlas y nunca usadas para construir v1.

| | v1 | v1.1 |
|---|---:|---:|
| Correctas | 9/16 | 11/16 |
| Fallas peligrosas (exclusión omitida → `posible_candidato`, o fuga de datos personales) | 2 (O01, O14) | **0** |
| Fallas seguras (terminan en `revisar` o con un resultado correcto por otro criterio) | 5 | 5 |

Fallas que siguen en v1.1, todas hacia el lado seguro:
- O01 «insulinoterapia» → `revisar` (antes `posible_candidato`).
- O03 «Pcte. masculino, 58 años» → edad sin información.
- O04 «glicada» sola → HbA1c sin información.
- O06 «cursando 9 semanas» → embarazo sin información (el resultado es correcto por edad).
- O07 «ensayos» sin «clínicos» → estudio sin información.

Las sondas informaron cambios de v1.1 (O01, O12, O14), así que su resultado v1.1 **ya no es ciego**.

### 6.3 Revisiones independientes que encontraron errores del asistente
Ver `docs/REVIEW_LOG.md`: la Revisión 2 encontró 14 fallas con frases sintéticas, 6 de ellas de severidad alta
(p. ej., «HbA1c 11,2 % (ene), 8,4 % (jun)» → v1 tomaba el primer valor y descartaba). Todas quedaron
corregidas en v1.1 y fijadas como casos de regresión R01–R20.

## 7. Criterios de aceptación

| ID | Requisito | Evidencia ejecutable | Estado |
|---|---|---|---|
| CA1 | Ningún candidato etiquetado → `no_candidato` | `test_ca1_no_labeled_candidate_is_discarded` (0/10) | ✔ |
| CA2 | Citas literales | `test_ca2_every_quote_is_literal` (410/410) | ✔ |
| CA3 | Ningún dato personal en salidas | `test_ca3_*` + escáner en `privacy_report.json` (0 fugas en 8 artefactos; 0 notas originales persistidas) | ✔ |
| CA4 | Falta HbA1c → `sin_informacion` y `revisar` | `test_ca4_*` (NOTA-025) + B01 | ✔ |
| CA5 | Insulina confirmada → exclusión y `no_candidato` | `test_ca5_*` (NOTA-028) + C01 | ✔ |
| CA6 | Aviso ≤ 60 palabras, solo PAC-### | `test_ca6_*` (32 avisos, máx. 39 palabras) + peor caso unitario | ✔ |
| CA7 | Métricas, baseline y tres errores explicados | `test_ca7_readme_*` contra README (Error 1–3 reproducidos con el código congelado de v1) | ✔ |
| Extra | CIE-10 E11 cuando hay DM2 afirmada | `test_e11_is_assigned_when_dm2_is_affirmed` | ✔ |
| Extra | Análisis por criterio | §4 y pantalla «Desempeño» | ✔ |
| Extra | Negaciones y ambigüedades | C01–C32, R01–R16 | ✔ |
| Extra | Sin servicios pagados ni red | `test_no_network_imports_in_package_or_app`; telemetría de Streamlit desactivada | ✔ |
| Extra | Trazabilidad de la revisión médica | `test_review_traceability_in_audit_log`; SQLite append-only | ✔ |

## 8. Configuración y rendimiento

- Python 3.11.9, Windows 11, CPU. Dependencias fijadas en `requirements-lock.txt`.
- Protocolo EST-01 v1.0.0 (SHA-256 en el manifiesto), fecha de referencia 2026-12-16.
- Lote de 60 notas: 0,6–0,9 s por ejecución (medido; incluye la redacción, la extracción, el motor y la escritura).
- Determinismo: dos ejecuciones producen los mismos resultados (`test_pipeline_is_deterministic`).

## 9. Limitaciones

1. **Validez externa baja**: datos ficticios y plantillados. Un 30/30 aquí no predice el desempeño
   con notas reales.
2. **n = 30**: el IC de recall de candidatos va de 0,72 a 1,00; con 10 candidatos, un error cambia 10 puntos.
3. **Léxico cerrado**: el vocabulario desconocido falla hacia `revisar` (seguro, pero agrega carga).
   Una forma positiva desconocida de una exclusión podría omitirse si además existe evidencia implícita
   en sentido contrario. v1.1 mitiga el caso de la insulina con una salvaguarda por raíz léxica.
4. **Detector de PII heurístico**: no detecta nombres en minúscula sin un disparador explícito ni
   parentescos sin mayúscula. Se mitiga persistiendo solo citas validadas, no la nota.
5. **Etiqueta única**: no hay doble anotación ni acuerdo entre anotadores.
6. **Recencia de laboratorios**: el protocolo no define una ventana; el sistema solo excluye valores
   explícitamente previos o fechados en un año anterior (supuesto A9).
7. **No queda un conjunto ciego**: v1.1 se ajustó con hallazgos de sondas y revisores. Cualquier cifra de
   v1.1 es post hoc; solo un conjunto nuevo (piloto) mediría el desempeño real.
8. **Carga de revisión sin medir en datos reales**: la tasa de revisión de 0,20 y la cobertura de 0,80 tienen
   el mismo sesgo de plantilla que el 30/30.

## 10. Conclusión y decisión recomendada

En este paquete plantillado el asistente no descartó a ningún candidato y superó a la regla simple, que
descartó a 5 de 10 (2 de 10 con negación posterior) y aceptó 11 notas no elegibles como candidatas. La diferencia se explica por tres
capacidades verificables: negación posterior, temporalidad por intervalos y lectura de valores numéricos.

**Decisión recomendada:** usar ISEC solo como **piloto supervisado** sobre notas reales anonimizadas,
con doble anotación de una muestra (≥ 200 notas, **meta**). Medir los descartes erróneos con revisión
humana de todos los `no_candidato` durante el piloto, antes de considerar cualquier uso operativo.
