# Registro de decisiones (no reabrir sin evidencia nueva)

| ID | Fecha | Decisión | Alternativas descartadas | Motivo |
|---|---|---|---|---|
| DEC-001 | 2026-12-16 | Arquitectura híbrida determinista (extracción + patrones + reglas) | Supervisado, Transformer, LLM local, LLM externo | Puntaje 4,70/5 (STRATEGY §4); 30 etiquetas no sostienen entrenamiento; R2 y R4 |
| DEC-002 | 2026-12-16 | Cuatro estados por criterio: `cumple`, `no_cumple`, `sin_informacion`, `no_aplica` (solo embarazo) | Forzar 3 estados | El protocolo define «no aplica» para hombre o > 50 años; las etiquetas lo usan 22 veces |
| DEC-003 | 2026-12-16 | Sin LLM en el flujo principal; uno local podría sumarse como extractor opcional detrás del validador | LLM como decisor | Ningún generativo decide; no mejora lo medible aquí |
| DEC-004 | 2026-12-16 | Dev = 30 notas sin etiqueta; test = 30 etiquetadas; congelar v1 con commit antes de medir | Ajustar sobre las 30 etiquetadas | Evitar leakage y sobreajuste |
| DEC-005 | 2026-12-16 | Fechas imprecisas (mes, año) se evalúan como intervalo; si cruzan el umbral → `sin_informacion` + bandera | Asumir día 1 o día 15 | Conservador: la incertidumbre va a revisión, nunca a exclusión |
| DEC-006 | 2026-12-16 | Umbrales contra la fecha de referencia del protocolo (2026-12-16); expresiones relativas («hace N») contra la fecha del control | Usar fecha del sistema | El protocolo fija la fecha; reproducibilidad |
| DEC-007 | 2026-12-16 | Lista de medicamentos sin insulina = evidencia de no uso (bandera `implicit_med_list`) | Exigir negación explícita | El protocolo lo indica: «una lista de medicamentos con o sin insulina» |
| DEC-008 | 2026-12-16 | Insulina suspendida/histórica → `sin_informacion` | Tratar como no uso | El protocolo no define período de lavado; histórico ≠ actual |
| DEC-009 | 2026-12-16 | No estimar VFG desde creatinina ni convertir HbA1c mmol/mol | Fórmulas CKD-EPI / IFCC→NGSP | Serían reglas clínicas fuera del protocolo |
| DEC-010 | 2026-12-16 | HbA1c sin «%» se acepta si está en rango plausible 3–20 (bandera `unit_inferred`) | Rechazar todo valor sin unidad | El protocolo da «hemoglobina glicosilada 8,4» como ejemplo válido |
| DEC-011 | 2026-12-16 | Mención de DM2 afirmada → CIE-10 E11 a nivel de evaluación; no confirma otros criterios | Inferir E11 de HbA1c alta | Normalización diagnóstica ≠ elegibilidad |
| DEC-012 | 2026-12-16 | Baseline: palabras clave + negación («no», «sin», «niega») en cualquier posición previa de la misma oración, sin números ni fechas. La sensibilidad a la negación posterior se informa aparte (VALIDATION_REPORT §3) | Baseline sin negación (hombre de paja) | No debilitar artificialmente la referencia |
| DEC-013 | 2026-12-16 | Métrica principal: descartes erróneos de candidatos y recall de no descarte, con carga de revisión como contrapeso | Accuracy o macro-F1 como principal | El error irreversible es que el médico nunca vea al candidato |
| DEC-014 | 2026-12-16 | Persistencia de acciones del médico en SQLite local, motivos de descarte de lista cerrada (sin texto libre) | CSV, base remota, texto libre | Simple, transaccional, local; el texto libre podría introducir PII |
| DEC-015 | 2026-12-16 | `data/input/` y salidas por nota fuera de git; se versiona el manifiesto de hashes y métricas agregadas | Versionar datos | Privacidad y política del desafío |
| DEC-016 | 2026-12-16 | Subagentes del proyecto en `.claude/agents/`; en la sesión de construcción se ejecutaron con el agente genérico cargando el mismo archivo y modelo | Esperar reinicio de sesión | Claude Code registra agentes nuevos al iniciar sesión |
| DEC-017 | 2026-12-16 | Aviso solo para `posible_candidato` y `revisar`; nunca para `no_candidato` | Avisar todo | El aviso es «de un posible candidato» (R5); reduce ruido al médico |
| DEC-018 | 2026-12-16 | Minimización: no se persiste el texto original ni el protegido; solo citas validadas, estados y valores extraídos | Guardar el texto protegido para auditoría | El detector de PII es heurístico; lo que no se guarda no puede filtrarse (hallazgo de privacidad en R2, CA2) |
| DEC-019 | 2026-12-16 | v1.1 corrige 14 hallazgos NLP + 4 de privacidad + sondas O01/O12/O14; sus métricas sobre las 30 etiquetadas se informan como post hoc | Reemplazar silenciosamente v1 | Transparencia metodológica: v1 congelado sigue siendo la referencia de evaluación |
| DEC-020 | 2026-12-16 | Ficha: la decisión del médico va arriba de la evidencia; los clics repetidos no crean eventos duplicados; el motivo de descarte es opcional y parte vacío | Botones al final; motivo preseleccionado | R4: la acción principal quedaba fuera de pantalla y el registro podía atribuir un motivo no elegido |
| DEC-021 | 2026-12-16 | `no_candidato` no genera aviso ni botones de decisión en esta versión (pendiente de confirmar con el usuario) | Permitir «Discrepo» del médico | Regla R5 tal como está escrita; la objeción del médico es una decisión de dominio |
