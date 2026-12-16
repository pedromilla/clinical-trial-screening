---
paths:
  - "src/isec/**"
  - "config/**"
  - "app/**"
  - "docs/**"
  - "README.md"
---
# Seguridad clínica y límites de interpretación

- No agregar criterios, umbrales ni fórmulas clínicas fuera de `criterios_EST-01.md` (por ejemplo,
  no estimar VFG desde creatinina ni convertir HbA1c de mmol/mol). Si falta el dato: `sin_informacion`.
- Condición histórica ≠ condición actual. Uso pasado o suspendido de insulina, embarazo previo o
  estudio terminado se evalúan con su fecha; sin fecha suficiente → `sin_informacion`.
- Fecha con granularidad de mes o año: evaluar el intervalo completo; si el intervalo cruza el
  umbral, el criterio queda `sin_informacion` con motivo «fecha imprecisa».
- Contradicción entre frases sobre un mismo criterio → `sin_informacion` + bandera `contradiction`.
- Textos de UI, avisos y documentos: «preevaluación», «posible candidato», «requiere revisión
  médica». Prohibido «diagnóstico», «apto», «elegible confirmado», «validado clínicamente».
- La decisión siempre corresponde al médico; el sistema nunca contacta pacientes.
