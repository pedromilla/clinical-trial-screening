---
paths:
  - "src/**/*.py"
  - "app/**/*.py"
  - "tests/**/*.py"
---
# Calidad y arquitectura Python

- `src/isec/` no importa `streamlit`, `plotly` ni nada de `app/`. La app depende del paquete, nunca
  al revés.
- `engine.py` recibe resultados de criterios y el protocolo; no hace NLP ni lee archivos.
- Extractores puros: texto protegido → `CriterionResult`. Sin estado global ni efectos secundarios.
- Umbrales, fechas y vocabulario del protocolo viven en `config/protocols/*.yaml`.
- Modelos de salida con pydantic; validar al construir, no después.
- Excepciones específicas; nunca `except Exception: pass`. Un error en una nota marca esa nota
  como `revisar` con motivo y no detiene el lote.
- Cada función pública con docstring de una línea y tipos. Sin código muerto ni prints de depuración.
- Toda regla nueva lleva su prueba (unit) y, si toca decisiones, un caso adversarial sintético.
