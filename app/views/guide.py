"""Guía rápida: cómo usar la app, cómo leer cada gráfico y tabla, y glosario."""
from __future__ import annotations

import streamlit as st

from common import page_header, protocol
from theme import chip

page_header("Guía rápida", "Qué hacer en cada pantalla, cómo leer los gráficos y qué significa cada término")
P = protocol()
INC = ", ".join(c.display for c in P.criteria if c.type == "inclusion")
EXC = ", ".join(c.display for c in P.criteria if c.type == "exclusion")

st.markdown(
    "Esta herramienta hace una **preevaluación** de notas clínicas ficticias contra el estudio EST-01 y avisa al médico "
    "tratante cuando un paciente podría ser candidato. Cada estado se apoya en una **cita literal** de la nota. "
    "La decisión siempre es del médico; la app nunca contacta pacientes.")

left, right = st.columns(2, gap="large")
with left:
    st.subheader("Médico tratante · Mis pacientes")
    st.markdown("""
1. **Elige tu código** (MED-01 a MED-06) arriba de la página. El número entre paréntesis indica tus avisos pendientes.
2. **Lee la lista de arriba hacia abajo.** Primero los avisos pendientes (posibles candidatos y luego casos por revisar
   con menos datos faltantes), después los vistos, los ya decididos y al final los no candidatos.
3. **Despliega un paciente** para ver:
   - *Resumen y decisión*: conclusión del motor, los 7 criterios y qué falta para decidir.
   - *Citas literales*: la frase exacta de la nota que respalda cada estado.
   - *Historial*: las acciones ya registradas.
4. **Registra tu decisión** en el mismo panel: *Marcar como visto*, *Acepto evaluar* o *Descartar* (con motivo opcional).
   En un «No candidato» puedes *Objetar* el descarte; la ficha queda marcada como **objetada por el médico**.
5. **Sigue tu avance** en *Resumen de mis pacientes* y filtra por *Pendientes*, *Revisados* o *Sin aviso*.
""")
with right:
    st.subheader("Panel del estudio")
    st.caption("Vista global de todos los médicos, para coordinación y evaluadores.")
    st.markdown("""
- **Resumen ejecutivo**: cuántas notas llegan al médico, el resultado por médico, qué criterios frenan y cómo avanzan los
  avisos.
- **Desempeño del modelo**: comparación con la regla simple de palabras clave (baseline) en las 30 notas etiquetadas:
  candidatos perdidos, métricas de calidad, matrices de confusión, errores y sondas sintéticas.
- **Privacidad y auditoría**: datos personales ocultados, escaneo de fugas, pruebas automatizadas y registro de avisos.
""")
    st.subheader("Modo claro u oscuro")
    st.markdown("Por defecto la app sigue el tema de tu sistema. Para cambiarlo, abre el menú **⋮** (arriba a la derecha) "
                "y elige **Light** (claro), **Dark** (oscuro) o **System** (el de tu equipo).")

st.subheader("Cómo leer los colores")
st.caption("El color nunca va solo: siempre lo acompaña un texto, un símbolo o un número.")
c1, c2, c3 = st.columns(3, gap="large")
with c1:
    st.markdown("**Resultado del motor**")
    st.markdown(chip("✔ Posible candidato", "ok") + chip("? Revisar", "warn") + chip("– No candidato (preliminar)", "neutral"),
                unsafe_allow_html=True)
    st.caption("Lo que propone el motor. Verde = todo acreditado; ámbar = falta un dato o hay ambigüedad; gris = evidencia "
               "válida de que no cumple.")
with c2:
    st.markdown("**Cada criterio**")
    st.markdown(chip("✔ a favor del ingreso", "ok") + chip("✖ en contra (descarta)", "neutral") + chip("? falta el dato", "warn")
                + chip("– no aplica", "na"), unsafe_allow_html=True)
    st.caption("En exclusiones, ✔ significa «exclusión descartada» y ✖ «exclusión presente».")
with c3:
    st.markdown("**Lo que hizo el médico y alertas**")
    st.markdown(chip("Pendiente", "pending", solid=True) + chip("Visto", "seen", solid=True)
                + chip("Acepta evaluar", "accepted", solid=True) + chip("Descartado", "discarded", solid=True)
                + chip("✖ Error crítico", "red", solid=True), unsafe_allow_html=True)
    st.caption("Azules y morado = acciones del médico (nunca se confunden con el resultado del motor). Rojo = error grave: "
               "candidato descartado por error o fuga de datos.")

st.subheader("Cómo leer cada gráfico y tabla")
st.markdown("""
| Gráfico o tabla | Dónde | Cómo leerlo |
|---|---|---|
| Barra segmentada de resultados | Mis pacientes, Resumen ejecutivo | Un total partido en tramos; el número dentro es la cantidad. Más verde = más posibles candidatos. |
| Qué frena a mis pacientes / La revisión se concentra en… | Mis pacientes, Resumen ejecutivo | Una barra por criterio. Ámbar: falta el dato (se resuelve revisando la ficha). Gris: el criterio descarta. La más larga es la que más pesa. |
| Avance de revisión | Mis pacientes, Resumen ejecutivo | Tus avisos por estado: pendiente, visto, acepta evaluar, descartado. Objetivo: que el gris claro (pendiente) desaparezca. |
| Resumen de mis pacientes | Mis pacientes | Una fila por paciente y una celda de color por criterio (✔ ✖ ? –). «Revisión» separa pendientes de revisados. |
| Resultado por médico | Resumen ejecutivo | Una fila por médico; el tramo ámbar es su carga de revisión. |
| Candidatos descartados por error | Desempeño | Un cuadrado por candidato real. Rojo con ✖ = el modelo lo habría perdido. |
| Comparación de métricas | Desempeño | Punto azul = asistente; morado = regla. Más a la derecha es mejor (salvo el contrapeso, donde más bajo es menos carga). |
| Matrices de confusión | Desempeño | Filas = etiqueta real; columnas = predicción. La diagonal son aciertos; el recuadro rojo es el error más grave. |
| Escaneo de fugas | Privacidad | Una fila por archivo y una columna por patrón. Verde = 0; rojo = fuga. |
| Pruebas automatizadas | Privacidad | Pruebas que pasaron (verde) o fallaron (rojo) por grupo. |

En cada título con el ícono **?** hay una ayuda corta de lectura. Al pasar el cursor sobre un gráfico aparece el detalle.
""")

st.subheader("Glosario")
GLOSSARY = {
    "Preevaluación": "Lectura automática de la nota contra los criterios del estudio. No es una decisión ni un diagnóstico.",
    "Posible candidato": "Todos los criterios están acreditados con evidencia. Requiere revisión médica antes de decidir.",
    "Revisar": "Falta un dato, hay ambigüedad o evidencia contradictoria. La incertidumbre nunca se convierte en exclusión.",
    "No candidato (preliminar)": "Hay evidencia válida de una inclusión incumplida o de una exclusión presente. No genera aviso, "
                                 "pero el médico puede objetarlo.",
    "Objetado por el médico": "El médico registró desacuerdo con un «No candidato». El resultado del motor no cambia y la etiqueta "
                              "queda visible.",
    "Criterio de inclusión": f"Condición que el paciente debe cumplir: {INC}.",
    "Criterio de exclusión": f"Condición que impide el ingreso: {EXC}.",
    "Sin información": "La nota no trae el dato o no es concluyente; queda pendiente para el médico.",
    "No aplica": "Solo para embarazo: hombre o mayor de 50 años, según el protocolo.",
    "Cita literal": "Frase copiada tal cual de la nota (sin datos personales) que respalda el estado de un criterio.",
    "Conclusión del motor": "Resumen en palabras del resultado y de los criterios que lo explican.",
    "Aviso": "Mensaje de hasta 60 palabras al médico tratante, solo con el código PAC-###. Estados: pendiente, visto, acepta "
             "evaluar, descartado.",
    "Prioridad": "Orden dentro de «Revisar»: alta cuando falta un solo dato.",
    "PAC-### · NOTA-### · MED-##": "Códigos ficticios de paciente, nota y médico. La app nunca muestra nombres ni contactos.",
    "Baseline (regla de palabras clave)": "Regla simple sin negación ni fechas, usada solo para comparar.",
    "Falso descarte": "Candidato real que el modelo marcó como no candidato: el error más grave, porque nunca llega al médico.",
    "Candidatos no descartados": "Porcentaje de candidatos reales que siguen llegando al médico (métrica principal).",
    "Exactitud y macro-F1": "Exactitud: porcentaje de notas con el resultado correcto. Macro-F1: promedio del equilibrio entre "
                            "precisión y recall de las 3 clases.",
    "Intervalo de Wilson 95 %": "Rango plausible de una proporción con pocos casos; con n = 30 es ancho.",
    "Matriz de confusión": "Tabla que cruza la etiqueta real con la predicción; muestra qué errores comete cada modelo.",
    "Sonda sintética": "Nota inventada con redacción nueva para probar el asistente fuera del paquete; no es un dato real.",
    "Datos personales (PII)": "Nombre, RUT, teléfono o correo. Se reemplazan por [NOMBRE], [RUT], [TELEFONO] o [CORREO] antes "
                              "de analizar.",
    "Fuga": "Dato personal que aparece en un archivo guardado. El objetivo es cero.",
    "Registro de auditoría": "Historial solo de anexar con cada aviso y acción del médico: fecha, códigos y estado, sin texto clínico.",
    "HbA1c · VFG · CIE-10 E11": "Hemoglobina glicosilada · velocidad de filtración glomerular · código de diabetes mellitus tipo 2.",
    "Fecha de referencia": f"Fecha del protocolo ({P.reference_date.isoformat()}) contra la que se calculan edades y plazos.",
    "Demo pública": "Versión en línea con resultados precalculados; las decisiones registradas se borran al reiniciar la app.",
}
g1, g2 = st.columns(2, gap="large")
items = list(GLOSSARY.items())
half = (len(items) + 1) // 2
for col, chunk in ((g1, items[:half]), (g2, items[half:])):
    with col:
        st.markdown("\n".join(f"- **{term}**: {text}" for term, text in chunk))
