# Ficha del modelo — ISEC v1.1 (EST-01)

| Campo | Valor |
|---|---|
| Nombre | ISEC — preevaluación de notas clínicas para el estudio EST-01 |
| Versión | v1.1 (commit `e4b0842` + cambios de UI); v1 congelado en `c6bb0ad` |
| Tipo | Sistema determinista de reglas y léxico guiado por protocolo (sin aprendizaje automático, sin LLM) |
| Entrada | Nota clínica en español de Chile (texto libre) + sexo biológico codificado |
| Salida | 7 criterios (`cumple` / `no_cumple` / `sin_informacion` / `no_aplica`) con cita literal y motivo; resultado `posible_candidato` / `revisar` / `no_candidato`; aviso ≤ 60 palabras |
| Ejecución | Local, CPU, Python 3.11; 60 notas en < 1 s; sin red |
| Responsable | Propietario del repositorio. Desarrollado con asistencia de IA (ver README §17) |

## Uso previsto
- **Sí:** priorizar qué notas revisa el médico tratante, mostrar la evidencia y lo que falta.
- **No:** decidir la elegibilidad, diagnosticar, contactar pacientes, usarse con datos reales sin un piloto
  supervisado ni con protocolos distintos de EST-01 sin su propio YAML y sus pruebas.

## Datos
- 60 notas ficticias (30 sin etiqueta para el desarrollo, 30 etiquetadas solo para la evaluación).
  Las notas están muy plantilladas: hay 30 plantillas de oración en el conjunto de desarrollo.
- 10 notas traen datos personales ficticios (nombre, teléfono o correo), que se ocultan antes del NLP.
- Casos sintéticos propios: 82 casos adversariales y 16 sondas fuera de vocabulario, que nunca se mezclan con el paquete.

## Métricas (30 notas etiquetadas; detalle en VALIDATION_REPORT)
| Métrica | ISEC | Regla de palabras clave |
|---|---:|---:|
| Candidatos descartados por error | 0/10 | 5/10 (2/10 con negación posterior) |
| Recall de no descarte (IC 95 %) | 1,00 (0,72–1,00) | 0,50 (0,24–0,76) |
| Exactitud | 1,00 | 0,43 |
| Macro-F1 | 1,00 | 0,39 |
| Tasa de revisión | 0,20 | 0,07 |

Sondas fuera de vocabulario: 11 de 16 correctas en v1.1, y las 5 fallas van hacia el lado seguro (revisar o
sin información). En v1 había 2 fallas peligrosas.

## Factores de riesgo y salvaguardas
| Riesgo | Salvaguarda |
|---|---|
| Descartar a un candidato | `no_candidato` solo con cita válida y sin contradicción; toda incertidumbre → `revisar` |
| Cita inventada o alterada | Cada cita se verifica como subcadena literal del original; si falla → `sin_informacion` |
| Dato personal en salidas | Redacción previa al NLP; citas con placeholder rechazadas; escáner de fugas; texto no persistido |
| Vocabulario desconocido | Cae en `sin_informacion` → `revisar`; salvaguarda específica para términos `insulin*` |
| Automatización excesiva | Aviso fijo «Requiere revisión médica antes de decidir. No contactar al paciente.» |

## Limitaciones conocidas
Validez externa baja; n = 30; léxico cerrado; detector de PII heurístico (los nombres en minúscula sin
disparador quedan fuera); etiqueta única sin acuerdo entre anotadores; sin ventana de recencia para laboratorios;
v1.1 ya no tiene un conjunto ciego.

## Recomendación
Usar ISEC solo como **piloto supervisado** sobre notas reales anonimizadas, con revisión humana de todos
los `no_candidato` y doble anotación de una muestra (≥ 200 notas, **meta**). No está validado clínicamente.
