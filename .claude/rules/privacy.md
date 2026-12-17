# Privacidad y manejo de datos (aplica a todo el repositorio y a la conversación)

- `data/input/` es de solo lectura y está fuera de git. Nunca modificar, copiar ni versionar
  esos archivos; se versiona solo su manifiesto de hashes.
- El texto original y el texto protegido de cada nota solo existen en memoria durante `pipeline.run`.
  Ningún texto completo de nota se persiste: solo citas validadas, valores extraídos, estados y
  metadatos mínimos (IDs, versión, conteos). `protected_text` se excluye al serializar (DEC-018).
- Ningún agente lee `data/input/notas_clinicas.csv` con herramientas de lectura (bloqueado en
  `.claude/settings.json`): las notas se procesan con código que entrega solo agregados.
- Redacción antes de NLP: nombres, RUT/RUN, teléfonos, correos y cualquier identificador personal
  detectado. Placeholders fijos (`[NOMBRE]`, `[RUT]`, `[TELEFONO]`, `[CORREO]`), nunca valores.
- Logs: solo IDs (`NOTA-###`, `PAC-###`), estados y conteos. Nunca texto de notas ni PII.
- Reportes y respuestas de agentes: conteos agregados de PII; jamás reproducir valores, ni
  enmascarados parcialmente.
- Sin llamadas de red en el paquete ni en la app (la prueba `test_no_network_imports` lo verifica).
- Toda salida nueva (archivo, vista, aviso) se agrega al escáner `tests/test_privacy.py`.
