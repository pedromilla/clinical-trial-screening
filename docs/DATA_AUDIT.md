# Auditoría del paquete de datos — EST-01

Fecha: 2026-12-16 · Fuente reproducible: `python scripts/profile_data.py` → `reports/data_profile.json`
(solo agregados). Contraste independiente: subagente `data-auditor` (modelo haiku, solo lectura).
Ningún valor personal se reproduce en este informe.

## 1. Resumen ejecutivo

- El paquete llegó completo: 6 archivos + carpeta `codigos_n231/` (2 listas oficiales). No falta ninguno.
- 60 notas, 60 pacientes distintos (1 nota por paciente), 30 etiquetadas (10 candidatos, 14 no
  candidatos, 6 revisar) y 30 sin etiqueta. Cifras coinciden con el LEEME.
- Las etiquetas son **lógicamente consistentes**: el resultado se deriva de los 7 criterios con la
  regla del protocolo en 30/30 casos (verificado por dos vías).
- Las notas son **muy regulares** (30 plantillas de oración en el conjunto dev): riesgo de que un
  sistema parezca excelente aquí y falle con texto real. Esto limita toda conclusión de desempeño.
- **Diferencias con el enunciado del desafío** que cambian el diseño:
  1. Hay un cuarto estado, `no_aplica`, solo para embarazo (hombre o > 50 años).
  2. Insuficiencia renal grave está operacionalizada: VFG < 30 mL/min.
  3. Las etiquetas usan `candidato` y `sin_info` (el sistema usa `posible_candidato` y
     `sin_informacion`): se mapean en el YAML del protocolo.
  4. La numeración de CA en `ejemplos_aceptacion.json` difiere del prompt (allí CA2 = citas
     literales y CA3 = PII; en el prompt es al revés). Se usó la del prompt y se documentó el cruce.
     **Actualización (DEC-024):** se adoptó la numeración del enunciado oficial, que coincide con la del paquete.
  5. LEEME declara RUT entre los datos personales; **no hay ningún RUT** en las notas.
- PII: 10 notas, todas con un segmento final «Datos de contacto:» (nombre + 2 apellidos, y teléfono
  o correo). 5 de las 10 están en el conjunto etiquetado.

## 2. Inventario

| Archivo | Formato real | Bytes | Codificación | Fin de línea | Estructura |
|---|---|---:|---|---|---|
| `notas_clinicas.csv` | CSV, coma, comillas dobles | 39 135 | UTF-8 sin BOM | CRLF | 60 filas × 6 columnas |
| `etiquetas.csv` | CSV, coma | 2 542 | ASCII/UTF-8 sin BOM | CRLF | 30 filas × 9 columnas |
| `criterios_EST-01.md` | Markdown | 1 793 | UTF-8 | LF | 3 inclusiones, 4 exclusiones, regla de decisión, ejemplos, fecha de referencia |
| `ejemplos_aceptacion.json` | JSON válido | 939 | UTF-8 | LF | CA1–CA7; CA4 → NOTA-025, CA5 → NOTA-028 |
| `CODIGOS_N231.md` | Markdown | 1 374 | UTF-8 | LF | Códigos N°231 usados y CIE-10 E11 |
| `LEEME.txt` | Texto | 953 | UTF-8 | LF | Descripción del paquete |
| `codigos_n231/sexo_biologico_v1.0.0.csv` | CSV `;` | 85 | UTF-8 con BOM | CRLF | `Código;Valor`, 5 líneas de datos |
| `codigos_n231/tipo_identificador_v1.0.0.csv` | CSV `;` | 266 | UTF-8 con BOM | CRLF | `Código;Valor` |

Los SHA-256 de todos los archivos se guardan en `reports/data_profile.json` y, en cada ejecución,
en `data/output/run_manifest.json`. `data/input/` no se versiona en git.

### Variables

| Archivo | Columna | Tipo | Dominio observado |
|---|---|---|---|
| notas | `nota_id` | texto | `NOTA-001`…`NOTA-060`, único |
| notas | `paciente_id` | texto | `PAC-301`…, único (seudónimo usado en avisos) |
| notas | `tipo_identificador` | int | siempre 7 = N.º de historia clínica (N°231) |
| notas | `sexo_biologico_codigo` | int | 1 = hombre (24), 2 = mujer (36) |
| notas | `medico_id` | texto | 6 médicos `MED-01`…`MED-06` (5 a 15 notas c/u) |
| notas | `texto` | texto libre | 80–103 palabras (media 89,3; el enunciado decía 80–200) |
| etiquetas | `nota_id` | texto | 30 IDs, todos presentes en notas, sin duplicados |
| etiquetas | `resultado` | categórica | `candidato` 10 · `no_candidato` 14 · `revisar` 6 |
| etiquetas | `edad`, `diagnostico`, `hba1c` | categórica | `cumple` / `no_cumple` / `sin_info` |
| etiquetas | `embarazo`, `renal`, `insulina`, `otro_estudio` | categórica | + `no_aplica` (solo embarazo) |

## 3. Calidad por archivo

- **Notas**: 0 nulos, 0 textos vacíos, 0 duplicados, 0 discrepancias entre `sexo_biologico_codigo`
  y «Paciente hombre/mujer» del texto. Cada nota abre con la fecha del control (diciembre 2026).
- **Etiquetas**: 0 nulos, 0 huérfanas, 0 duplicadas, 0 inconsistencias lógicas. Embarazo
  `no_aplica` (22) coincide con hombre o > 50 años en todos los casos (verificado por el auditor).
- **Criterios**: completos y sin contradicciones internas; definen la fecha de referencia
  16-12-2026 y que «sin información no es lo mismo que no cumple».
- **Listas N°231**: formato distinto al de los datos (`;` y BOM), tal como declara `CODIGOS_N231.md`.
  Que estén «copiadas sin cambios» no es verificable sin la fuente oficial (no se descarga nada).

## 4. Distribuciones

Etiquetas por criterio (n = 30):

| Criterio | cumple | no_cumple | sin_info | no_aplica |
|---|---:|---:|---:|---:|
| edad | 27 | 3 | 0 | – |
| diagnóstico | 26 | 3 | 1 | – |
| HbA1c | 27 | 2 | 1 | – |
| embarazo | 1 | 6 | 1 | 22 |
| renal | 2 | 27 | 1 | – |
| insulina | 2 | 27 | 1 | – |
| otro estudio | 2 | 27 | 1 | – |

Fuerte desbalance: cada exclusión positiva aparece 1–2 veces y cada `sin_info` una sola vez. El
recall por criterio en esas celdas se estima con 1–2 casos: no es estimable con precisión.

Familias de expresión en el **conjunto dev** (30 notas sin etiqueta; el test no se inspeccionó a
nivel de frase antes de congelar v1):

| Familia | Notas | Familia | Notas |
|---|---:|---|---:|
| edad «N años» | 30 | insulina negada («No usa» / «Sin») | 27 |
| DM2 con mes y año | 28 | insulina en lista de medicamentos | 2 |
| DM2 «desde AAAA» | 1 | test de embarazo negativo | 7 |
| DM2 sin fecha | 1 | embarazo en curso | 1 |
| HbA1c | 29 | «No participa en otros estudios» | 24 |
| VFG estimada | 29 | participa actualmente | 2 |
| | | participó, estudio terminado (mes y año) | 3 |

## 5. Variables y relaciones

- `nota_id` ↔ `paciente_id` 1:1; no hay historia longitudinal por paciente.
- `etiquetas.nota_id` ⊂ `notas.nota_id`; 30 notas sin etiqueta forman el conjunto de desarrollo.
- `medico_id` permite dirigir el aviso al médico tratante (no es PII).
- La aplicabilidad del criterio embarazo depende de dos variables: sexo (estructurado y texto) y edad (texto).

### Tabla normalizada de criterios (fuente: `criterios_EST-01.md`; no se agregan criterios)

| ID | Tipo | Condición lógica | Evidencia esperada | Unidad | Regla temporal | Si falta el dato | Expresiones equivalentes |
|---|---|---|---|---|---|---|---|
| INC_AGE | inclusión | 40 ≤ edad ≤ 75 | edad numérica | años | edad al control | sin_informacion | «paciente de 58 años», «edad: 58» |
| INC_DX | inclusión | DM2 y (ref − fecha dx) ≥ 1 año | mención DM2 + fecha | años | fecha de referencia 2026-12-16; intervalo si mes/año | sin_informacion | DM2, DM tipo 2, «diagnosticada en marzo de 2020», «desde 2015», «hace 8 años» |
| INC_HBA1C | inclusión | 7,5 ≤ HbA1c ≤ 10,0 | valor numérico | % | último valor informado | sin_informacion | HbA1c, hemoglobina glicosilada/glicada, valor sin «%» |
| EXC_PREG | exclusión | embarazo actual | afirmación o test | – | actual (no antecedentes) | sin_informacion; **no_aplica** si hombre o > 50 años | «Test de embarazo negativo», «cursa embarazo de N semanas» |
| EXC_RENAL | exclusión | VFG < 30 | valor VFG | mL/min | actual | sin_informacion (creatinina sola no basta) | VFG, TFG, eGFR, filtración glomerular |
| EXC_INSULIN | exclusión | uso actual de insulina | afirmación, negación o lista de medicamentos | – | actual; uso suspendido o histórico → sin_informacion (DEC-008) | sin_informacion | «No usa insulina», «Sin insulina», «insulina glargina 20 UI» |
| EXC_STUDY | exclusión | participación en otro estudio clínico con fin ≥ ref − 6 meses | afirmación, negación o fecha de término | meses | ventana 2026-06-16 → 2026-12-16 | sin_informacion | «No participa en otros estudios clínicos», «participa actualmente», «terminó en <mes> de <año>» |

## 6. Problemas detectados

| # | Problema | Evidencia | Severidad | Tratamiento |
|---|---|---|---|---|
| P1 | Cuarto estado `no_aplica` no previsto en el enunciado | criterios_EST-01.md, 22 etiquetas | Alta | Estado explícito solo para embarazo |
| P2 | Vocabulario distinto entre etiquetas y sistema | `candidato`, `sin_info` | Media | Mapeo en `config/protocols/EST-01.yaml` |
| P3 | Numeración CA2/CA3 cruzada entre paquete y prompt | ejemplos_aceptacion.json | Baja | Tabla de equivalencias en VALIDATION_REPORT |
| P4 | LEEME menciona RUT; no hay RUT en las notas | 0 coincidencias con 3 patrones | Media | Detector de RUT igual se implementa y se prueba con casos sintéticos |
| P5 | Fechas con granularidad de mes o año | «en <mes> de <año>», «desde <año>» | Media | Intervalos; si cruzan el umbral → `sin_informacion` |
| P6 | Texto muy plantillado | 30 plantillas de oración en dev | Alta (validez externa) | Casos adversariales sintéticos; no generalizar |
| P7 | Celdas raras (1–2 casos) | tabla §4 | Alta (estadística) | Conteos crudos + Wilson 95 % |
| P8 | Fecha del control ≠ fecha de referencia | control en dic-2026; referencia 16-12-2026 | Baja | Umbrales contra la fecha de referencia; expresiones relativas («hace N») contra la fecha del control |
| P9 | Discrepancia entre auditorías sobre nombres | auditor: 0 nombres; inspección enmascarada: 10 secuencias nombre + 2 apellidos tras «Datos de contacto:» | Media | Prevalece la evidencia directa; detector por disparador + mayúsculas, probado con fixtures |

## 7. Riesgos metodológicos

1. **Sobreajuste a plantillas**: reglas escritas para 30 frases pueden romperse con texto real.
2. **Fuga de información de evaluación**: ajustar reglas mirando las 30 etiquetadas invalida la
   medición → se desarrolla con dev y se congela v1 antes de medir.
3. **n pequeño**: 10 candidatos; un error cambia el recall en 10 puntos.
4. **Etiqueta única de referencia**: no hay doble anotación; algunas decisiones (p. ej. fechas al
   límite) pueden ser discutibles.
5. **Cuasi-identificadores** que no son PII directa: fecha del control, edad exacta, mes de
   diagnóstico. Necesarios para los criterios; se documentan como riesgo residual.

## 8. Implicancias para el modelamiento

- Un enfoque supervisado no es viable: 30 etiquetas, 3 clases, 7 criterios, celdas de 1–2 casos.
- La extracción debe ser determinista, auditable y con cita literal; las etiquetas solo evalúan.
- Se necesitan negación (pre y post: «Test de embarazo negativo»), temporalidad (estudio terminado,
  fecha de diagnóstico) y regla de aplicabilidad (embarazo).
- La lista de medicamentos sin insulina es evidencia aceptada por el protocolo («una lista de
  medicamentos con o sin insulina»).
- El código CIE-10 E11 se asigna cuando hay mención afirmada de DM2, independiente de los criterios.

## 9. Recomendaciones

1. Congelar v1 con un commit y registrar su hash antes de la primera evaluación.
2. Reportar métricas con conteos e intervalos; ninguna afirmación de generalización.
3. Ampliar con casos adversariales sintéticos rotulados como tales (`tests/fixtures/`).
4. Pedir al dueño del desafío que confirme si faltan RUT en el paquete (la prioridad del descarte
   sobre «revisar» ya está resuelta en el protocolo: «y no hay otro motivo para descartar»).
5. Para producción: doble anotación de un conjunto real y medición del acuerdo entre anotadores.
