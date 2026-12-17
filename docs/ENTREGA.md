# Entrega del challenge (formulario)

| Campo | Qué poner |
|---|---|
| URL de repositorio | `https://github.com/pedromilla/clinical-trial-screening` (debe ser público o el evaluador no podrá abrirlo) |
| URL de demo desplegada | `https://clinical-trial-screening.streamlit.app/` (verificada el 2026-12-17 tras el rediseño DEC-027: 5 páginas sin errores, barra superior y tipografía servida desde la app; el formato de 375 px se probó en local; DEC-025) |
| Archivo ZIP | No es necesario si el repositorio es público |
| README: decisiones técnicas y uso de IA | El texto de abajo, listo para pegar |

## Texto para el campo «README: decisiones técnicas y uso de IA»

1. Arquitectura elegida y modelo de priorización
ISEC es un asistente local y determinista: oculta los datos personales antes de cualquier NLP, evalúa cada criterio de EST-01 con reglas y un léxico definidos en un YAML del protocolo (negación, incertidumbre, antecedentes, terceros, fechas como intervalos y valores con unidad) y valida que cada cita sea una subcadena literal de la nota. Un motor conservador decide: «no candidato» solo con evidencia válida; ante cualquier duda, «revisar». Elegí reglas por sobre modelos supervisados o LLM porque hay solo 30 notas etiquetadas, las citas deben ser literales, los datos no pueden salir del equipo y cada decisión debe explicarse (comparación ponderada: 4,70 de 5 frente a 3,30 de un LLM local). Priorización: primero los posibles candidatos; luego los casos por revisar, con prioridad alta si falta un solo criterio, media si faltan dos o hay contradicción y baja si faltan tres o más. El aviso al médico tiene como máximo 60 palabras, usa solo PAC-### y cada acción del médico queda en un registro append-only. Costo: $0 por nota, sin servicios pagados ni red; 0,6 s para 60 notas en CPU.
Supuestos principales: fecha de referencia 2026-12-16; límites inclusivos; insuficiencia renal grave = VFG < 30; una fecha de mes o año que cruza un umbral queda «sin información»; insulina suspendida, embarazo previo o estudio sin fecha de término quedan «sin información»; las menciones de familiares no se atribuyen al paciente.

2. Cómo validé los casos límite
Desarrollé las reglas solo con las 30 notas sin etiqueta y congelé la versión 1 en un commit antes de evaluar con las 30 etiquetadas. Resultado: 0 de 10 candidatos descartados (la regla simple de palabras clave descarta 5 de 10), macro-F1 1,00 frente a 0,39, 410/410 citas literales y 0 fugas de datos personales en las 10 notas que los traen. Ese 30/30 no es una validación, porque las notas comparten plantillas; por eso probé 82 casos sintéticos adversariales (negaciones como «no usa insulina» o «test de embarazo negativo», abreviaturas, fechas imprecisas, valores históricos, familiares, contradicciones) y 16 sondas con vocabulario nuevo: 11 pasan; las 5 que fallan dejan un criterio en «sin información» (cuatro terminan en «revisar») y ninguna descarta a un candidato. CA1–CA7 son pruebas automáticas (236 en verde). En el navegador se probó el registro de la decisión del médico, el bloqueo de eventos duplicados y la objeción a un «no candidato».

3. Herramientas de IA y qué corregí
Usé Claude Code como asistente de programación bajo mi dirección: redactó código, pruebas y documentos. Agentes revisores de IA de solo lectura hicieron cuatro revisiones independientes (datos, NLP clínico, privacidad, evaluación y UX); sus 9 hallazgos críticos y 9 altos se corrigieron y quedaron como pruebas de regresión. Ninguna cifra se aceptó sin código ejecutado. El producto no usa IA ni red al ejecutarse.
Lo que definí y decidí yo: las reglas de trabajo (privacidad primero, preferir «revisar», separar desarrollo y evaluación, congelar antes de evaluar); que el médico pueda objetar un «no candidato» con una etiqueta permanente; mantener la regla con negación posterior solo como análisis de sensibilidad; y una revisión final contra el enunciado oficial, que agregó el costo al README, corrigió la numeración de CA2 y CA3 y preparó la demostración de un error del asistente.
No hice correcciones a mano: todos los cambios de código, pruebas y documentos los hizo el asistente siguiendo mis instrucciones. Mi rol fue definir las reglas, tomar las decisiones y autorizar cada publicación.
