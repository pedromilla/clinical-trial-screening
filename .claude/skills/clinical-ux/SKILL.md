---
name: clinical-ux
description: Diseño UX/UI de la app Streamlit para médicos tratantes y coordinación de estudios - diseño por tareas, jerarquía de información, dashboard ejecutivo, lista de trabajo, ficha de evidencia por criterio, accesibilidad (contraste, estados con texto e ícono además de color), lenguaje no autoritativo y presentación ejecutiva. Usar al crear o modificar app/ o los gráficos Plotly; no para métricas (model-evaluation).
---
# clinical-ux

## Tareas que la UI debe resolver en segundos
1. Coordinación: ¿cuántos posibles candidatos hay y dónde se concentra la revisión?
2. Médico: ¿qué paciente debo mirar primero y qué falta para decidir?
3. Médico: ¿en qué frase exacta se apoya cada estado?
4. Evaluador: ¿el asistente es más seguro que la regla simple y dónde se equivoca?

## Jerarquía
- Arriba: advertencia fija «Preevaluación sobre datos ficticios; la decisión es del médico».
- Luego resultado preliminar (texto + ícono + color), después lo pendiente, luego la evidencia.
- Separar visualmente «Evidencia extraída (cita literal)» de «Conclusión del motor».

## Visual
- Paleta sobria: neutros + un acento; estados: posible candidato (verde), revisar (ámbar),
  no candidato (gris/rojo apagado). Siempre con etiqueta de texto; contraste ≥ 4.5:1.
- Gráficos: barras horizontales ordenadas, sin 3D, sin tortas de más de 3 partes, títulos que
  digan la conclusión, ejes con unidad, sin leyendas innecesarias.
- Tablas: pocas columnas, código PAC primero, estados como texto, filtros arriba.
- Números grandes solo para 3–5 KPI; nada de tarjetas decorativas.

## Lenguaje
- «Posible candidato», «Revisar», «No candidato (preliminar)». Nunca «apto» ni «diagnóstico».
- Botones del médico: «Marcar como visto», «Acepto evaluar», «Descartar» (con motivo opcional).
- Nunca mostrar nombre, RUT, teléfono ni correo; solo `PAC-###`.
