# Estrategia — MECE, FODA/TOWS, alternativas y escenarios

Base: hallazgos reales de `docs/DATA_AUDIT.md`. Ninguna probabilidad de error aquí es inventada:
lo cuantitativo sale de `docs/VALIDATION_REPORT.md`.

## 1. Descomposición MECE

| Dominio | Responsabilidad única | Depende de | Entregable |
|---|---|---|---|
| A. Ingesta y calidad | Leer CSV, validar esquema (pydantic), hash de entradas | – | `io.py`, `run_manifest.json` |
| B. Privacidad | Detectar y redactar PII; escáner de fugas | A | `privacy.py`, `privacy_report.json` |
| C. NLP base | Normalización con offsets, segmentación, negación, fechas | B | `text.py`, `temporal.py` |
| D. Extracción por criterio | Valor, estado, cita y banderas por criterio | C | `extractors.py` |
| E. Verificación de evidencia | Cita literal en original y libre de PII | B, D | `evidence.py` |
| F. Motor de decisión | Resultado y prioridad de revisión desde estados | D, E | `engine.py` |
| G. Evaluación | Métricas vs etiquetas y baseline, errores | F | `baseline.py`, `evaluation.py`, VALIDATION_REPORT |
| H. Interfaz | Vistas por rol, registro de acciones del médico | F, G, avisos | `app/`, `notices.py`, `audit.py` |
| I. Auditoría y documentación | Manifiesto, logs seguros, docs, pruebas | todos | `docs/`, `tests/` |

Sin solapamiento: solo B ve PII; solo D interpreta texto; solo F decide; solo H muestra.

## 2. FODA (adaptado a lo encontrado)

| Fortalezas | Debilidades |
|---|---|
| Datos 100 % ficticios; PII acotada a un segmento | 30 etiquetas; celdas de 1–2 casos |
| Protocolo explícito y operacionalizado (VFG < 30, ventana 6 meses, fecha de referencia) | Texto muy plantillado (30 plantillas en dev): validez externa baja |
| Etiquetas lógicamente consistentes (30/30) | Sin doble anotación ni notas reales |
| Procesamiento local, sin GPU | Reglas en español requieren mantener léxico |
| Experiencia analítica del desarrollador; demo funcional factible | Fechas de mes/año generan casos límite |

| Oportunidades | Amenazas |
|---|---|
| Preselección continua de pacientes para coordinación de estudios | Falso descarte: el médico nunca ve a un candidato |
| Aprovechar texto libre hoy no explotado | Fuga de PII en logs, citas o vistas |
| Protocolos como configuración (YAML) → nuevos estudios | Falsa confianza por métricas altas en datos plantillados |
| Codificación CIE-10 (E11) y N°231 para interoperar | Sobreajuste al conjunto etiquetado |
| Integración futura con ficha clínica vía exportes batch | Dependencias pesadas que no aportan |

## 3. TOWS — acciones priorizadas

| Estrategia | Acción | Impacto | Esfuerzo | Prioridad |
|---|---|---|---|---|
| FA | Motor conservador: incertidumbre → `revisar`, nunca exclusión | Alto | Bajo | 1 |
| FA | Cita literal validada contra el original + escáner de PII en toda salida | Alto | Bajo | 1 |
| DA | Desarrollar con dev, congelar v1 y medir en test una vez | Alto | Bajo | 1 |
| DA | Casos adversariales sintéticos (negación, histórico, unidades, PII en otras posiciones) | Alto | Medio | 2 |
| DO | Protocolo, umbrales y léxico en YAML versionado | Medio | Bajo | 2 |
| FO | App por rol con registro de vio / acepta / descarta | Medio | Medio | 3 |
| DO | Wilson 95 % y conteos crudos en vez de porcentajes solos | Medio | Bajo | 3 |

## 4. Evaluación de alternativas

Escala 1–5 (5 = mejor). Pesos del enunciado.

| Alternativa | Seguridad 25 % | Exactitud y evidencia 20 % | Privacidad 20 % | Explicabilidad 15 % | Viabilidad datos 10 % | Complejidad 10 % | **Total** |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1. Regex y reglas deterministas | 4 | 3 | 5 | 5 | 5 | 4 | 4,25 |
| **2. Híbrido: extracción estructurada + patrones lingüísticos + reglas** | **5** | **4** | **5** | **5** | **5** | **4** | **4,70** |
| 3. Supervisado tradicional (TF-IDF + LR) | 2 | 2 | 5 | 3 | 1 | 4 | 2,85 |
| 4. Transformer adaptado (fine-tuning) | 2 | 3 | 4 | 2 | 1 | 2 | 2,50 |
| 5. LLM local (extracción + validación determinista) | 3 | 4 | 4 | 3 | 3 | 2 | 3,30 |
| 6. LLM externo | 3 | 4 | 1 | 3 | 4 | 3 | 2,90 → **descartado (R4)** |

Justificación de puntajes:
- **1 vs 2**: ambos son deterministas. El híbrido suma normalización con offsets, ventanas de
  negación pre/post, temporalidad por intervalos, detección de contradicciones y validación de
  citas; eso eleva seguridad y exactitud sin costo de privacidad ni explicabilidad.
- **3**: con 30 etiquetas y 3 clases el clasificador aprende las plantillas; no produce cita por
  criterio (R2) y no hay datos para estimar su error.
- **4**: fine-tuning con 30 ejemplos no tiene sustento estadístico; agrega GPU/dependencias y
  pierde trazabilidad. Un NER clínico preentrenado en español podría ayudar con texto real, pero
  aquí el texto es regular y no hay forma de medir la mejora.
- **5**: útil para variabilidad lingüística futura, con citas validadas; pero cuesta RAM/CPU,
  agrega riesgo de alucinación (mitigable) y no mejora lo medible en este paquete.
- **6**: viola R4 (texto clínico a un servicio externo). Eliminatorio.

Decisión: **alternativa 2**. Un LLM local queda como extensión opcional futura, siempre detrás del
validador de citas y del motor determinista (DEC-003).

## 5. Escenarios

| Escenario | Comportamiento esperado | Cómo se verifica |
|---|---|---|
| A. Nominal: notas claras | Estados con cita; `posible_candidato` o `no_candidato` con motivo | Test real (30 etiquetadas) |
| B. Incertidumbre: falta HbA1c, abreviaturas, valor sin unidad | `sin_informacion` → `revisar`; abreviaturas del léxico reconocidas; valor sin unidad aceptado solo en rango plausible | Unit tests + adversariales B-* |
| C. Riesgo de interpretación: negación, histórico, contradicción | Negación pre/post; insulina suspendida → `sin_informacion`; estudio terminado → ventana de 6 meses; contradicción → `revisar` | Adversariales C-* |
| D. Escalamiento: volumen, protocolos, especialidades | Lote local lineal en n; protocolo nuevo = YAML + extractores reutilizables; especialidad nueva exige léxico y nuevo conjunto dev | Tiempo medido del lote (VALIDATION_REPORT); prueba de carga de protocolo |

No se asignan probabilidades a B–D: no hay datos para estimarlas. Se prueban con casos sintéticos
controlados, reportados aparte del conjunto real.
