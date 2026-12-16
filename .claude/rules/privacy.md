# Privacidad y manejo de datos (aplica a todo el repositorio y a la conversación)

- `data/input/` es de solo lectura y está fuera de git. Nunca modificar, copiar ni versionar
  esos archivos; se versiona solo su manifiesto de hashes.
- El texto original solo existe en memoria durante `pipeline.run`; lo persistido es texto protegido.
- Redacción antes de NLP: nombres, RUT/RUN, teléfonos, correos y cualquier identificador personal
  detectado. Placeholders fijos (`[NOMBRE]`, `[RUT]`, `[TELEFONO]`, `[CORREO]`), nunca valores.
- Logs: solo IDs (`NOTA-###`, `PAC-###`), estados y conteos. Nunca texto de notas ni PII.
- Reportes y respuestas de agentes: conteos agregados de PII; jamás reproducir valores, ni
  enmascarados parcialmente.
- Sin llamadas de red en el paquete ni en la app (la prueba `test_no_network_imports` lo verifica).
- Toda salida nueva (archivo, vista, aviso) se agrega al escáner `tests/test_privacy.py`.
