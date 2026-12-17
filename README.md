# ISEC — Inteligencia para la Selección en Ensayos Clínicos

Preevaluación local y explicable de notas clínicas **ficticias** frente a los criterios de elegibilidad del
estudio **EST-01** (diabetes tipo 2, CIE-10 E11). Para cada nota propone `posible_candidato`, `revisar` o
`no_candidato`, muestra la **frase literal** que respalda cada criterio y avisa al médico tratante. Apoya al
médico y nunca decide por él. Nunca contacta pacientes.

[![Abrir la demo en Streamlit](https://static.streamlit.io/badges/streamlit_badge_black_white.svg)](https://clinical-trial-screening.streamlit.app/)

**Demo pública:** https://clinical-trial-screening.streamlit.app/. Muestra resultados precalculados y protegidos (sección 15) y no requiere instalar
nada. Si la app está en reposo, presiona el botón para activarla y espera a que cargue.

> Todos los datos son sintéticos. ISEC es un prototipo para un desafío técnico. **No** tiene validación
> clínica, y sus resultados en 30 notas etiquetadas no se pueden generalizar.

## 1. Introducción y problema

Los ensayos clínicos pierden pacientes elegibles porque nadie tiene tiempo de leer cada nota contra cada
protocolo. La falla opuesta es igual de costosa: si un filtro automático descarta por error a un candidato,
el médico nunca se entera de ese paciente y el error no se puede deshacer. Por eso un asistente útil debe:

- encontrar posibles candidatos;
- demostrar por qué, citando la nota;
- decir qué información falta;
- abstenerse cuando la evidencia no alcanza.

## 2. Objetivo

Preevaluar cada nota frente a EST-01 y entregar una evaluación estructurada:

- siete criterios con estados `cumple` / `no_cumple` / `sin_informacion` (y `no_aplica` para embarazo en hombres o personas
  mayores de 50 años, como define `criterios_EST-01.md` del paquete; DEC-002);
- una cita literal y un motivo por criterio;
- un resultado preliminar;
- un aviso de 60 palabras o menos para el médico tratante, identificado solo con `PAC-###`.

Cada acción del médico (visto / acepta evaluar / descarta) queda en un registro append-only: solo se agregan
eventos, nada se edita ni se borra. Un `no_candidato` no genera aviso, pero el médico puede **objetarlo**: el
resultado del motor se mantiene y la nota queda marcada de forma permanente como «objetado por el médico» en
la ficha y en la tabla de «Mis pacientes» (DEC-021).

## 3. Usuarios finales

| Usuario | Necesidades | Pantallas |
|---|---|---|
| Médico tratante | Cuáles de mis pacientes podrían calificar, por qué y qué falta; registrar una decisión en segundos | Mis pacientes (inicio), Guía rápida |
| Coordinación del estudio | Volumen, dónde se concentra la revisión, qué tan seguro es el asistente frente a una regla simple, estado de la privacidad | Panel del estudio: Resumen ejecutivo, Desempeño del modelo, Privacidad y auditoría |

**La app parte en «Mis pacientes» (DEC-027).** El médico elige su código y ve, en una sola página, sus pacientes
ordenados por importancia: primero los avisos pendientes, luego los vistos, los decididos y al final los no
candidatos. Cada paciente se despliega con la conclusión del motor, los 7 criterios (✔ a favor, ✖ en contra,
? falta el dato, – no aplica), las citas literales, el historial y los botones de decisión. Al lado, dos gráficos
resumen sus resultados y los criterios que los frenan; abajo, una tabla separa pendientes de revisados. Coordinación
y evaluadores usan la sección «Panel del estudio», y la «Guía rápida» explica cómo leer cada gráfico, con un
glosario. Una barra superior morada lleva el nombre del proyecto y la navegación.

Identidad visual: colores institucionales de la clínica del desafío (azul real, morado y rojo) más neutros y colores
de estado validados para daltonismo y contraste, en modo claro y oscuro (menú ⋮). El verde, ámbar y gris dicen lo
que propone el motor; los azules y el morado, lo que hizo el médico; el rojo se reserva para errores graves. El
color siempre va con texto o símbolo. Tipografía Fira Sans Extra Condensed, servida desde el propio repositorio.

## 4. Arquitectura

```
data/input (solo lectura) ─► io: esquema + manifiesto SHA-256
   └► privacy: detección de datos personales + placeholders fijos   (antes de cualquier NLP)
       └► text: normalización que conserva posiciones, oraciones, cláusulas
           └► extractores (uno por criterio): negación, incertidumbre, planes, antecedentes, terceros,
              fechas como intervalos, valores numéricos con unidad y plausibilidad
               └► evidence: la cita debe ser subcadena literal de la nota ORIGINAL y sin datos personales
                   └► engine (determinista; lee los umbrales de config/protocols/EST-01.yaml)
                       └► notices (≤ 60 palabras, solo PAC-###) ─► audit (SQLite, append-only)
                           └► data/output/*.json ─► app Streamlit (solo lectura + acciones del médico)
```

- El paquete `src/isec/` no depende de la interfaz. La app depende del paquete, nunca al revés.
- Todos los umbrales clínicos, la fecha de referencia (2026-12-16) y el léxico viven en el YAML del protocolo.

Detalle: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) · decisiones: [docs/DECISION_LOG.md](docs/DECISION_LOG.md) ·
alternativas, FODA/TOWS y escenarios: [docs/STRATEGY.md](docs/STRATEGY.md).

## 5. Tecnologías y costo

Python 3.11, pydantic 2 (modelos de salida), PyYAML (protocolo), pandas, scikit-learn (solo métricas),
SQLite (registro de auditoría), Streamlit + Plotly (app) y pytest. La tipografía Fira Sans Extra Condensed
(licencia SIL OFL 1.1) se sirve desde `app/static/fonts/`: el navegador no consulta Google Fonts. Las versiones exactas están fijadas en
`requirements-lock.txt`.

No hay llamadas de red, servicios externos de IA ni descargas de modelos. La telemetría de Streamlit está
desactivada.

**Costo por nota: $0 en servicios.** ISEC no usa servicios pagados, API externas ni GPU, y todas sus dependencias
son de código abierto, sin costo de licencia. Lo único que consume es el computador donde corre. Tiempos medidos el
2026-12-16 en tres corridas, en Windows 11 con CPU de 8 núcleos lógicos:

| Medición | Tiempo |
|---|---|
| Procesar las 60 notas (ocultar datos personales, extraer, decidir, generar avisos y escribir) | 0,60–0,61 s, unos 10 ms por nota |
| Comando completo `python -m isec run`, con arranque de Python, evaluación contra las 30 etiquetadas y escáner de fugas | unos 4 s |

Si más adelante se agrega un servicio pagado, su costo por nota debe informarse en esta sección (regla R8).

## 6. Estrategia de NLP

El enfoque es híbrido y determinista: reglas más un léxico guiado por el protocolo. Se eligió por sobre los
modelos supervisados, los transformers y los LLM; la comparación ponderada está en `docs/STRATEGY.md`
(4,70 de 5 frente a 3,30 de un LLM local).

Las razones principales:
- solo hay 30 notas etiquetadas;
- toda cita debe ser literal;
- los datos no pueden salir del equipo;
- cada decisión debe ser explicable.

Mecanismos clave:

| Problema | Cómo se trata |
|---|---|
| Negación | Disparadores antes y después del término, dentro de la cláusula; cortes de alcance («con», «asociado a»); doble negación → incierto |
| Incertidumbre y planes | «posible», «se evaluará», «iniciará» → `sin_informacion`, nunca una exclusión |
| Antecedente o condición actual | «previa», «suspendida», «hace N años», valores con fecha → se evalúan por fecha; si no hay fecha, `sin_informacion` |
| Terceros | Las menciones de familiares («madre con…») no se atribuyen al paciente |
| Fechas | Día, mes y año, solo año y «hace N» se convierten en **intervalos**; si un intervalo cruza un umbral, el resultado es `sin_informacion` |
| Números | Unidades, operadores (<, >), metas («meta < 7 %»), valores inverosímiles y valores discordantes se tratan de forma explícita |
| Contradicciones | Hallazgos definitivos discordantes → `sin_informacion` y se muestran ambas citas |

## 7. Motor de decisión

- `no_candidato` **solo** con evidencia válida (una cita literal sin contradicción) de que un criterio de
  inclusión no se cumple o de que una exclusión está presente.
- `revisar` cuando algún criterio queda en `sin_informacion`, es ambiguo o es contradictorio, con una
  prioridad de revisión según la cantidad de criterios pendientes.
- `posible_candidato` solo cuando todos los criterios tienen evidencia.

La incertidumbre nunca se convierte en exclusión. Una cita no válida deja su criterio en `sin_informacion`.

## 8. Protección de datos

- Los datos personales (nombres, RUT/RUN, teléfonos y correos, incluidas variantes ofuscadas) se reemplazan
  por placeholders fijos **antes** de cualquier NLP. Los nombres en minúscula se detectan solo después de una
  palabra disparadora como «contacto:» (ver límites en la sección 13); la protección cubre los patrones y los
  13 casos sintéticos probados, no es una anonimización universal.
- Solo se guardan las citas validadas. Ni el texto original ni el texto protegido de la nota se escriben en
  disco.
- Un escáner de fugas revisa cada JSON de salida, la base de auditoría y el log, en busca de los datos
  personales conocidos y de patrones de correo, teléfono y RUT. Un filtro de logging impide que el texto de
  las notas llegue a los logs.
- `data/input/` es de solo lectura y está fuera de git; solo se registra su manifiesto SHA-256.
- La demo pública (sección 15) muestra una instantánea de resultados ya protegidos, versionada en `demo/`: citas
  literales de las notas ficticias, sin datos personales. El NLP nunca corre en la nube. En Streamlit Community
  Cloud la plataforma fija algunas opciones propias, entre ellas las estadísticas de uso (DEC-025).
- Hay pruebas que impiden importar módulos de red y que el código de predicción lea etiquetas o IDs de nota.

## 9. Comparación con el baseline

El **baseline** es la regla simple de palabras clave que un coordinador podría escribir en una tarde
(`src/isec/baseline.py`):
- Si aparece una palabra de exclusión (insulina, embarazo, diálisis, estudio…) sin una negación antes en la
  misma oración → `no_candidato`.
- Si no, y se mencionan DM2 y HbA1c → `posible_candidato`.
- En cualquier otro caso → `revisar`.

No lee números ni fechas y trabaja sobre el mismo texto protegido.

## 10. Métricas

La métrica principal es **candidatos etiquetados descartados por error**, porque un candidato descartado
nunca llega al médico. Se acompaña del **recall de no descarte** y se contrapesa con la **tasa de revisión**,
porque mandar todo a revisión sería seguro pero inútil. La exactitud, el F1 por clase y el macro-F1 se
informan para comparar. Con n = 30, cada proporción va con su intervalo de Wilson al 95 %.

## 11. Criterios de aceptación

| ID | Requisito | Verificación ejecutable | Estado |
|---|---|---|---|
| CA1 | Ningún candidato etiquetado queda como `no_candidato` | `test_ca1_*` (0 de 10) | ✔ |
| CA2 | Toda cita aparece literalmente en su nota | `test_ca2_*` (410/410 citas de texto, 60 notas) | ✔ |
| CA3 | Ningún dato personal de las 10 notas que los traen aparece en las salidas | `test_ca3_*` + escáner de fugas (0 fugas, 0 notas persistidas) | ✔ |
| CA4 | HbA1c ausente → `sin_informacion` + `revisar` | `test_ca4_*` | ✔ |
| CA5 | Uso confirmado de insulina → exclusión + `no_candidato` | `test_ca5_*` | ✔ |
| CA6 | Aviso ≤ 60 palabras, solo `PAC-###` | `test_ca6_*` (32 avisos, máximo 39 palabras) | ✔ |
| CA7 | El README informa métricas, baseline y tres errores explicados | `test_ca7_*` (este archivo) | ✔ |

La numeración sigue el enunciado del desafío y `ejemplos_aceptacion.json` (DEC-024).

## 12. Resultados (30 notas etiquetadas)

v1 se congeló en el commit `c6bb0ad` **antes** de la primera evaluación. v1.1 (`e4b0842`) da las mismas
cifras, pero es post hoc.

| Métrica | ISEC | Baseline de palabras clave |
|---|---:|---:|
| **Candidatos descartados por error** | **0 / 10** | **5 / 10** |
| Recall de no descarte (Wilson 95 %) | 1,00 (0,72–1,00) | 0,50 (0,24–0,76) |
| Exactitud (Wilson 95 %) | 1,00 (0,89–1,00) | 0,43 (0,27–0,61) |
| Macro-F1 | 1,00 | 0,39 |
| Tasa de revisión | 0,20 | 0,07 |
| Concordancia por criterio (7 criterios) | 30/30 en cada uno | — |

La menor tasa de revisión del baseline no es una fortaleza: la consigue marcando como candidatos a 11 notas
no elegibles.

*Sensibilidad (DEC-022):* si a la misma regla se le agrega negación posterior («negativo», «descartado»), sus
descartes erróneos bajan de 5 a 2 (exactitud 14/30). Los dos que quedan son estudios que terminaron fuera de
la ventana de 6 meses. La brecha se acorta, pero no se cierra. El baseline oficial sigue siendo la regla de la
sección 9.

**Por qué ISEC obtiene 30/30 aquí y por qué eso no es una validación:** las notas de evaluación comparten
plantillas de frases con las de desarrollo. Los errores reales aparecieron con sondas sintéticas ciegas y con
revisiones independientes (sección 13). Informe completo: [docs/VALIDATION_REPORT.md](docs/VALIDATION_REPORT.md).

## 13. Errores y limitaciones

Cada uno de los tres errores del asistente se reprodujo ejecutando el código congelado de v1 sobre texto
sintético. Luego se corrigió en v1.1 y quedó fijado como prueba de regresión.

**Error 1: exclusión no detectada por una palabra desconocida (sonda O01).** «En insulinoterapia basal desde
2024» → v1 respondió `posible_candidato`.
- *Causa:* «insulinoterapia» no estaba en el léxico cerrado, y la lista de medicamentos sin insulina produjo
  un «sin insulina» implícito.
- *Corrección:* cualquier término `insulin*` no reconocido bloquea ahora esa inferencia implícita →
  `sin_informacion` → `revisar`.
- *Brecha restante:* el resultado es seguro pero no exacto (debería ser `no_candidato`). Para verlo en vivo:
  `.venv\Scripts\python scripts/run_probes.py --show O01`.

**Error 2: descarte erróneo por un valor histórico (regresión R10/R11).** «HbA1c: 11,2 % (ene), 8,4 % (jun)»
o «HbA1c 11,2 % en 2019» → v1 tomó el primer valor y respondió `no_candidato`, con lo que descartó a un posible
candidato.
- *Causa:* el extractor de valores se detenía en el primer número e ignoraba las fechas y los valores
  posteriores.
- *Corrección:* se revisan todos los valores; los que tienen fecha o dicen «previa» son históricos, y los
  valores actuales discordantes son una contradicción → `revisar`.

**Error 3: dato personal persistido (sonda O14).** Un nombre en minúscula después de «contacto:» no se
detectó, y además v1 guardaba el texto protegido completo en `assessments.json`.
- *Causa:* el detector de nombres exigía mayúscula inicial, y el principio de minimización de datos no se
  había aplicado a las salidas.
- *Corrección:* un patrón para nombres en minúscula después de palabras disparadoras, y el texto protegido
  quedó fuera de toda salida. Una cita que contiene un placeholder se rechaza por no ser literal.

Errores del baseline en el paquete real (17 de 30):

| Tipo | n | Causa raíz | Patrón |
|---|---:|---|---|
| Candidato descartado por error | 3 | No considera la negación posterior | «Test de embarazo negativo» |
| Candidato descartado por error | 2 | No tiene ventana de tiempo | «Participó en un estudio que terminó en enero de 2025» |
| No elegible aceptado | 6 | Ignora números y fechas | HbA1c, VFG, edad, diagnóstico < 1 año |
| Requería revisión, aceptado | 5 | No reconoce que falta un dato | — |
| Otro | 1 | Falta la palabra clave del diagnóstico | — |

**Limitaciones:**
- baja validez externa (notas sintéticas hechas con plantillas);
- n = 30;
- léxico cerrado: las frases fuera de vocabulario terminan en `revisar`, lo que es seguro pero suma carga
  (5 de 16 sondas todavía fallan, todas hacia el lado seguro);
- el detector heurístico de datos personales no detecta nombres en minúscula sin una palabra disparadora;
- un solo anotador;
- el protocolo no define cuán reciente debe ser un examen de laboratorio.

## 14. Instalación (Windows 11, Python 3.11)

```powershell
py -3.11 -m venv .venv
.venv\Scripts\python -m pip install -r requirements-lock.txt
```

Copia el paquete del desafío en `data/input/`. Es de solo lectura y está fuera de git. Sin el paquete,
`pytest` corre igual, pero omite las 13 pruebas que lo necesitan (entre ellas las de aceptación CA1–CA7) y lo
informa como `skipped`.

## 15. Ejecución local

```powershell
$env:PYTHONPATH = "src"
.venv\Scripts\python -m isec run                         # 60 notas + evaluación → data/output/ (~4 s)
.venv\Scripts\python -m pytest -q                        # unitarias, adversariales, aceptación
.venv\Scripts\python -m streamlit run app/Home.py --server.address localhost   # http://localhost:8501
```

Opcional: `scripts/snapshot_metrics.py` (instantánea de métricas), `scripts/run_probes.py` (sondas fuera de
vocabulario) y `scripts/profile_data.py` (perfil agregado de los datos).

**Demo pública (Streamlit Community Cloud).** Archivo principal `app/Home.py`, Python 3.11. Sin una ejecución
local, la app lee la instantánea de `demo/`, avisa que los resultados están precalculados y guarda las
decisiones del médico solo hasta que la app se reinicia. Publicada en https://clinical-trial-screening.streamlit.app/.
Para actualizar la instantánea después de un cambio:

```powershell
.venv\Scripts\python -m isec run
.venv\Scripts\python -m pytest -q --junitxml=reports/junit.xml
.venv\Scripts\python scripts/export_demo.py      # no escribe nada si hay fugas, pruebas fallidas u omitidas
```

## 16. Estructura del repositorio

```
config/protocols/EST-01.yaml   criterios, umbrales, léxico, supuestos A1–A9
src/isec/                      io, privacy, text, temporal, extractors, evidence, engine, notices,
                               audit, baseline, evaluation, pipeline, CLI
app/                           Streamlit: Mis pacientes (inicio), guía rápida y las 3 del Panel del estudio (views/);
                               theme.py (paleta y gráficos), static/fonts (tipografía OFL)
tests/                         unitarias, adversariales (82 casos sintéticos), aceptación CA1–CA7
tests/fixtures/                casos sintéticos y sondas fuera de vocabulario (nunca mezclados con el paquete original)
docs/                          auditoría de datos, estrategia, arquitectura, decisiones, validación, ficha del modelo,
                               registro de revisiones, guion de la demo, estado del proyecto
reports/                       métricas solo agregadas, resultados de las sondas y perfil de los datos
demo/                          instantánea de resultados protegidos para la demo pública (DEC-025)
.claude/                       agentes, skills y reglas del proyecto usados durante el desarrollo
```

## 17. Desarrollo asistido por IA y validación

Este proyecto se construyó con **Claude Code** como asistente de programación, bajo la dirección del
propietario del repositorio, que es responsable de cada commit. Cómo se usó:
- **Alcance:** el código, las pruebas y los documentos se redactaron con el asistente. Las decisiones de
  dominio están en `docs/DECISION_LOG.md`.
- **Revisiones independientes:** agentes revisores de IA de solo lectura (`.claude/agents/`) hicieron cuatro
  revisiones (datos, NLP clínico, privacidad, evaluación y UX). Desde DEC-026 no tienen terminal ni pueden
  leer las notas originales: el agente principal ejecuta las pruebas y les entrega solo resultados agregados.
  Sus hallazgos, y los de una revisión externa, están en `docs/REVIEW_LOG.md`.
- **El producto no envía datos clínicos a servicios de IA:** no hace llamadas de IA ni de red durante la
  ejecución. Las notas son ficticias.
- **Cada afirmación comprobada:** cada métrica sale de código ejecutado y cada afirmación se verifica con una
  prueba o un script. Lo que produjo la IA no se aceptó como evidencia.

## 18. Mejoras posibles

1. Piloto supervisado con notas reales anonimizadas y doble anotación de una muestra (≥ 200 notas, *meta*).
2. Ampliar el léxico con lo que falle en el piloto (por ejemplo «glicada», «Pcte. masculino», «ensayos»),
   cada término con su prueba de regresión.
3. Un reconocedor de entidades (NER) local y opcional como segundo detector de datos personales, medido
   frente al detector actual de expresiones regulares.
4. Un YAML por protocolo con un motor compartido, más un validador de protocolos y pruebas de aceptación por
   protocolo.
5. Integración con la ficha clínica mediante un flujo anonimizado de solo lectura; inicio de sesión único
   (SSO) y roles en la app.

## Derechos

Código publicado solo para la evaluación del desafío. No tiene licencia de uso: todos los derechos
reservados. Los datos del desafío no forman parte del repositorio. Excepción: la tipografía de
`app/static/fonts/` conserva su propia licencia (SIL Open Font License 1.1, en `OFL.txt`).
