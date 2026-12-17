# CLAUDE.md — ISEC (Inteligencia para la Selección en Ensayos Clínicos)

**Spec:** prompt CRTF del desafío (Problema 3). Estado vivo: `docs/PROJECT_STATE.md`.
Decisiones cerradas: `docs/DECISION_LOG.md` (no reabrir sin evidencia nueva).

## Propósito
Preevaluar notas clínicas ficticias contra el estudio EST-01 y avisar al médico tratante de un
posible candidato, con evidencia textual literal. Apoya al médico; nunca decide por él.

## Arquitectura (resumen; detalle en `docs/ARCHITECTURE.md`)
- `src/isec/` paquete Python, sin dependencias de UI:
  ingesta y esquema → privacidad (PII) → texto/segmentación → extractores por criterio
  (negación y temporalidad) → validación de citas → motor de decisión → avisos → auditoría.
- `config/protocols/EST-01.yaml`: criterios, umbrales, fecha de referencia y mapeo de etiquetas.
  El motor lee el protocolo; ningún umbral clínico va escrito en el código.
- `app/`: Streamlit + Plotly; solo lee salidas protegidas de `data/output/` y escribe acciones del
  médico en `data/runtime/` (SQLite).
- `src/isec/baseline.py`: regla de palabras clave usada solo para comparación.

## Reglas de negocio invariables
1. Estados por criterio: `cumple`, `no_cumple`, `sin_informacion`; `no_aplica` solo para embarazo
   (hombre o > 50 años, según el protocolo). En exclusiones `cumple` = la exclusión está presente.
2. Resultado: `no_candidato` solo con evidencia válida de una inclusión incumplida o una exclusión
   presente; `revisar` ante falta de dato, ambigüedad o contradicción; `posible_candidato` solo si
   todo está acreditado. La incertidumbre nunca se convierte en exclusión.
3. Toda cita es subcadena literal de la nota original y no contiene PII; si no, el criterio queda
   `sin_informacion`.
4. Aviso ≤ 60 palabras, solo `PAC-###`; se registra vio / aceptó evaluar / descartó. Nunca contactar
   al paciente.
5. Fecha de referencia del protocolo: 2026-12-16 (en el YAML, no en el código).

## Privacidad (detalle en `.claude/rules/privacy.md` y skill `privacy-by-design`)
- Redactar PII antes de cualquier NLP. Ninguna PII en salidas, logs, reportes, avisos ni conversación.
- Sin servicios externos de IA ni llamadas de red en tiempo de ejecución.
- `data/input/` es de solo lectura y no se versiona; se versionan sus hashes (`inputs_sha256` en `demo/output/run_manifest.json`).

## Evaluación (detalle en skill `model-evaluation`)
- Desarrollo de reglas con las 30 notas SIN etiqueta (dev). Las 30 etiquetadas (test) solo evalúan.
- v1 se congela con un commit antes de la primera evaluación; correcciones posteriores se reportan
  como v2 «post hoc», nunca como validación independiente.
- Prohibido usar etiquetas o IDs de nota dentro de la lógica de predicción.

## Convenciones de código
- Código, nombres y commits en inglés; UI, README y documentos operativos en español de Chile (DEC-023).
- Python 3.11, tipado, funciones pequeñas, pydantic para modelos de salida.
- Commits Conventional Commits, sin atribución automática (ver `.claude/settings.json`); el autor
  es el propietario del repo. Sin push sin autorización explícita.

## Pruebas
- `pytest` con marcas: unit, integration, acceptance (CA1–CA7), adversarial (notas sintéticas
  en `tests/fixtures/`, nunca mezcladas con el paquete original).
- Un hito se cierra con tests en verde y `docs/PROJECT_STATE.md` actualizado.

## Orquestación y contexto
- Agente principal consolida; subagentes de `.claude/agents/` son de solo lectura y responden en
  formato compacto (hallazgo, evidencia, severidad, impacto, recomendación, CA).
- Revisiones: R1 data-auditor + clinical-nlp-reviewer (antes de implementar); R2 nlp + privacidad
  (tras el motor); R3 evaluación + privacidad (tras evaluar); R4 UX (tras la app).
- No pegar notas completas ni archivos completos; verificar con scripts de una línea.
- Skills: `data-audit`, `clinical-nlp`, `privacy-by-design`, `model-evaluation`, `clinical-ux`.

## Comandos frecuentes
```powershell
.venv\Scripts\python -m isec run        # pipeline completo → data/output/
.venv\Scripts\python -m pytest -q       # todas las pruebas
.venv\Scripts\streamlit run app/Home.py --server.address localhost # aplicación
```

## Estado (≤ 10 líneas, actualizar al cerrar cada hito)
- 2026-12-16 Hito 0: ecosistema de agentes y estructura creados.
- Hitos 1–4: auditoría, estrategia, motor v1 congelado (`c6bb0ad`), v1.1 tras R2 (`e4b0842`).
- Hitos 5–9: evaluación (0/10 descartes vs 5/10 baseline), app de 5 pantallas, R3/R4, README y docs.
- DEC-021: el médico puede objetar un `no_candidato`; etiqueta permanente «objetado por el médico».
- DEC-022 baseline solo como sensibilidad; DEC-024 CA2 = citas y CA3 = datos personales (enunciado oficial).
- Revisado contra el enunciado oficial: 100 % de lo mínimo.
- DEC-025: repositorio y demo públicos (https://clinical-trial-screening.streamlit.app/, instantánea en `demo/`).
- DEC-026: revisión externa aplicada (exportador estricto, revisores sin terminal).
- DEC-027: app centrada en el médico («Mis pacientes» de inicio), paleta institucional claro/oscuro, fuente local. 236 pruebas.
- Detalle vivo en `docs/PROJECT_STATE.md`; revisiones en `docs/REVIEW_LOG.md`.
