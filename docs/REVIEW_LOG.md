# Registro de revisiones independientes y consolidación de defectos

Revisores: agentes de solo lectura de `.claude/agents/`. En esta sesión corrieron con el agente genérico,
cargando el mismo archivo y modelo (DEC-016). Ningún revisor modificó archivos. La severidad de los defectos
del motor se **midió** ejecutando el código congelado de v1 (`c6bb0ad`) sobre los casos de regresión R01–R20.

Escala: **crítico** = descarte erróneo o dato personal persistido · **alto** = exclusión omitida, falso
candidato o registro de auditoría engañoso · **medio** = revisión innecesaria, inconsistencia o accesibilidad · **bajo** = cosmético o documental.

## R1 — antes de implementar (Data Auditor + Clinical NLP Reviewer)
| Hallazgo | Sev. | Disposición |
|---|---|---|
| El auditor de datos afirmó que no había nombres en las notas; la inspección enmascarada encontró nombres en 10 notas | crítico | Corregido en DATA_AUDIT (P9). Prevaleció la evidencia directa |
| 14 riesgos de diseño NLP: aplicabilidad del embarazo, anclaje de la edad, terceros, negación e incertidumbre, irrealis, léxico de insulina, renal, metas de HbA1c, falsos amigos de DM2, intervalo de «hace N», ventana del estudio, supuestos en el YAML, visibilidad de `no_candidato` | alto | Incorporados al diseño de v1 (casos B y C) |

## R2 — después del motor (Clinical NLP + Privacy & Security)
| Hallazgo | Caso | Resultado en v1 | Sev. | Disposición v1.1 |
|---|---|---|---|---|
| VFG histórica o con unidad ajena tomada como actual | R08, R09 | `no_candidato` | crítico | Corregido |
| HbA1c: primer valor, valor fechado o antiguo | R10, R11 | `no_candidato` | crítico | Corregido |
| Edad espuria («fumador por 30 años») | R13 | `no_candidato` | crítico | Corregido |
| Embarazo pasado o conflicto de sexo tomado como actual | R14, R16 | `no_candidato` | crítico | Corregido |
| DM2 con una fecha ajena como fecha de diagnóstico | R15 | `no_candidato` | crítico | Corregido |
| Negación con alcance excesivo; léxico de marcas de insulina | R04, R06 | `posible_candidato` (exclusión omitida) | alto | Corregido |
| Estudio: solo el primer verbo; fecha de inicio tomada como término | R01, R02 | `posible_candidato` | alto | Corregido → `revisar` |
| Doble negación; paciente y tercero; dosis «UI» sin fármaco | R03, R05, R07 | `posible_candidato` | alto | Corregido → `revisar` |
| HbA1c en una unidad ajena aceptada | R12 | criterio `cumple` | medio | Corregido |
| Texto protegido persistido en `assessments.json` | CA3 | Nota completa persistida | crítico | Corregido: minimización (DEC-018) |
| Nombre en minúscula tras «contacto:», «Dr. Soto», RUT con espacios, correo con «(arroba)» | R17–R20 | Dato personal persistido | crítico | Corregido |
| Nombre de un pariente en minúscula sin disparador | — | — | medio | **Riesgo residual documentado**; mitigado porque solo se persisten citas validadas |
| Telemetría de Streamlit activa | — | — | medio | Corregido (`gatherUsageStats = false`) |

Sondas fuera de vocabulario (no son una revisión, pero informaron v1.1): O01 (exclusión omitida, alto) y
O14 (dato personal, crítico) quedaron corregidas; O12 (revisión innecesaria, medio) también.

## R3 — después de evaluar (Evaluation Auditor + Privacy & Security)
| Hallazgo | Sev. | Disposición |
|---|---|---|
| CA7 marcado ✔ mientras el README no existía (la prueba fallaba) | alto | Corregido: README escrito; 220/220 pruebas en verde |
| El baseline mejora con negación posterior (descartes 5 → 2) | medio | Re-verificado con código e informado como sensibilidad (VALIDATION_REPORT §3, README). El baseline oficial no cambia. Sumarlo como segundo baseline: **pendiente de decisión del usuario** |
| El congelamiento de v1 solo es verificable por procedimiento | medio | Redacción corregida en §1; tag local `v1-frozen`; el manifiesto marca `+dirty` desde v1.1 |
| La guarda anti-fuga no cubría config, notices ni models | bajo | Ampliada; `pipeline.py` queda excluido con justificación |
| Limitaciones: no queda un conjunto ciego; la carga de revisión no está medida; la conclusión es optimista | bajo | Agregadas (§9.7–9.8) y conclusión matizada |
| `junit.xml` con datos personales sintéticos en los IDs de prueba | bajo | IDs neutros; escaneo de junit = 0 |
| Faltaba `tests/test_privacy.py` exigido por la regla | bajo | Creado: escanea reports, docs y README, y verifica que la app no lea texto de notas |
| Cifras, ausencia de fuga de etiquetas y ausencia de fugas de PII | — | Confirmados por recálculo independiente |

## R4 — después de la interfaz (UX/UI & Product Reviewer)
| Hallazgo | Sev. | Disposición |
|---|---|---|
| La decisión del médico quedaba al fondo de la ficha | alto | Corregido: va antes de la evidencia |
| Sin estado de decisión visible; cada clic duplicaba el evento | alto | Corregido: estado en el encabezado; los duplicados se bloquean (verificado en el navegador) |
| «Descartar» registraba un motivo preseleccionado | alto | Corregido: el motivo es opcional y parte en «Sin motivo indicado» |
| `no_candidato` no tiene vía para que el médico objete | medio | Corregido (DEC-021, decisión del usuario): botón «Objetar» con confirmación y etiqueta permanente «objetado por el médico»; verificado en el navegador |
| Criterios sin priorizar | medio | Parcial: los criterios sin información van primero en cada bloque |
| Cita literal y lectura del motor poco diferenciadas | medio | Corregido: rótulos e íconos distintos, cuerpo normal |
| Aviso fijo en ámbar, igual que «Revisar» | medio | Corregido: aviso informativo azul |
| Títulos de gráficos sin conclusión; colores inconsistentes; ámbar de bajo contraste | medio | Corregido: títulos con conclusión; colores de estado compartidos |
| El gráfico mezclaba «más alto es mejor» con la tasa de revisión | medio | Corregido: la tasa de revisión va aparte; formato % |
| Jerga y códigos crudos (`expected`, `posible_candidato`, `harm`) | medio | Corregido en tablas; «Recall» y «Macro-F1» se mantienen con una explicación |
| Pruebas mostradas con nombres de función | bajo | Corregido: agrupadas, con fecha de ejecución |
| Error de base de datos sin mensaje | medio | Corregido al registrar; un JSON corrupto sigue sin manejo específico (bajo) |
| Error en la cadena de una sonda fallida | bajo | Corregido |
| La lista de trabajo abre la ficha con un clic en la fila, sin botón | medio | Parcial: el selector de la ficha sirve de alternativa por teclado (rotulado) |

## Consolidación
- Críticos: 9 hallazgos (15 casos) en R1, R2 y las sondas; todos corregidos y fijados como regresión.
- Altos: 9 hallazgos en R1–R4 y las sondas; todos corregidos.
- Medios abiertos: 3 (criterios resueltos compactos, botón «Abrir ficha», nombre de pariente en minúscula). La objeción a `no_candidato` se cerró con DEC-021.
- Bajos abiertos: 1 (manejo de un JSON corrupto en la app).

## Revisión contra el enunciado oficial del desafío (2026-12-16)
R1–R8, CA1–CA7 y los cuatro puntos de «Suma si…» se cumplen. Brechas encontradas y corregidas:

| Hallazgo | Severidad | Estado |
|---|---|---|
| El README no informaba el costo, que el enunciado pide como entregable | alto | Corregido: sección «Tecnologías y costo» con $0 por nota y tiempos medidos |
| CA2 y CA3 numerados al revés del enunciado y del paquete; el README afirmaba seguir el enunciado | medio | Corregido (DEC-024): código, pruebas y documentos con la numeración oficial |
| La pregunta del Build Day (una nota donde el asistente se equivoca) no tenía demostración preparada | medio | Corregido: sonda O01 en `DEMO_SCRIPT.md` y `scripts/run_probes.py --show O01` |

## Revisión externa del repositorio público (2026-12-17)
Un revisor externo leyó el código y la documentación publicados (sin el paquete ni la demo). Cada observación se
contrastó con el código, `criterios_EST-01.md` y el enunciado antes de actuar (DEC-026).

| Observación | Severidad | Verificación | Estado |
|---|---|---|---|
| `export_demo.py` copiaba antes de verificar y aceptaba un informe de pruebas ausente u omitido | alto | Cierto: sin el paquete, 13 pruebas se omiten (CA1–CA7 entre ellas) y el exportador las habría aceptado. La instantánea publicada era válida (231 pruebas, 0 omitidas) | Corregido: todo se verifica antes de escribir; 3 pruebas nuevas |
| El README no tenía el enlace a la demo | alto | Cierto | Corregido: botón y URL al inicio; demo revisada (5 pantallas, 0 excepciones, 375 px sin desborde) |
| `no_aplica` y el umbral de 50 años en embarazo no estarían respaldados | — | No aplica: `criterios_EST-01.md` lo define (criterio de exclusión 1 y los cuatro estados); las etiquetas usan `no_aplica` 22 veces (DEC-002) | README cita la fuente |
| El escáner no busca nombres por su cuenta | medio | Cierto: depende de los valores que detecta el redactor; el límite ya estaba declarado y hay 13 casos sintéticos de datos personales | README precisa el alcance; un segundo detector (NER) sigue como mejora posible |
| Los revisores «de solo lectura» tenían terminal | medio | Cierto: `disallowedTools` no limitaba los comandos | Corregido: sin terminal y con bloqueo de lectura de las notas originales |
| `.claude/rules/privacy.md` decía que se persiste el texto protegido | medio | Cierto: contradecía DEC-018, el README y `models.py` | Corregido |
| Sin CI, sin capturas, sin licencia | bajo | El enunciado no pide ninguno | Licencia: no se agrega (derechos reservados). CI y capturas: opcionales |

Revisión de la demo desplegada: además, los decimales de Desempeño pasan a coma (es-CL), el acuerdo por criterio
se muestra en porcentaje entero y la fecha del registro de auditoría queda como «AAAA-MM-DD hh:mm».
