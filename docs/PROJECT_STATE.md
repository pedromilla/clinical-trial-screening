# Estado del proyecto ISEC

Actualizado: 2026-12-17. Para retomar: leer este archivo, `git log --oneline`, `git status` y `docs/DECISION_LOG.md`.

## Etapa actual
Etapas 0–9 cerradas. Revisión contra el enunciado oficial: R1–R8 y CA1–CA7 cumplidos. Repositorio público y demo
pública en https://clinical-trial-screening.streamlit.app/ con la instantánea de `demo/` (DEC-025). Revisión
externa contrastada y aplicada (DEC-026). App rediseñada en torno al médico tratante (DEC-027).

## Etapas completadas
| Etapa | Resultado | Commit |
|---|---|---|
| 0 Ecosistema | CLAUDE.md, 3 reglas, 5 skills, 5 agentes de solo lectura, attribution desactivada | `7e98651` |
| 1 Auditoría de datos | `DATA_AUDIT.md` + `scripts/profile_data.py` | `7b207c9` |
| 2 Estrategia | MECE, FODA/TOWS, comparación ponderada, escenarios A–D; `ARCHITECTURE.md`, `DECISION_LOG.md` | `94734e4` |
| 3–4 NLP y motor | Paquete `src/isec/`, protocolo YAML, avisos, auditoría SQLite; v1 congelado | `c6bb0ad` |
| R2 + v1.1 | 14 hallazgos NLP + privacidad corregidos, casos R01–R20 | `e4b0842` |
| 5 Evaluación | `VALIDATION_REPORT.md`, `reports/metrics_v1*.json`, sondas v1/v1.1 | `4cd0cdf` |
| 6 App | 5 pantallas Streamlit verificadas en el navegador a 1440 px; mejoras de R4 | `4cd0cdf` |
| 7–9 Calidad y docs | README (18 secciones), MODEL_CARD, DEMO_SCRIPT, REVIEW_LOG, R3 y R4 consolidadas | `4cd0cdf` |
| DEC-021 | El médico puede objetar un `no_candidato`; etiqueta permanente «objetado por el médico»; migración del registro a esquema v1 | `a4ada4b` |
| Enunciado oficial | Costo en el README, CA2/CA3 con numeración oficial, sonda O01 para la defensa | `6567519` |
| DEC-025 | Repositorio y demo públicos; modo demo con instantánea protegida | `bcf8a1e` |
| DEC-026 | Revisión externa: exportador estricto, revisores sin terminal, enlace a la demo, derechos reservados | `5e0f12d` |
| DEC-027 | App centrada en el médico: «Mis pacientes» de inicio, «Panel del estudio» aparte, guía con glosario, paleta institucional claro/oscuro, barra superior con el nombre del proyecto, fuente local | `9758292`, `80fd736` |

## Decisiones relevantes
DEC-001 arquitectura híbrida determinista · DEC-004 separación dev/test y congelamiento · DEC-013 métrica principal =
descartes erróneos · DEC-018 minimización (no se persiste texto) · DEC-019 v1.1 post hoc · DEC-020 decisión del médico arriba y sin duplicados · DEC-021 objeción del médico a `no_candidato` · DEC-025 demo pública · DEC-026 revisión externa · DEC-022 negación posterior solo como sensibilidad · DEC-023 README en español · DEC-024 numeración oficial de CA.

## Pruebas ejecutadas (última corrida)
- `pytest`: 236 passed (unitarias, 82 adversariales, aceptación CA1–CA7, privacidad, instantánea de la demo,
  exportador, tema y vocabulario de la app). Sin el paquete: 223 passed y 13 skipped.
- Pipeline: 60 notas → 20 posibles candidatos / 12 revisar / 28 no candidatos; 32 avisos (máx. 39 palabras); 0 fugas; 410/410 citas válidas.
- Evaluación (30 etiquetadas): 0/10 descartes erróneos frente a 5/10 del baseline; macro-F1 1,00 frente a 0,39.
- Sondas fuera de vocabulario: 11/16 en v1.1 (5 fallas hacia el lado seguro).
- Demo pública tras publicar DEC-027 (2026-12-17): 5 páginas sin errores, barra superior y fuente servida desde la app.
- App (DEC-027): las 5 páginas cargan sin excepciones en modo claro, oscuro, a 375 px y en modo demo; marcar como
  visto, el bloqueo de duplicados y la objeción se verificaron en el navegador (registro local restaurado después).
  Las 4 fuentes se sirven desde localhost; ninguna solicitud sale a otro dominio.

## Problemas pendientes
1. Riesgo residual de PII: nombre de un pariente en minúscula sin disparador.
2. Léxico: «glicada», «Pcte. masculino», «ensayos», «cursando N semanas» (sondas O03, O04, O06, O07).
(Los pendientes de R4 «criterios compactos» y «Abrir ficha», y el filtro que ocultaba los objetados, quedan
resueltos por DEC-027: chips por criterio, ficha desplegable y todos los pacientes en la lista.)

## Próximo paso
Ensayar la demo con el guion actualizado y la pregunta del Build Day (`DEMO_SCRIPT.md`); luego, los pendientes 1–2.
Cualquier push requiere autorización explícita del usuario.
