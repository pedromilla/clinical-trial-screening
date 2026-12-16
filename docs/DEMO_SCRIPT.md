# Guion de demostración (≈ 5 minutos) y preguntas de defensa

Preparación: `.venv\Scripts\python -m isec run` y luego `.venv\Scripts\python -m streamlit run app/Home.py`.
Navegador a 1440 px. Todos los datos son ficticios. Nunca mostrar `data/input/`.

| Min | Pantalla | Qué mostrar | Frase clave |
|---|---|---|---|
| 0:00 | — | **Problema** | «Un candidato que el filtro descarta nunca llega al médico. Por eso este asistente prefiere decir “revisar” antes que descartar sin evidencia.» |
| 0:30 | Resumen ejecutivo | 60 notas: 20 posibles candidatos, 12 por revisar, 28 no candidatos; 32 avisos; la revisión se reparte en 6 criterios | «Coordinación ve dónde se va el esfuerzo de revisión.» |
| 1:00 | Lista de trabajo → PAC-301 | **Nota ficticia y extracción**: los 7 criterios con su estado | «Cada estado es texto e ícono, nunca solo color.» |
| 1:40 | Ficha PAC-301 | **Evidencia textual**: cita literal frente a la lectura del motor; CIE-10 E11; el aviso de 39 palabras | «La cita es una subcadena exacta de la nota original; si no lo es, el criterio queda sin información.» |
| 2:20 | Ficha PAC-301 | **Resultado**: «Acepto evaluar» queda registrado con su hora; un segundo clic no duplica el evento | «La decisión siempre es del médico, y queda trazada.» |
| 2:50 | Ficha PAC-325 (NOTA-025, CA4) | **Caso que requiere revisión**: HbA1c sin información → `revisar`, prioridad alta, «Qué falta: HbA1c» | «La incertidumbre nunca se convierte en exclusión.» |
| 3:30 | Desempeño | **Frente al baseline**: 0/10 frente a 5/10 candidatos descartados; matrices; cobertura con su contrapeso | «La regla simple descarta por “Test de embarazo negativo”: no entiende la negación posterior.» |
| 4:10 | Desempeño → sondas | **Un error y su solución**: O01 «insulinoterapia» llevaba a `posible_candidato` en v1; v1.1 lo manda a `revisar` gracias a una salvaguarda por raíz léxica | «El 30/30 es plantillado; los errores reales salen de las sondas.» |
| 4:40 | Privacidad y auditoría | 20 datos personales ocultados, 410/410 citas válidas, 0 fugas, registro append-only | «Nada sale de la máquina: sin red y sin IA externa.» |

## Respuestas a las preguntas de defensa

**1. ¿Por qué esa arquitectura?** La comparación ponderada (STRATEGY §4) dio al enfoque híbrido determinista
4,70/5. Hay solo 30 etiquetas, toda cita debe ser literal, los datos no pueden salir y cada decisión debe
poder explicarse. Las reglas viven en un YAML que coordinación puede revisar.

**2. ¿Por qué no un Transformer?** Con 30 ejemplos etiquetados no se puede entrenar ni evaluar un Transformer de
forma honesta. Un Transformer no garantiza citas literales y agrega dependencias pesadas. Si en un piloto
aparece una brecha que las reglas no cubren, un NER local podría sumarse como extractor detrás del mismo
validador de citas (DEC-003).

**3. ¿Cómo controlas las negaciones?** Con disparadores previos y posteriores dentro de la cláusula («no usa»,
«test negativo»), conectores que cortan el alcance («niega hipoglicemias **con** insulina» no niega la
insulina), y con la doble negación («no ha suspendido») tratada como incierta. Lo cubren los casos C01–C32 y R03–R04.

**4. ¿Cómo verificas las citas?** Cada cita debe ser una subcadena exacta del texto original y no contener
datos personales ni placeholders. Si falla, el criterio se degrada a `sin_informacion` (410/410 válidas).

**5. ¿Cómo evitas descartar candidatos?** `no_candidato` exige evidencia válida y sin contradicción. Las
fechas imprecisas, los valores con operador, las metas terapéuticas, los antecedentes, los planes y las menciones de
terceros van a `revisar`. Resultado: 0/10 descartes erróneos, más 82 casos adversariales.

**6. ¿Cómo proteges los datos?** Los datos personales se ocultan antes del NLP; solo se guardan las citas validadas y nunca la
nota. Hay un escáner de fugas en todas las salidas y logs, filtro de logs, ninguna llamada de red y telemetría apagada.
Las entradas quedan fuera de git (solo su hash). La app nunca lee el paquete original.

**7. ¿Qué pasa si el NLP se equivoca?** El diseño hace que el error más probable (vocabulario desconocido) termine en
`revisar`, que es más carga pero no una pérdida. El médico ve la cita y puede descartar o aceptar evaluar; si cree que un
«No candidato» es un error, lo objeta y la ficha queda marcada como objetada en el registro. Cada error
nuevo se convierte en un caso de regresión. El riesgo residual es una exclusión expresada con palabras
desconocidas cuando además hay evidencia implícita en contra.

**8. ¿Cómo escalarías a múltiples protocolos?** Un YAML por protocolo (umbrales, léxico, supuestos, mapeo de
etiquetas) sobre el mismo motor. Un tipo de criterio nuevo requiere un extractor nuevo con sus pruebas, un
linter de protocolo y pruebas de aceptación por protocolo.

**9. ¿Qué haría falta para producción?** Un piloto supervisado con notas reales anonimizadas y doble anotación
(≥ 200 notas, meta), integración de solo lectura con la ficha clínica, SSO y roles, revisión legal
(Ley 21.719) y del comité de ética, monitoreo de la tasa de revisión y de las discrepancias del médico, y
versionado formal del protocolo.
