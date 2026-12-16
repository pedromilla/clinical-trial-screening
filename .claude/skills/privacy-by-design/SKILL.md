---
name: privacy-by-design
description: Privacidad desde el diseño para texto clínico - detección y redacción de PII (nombres, RUT/RUN, teléfonos, correos, otros identificadores), manejo del texto original en memoria, validación de salidas, pruebas de fuga en archivos, logs, avisos y vistas, y ausencia de llamadas de red. Usar al tocar src/isec/privacy.py, cualquier salida persistida, logs, la app o los reportes; no para la extracción clínica (clinical-nlp).
---
# privacy-by-design

## Detección
- Patrones: correo, teléfono chileno (+56, 9 dígitos, con o sin espacios), RUT/RUN con o sin
  puntos y con DV 0-9/K (no exigir DV válido: los ficticios son inválidos a propósito).
- Nombres: segmentos con disparador («Datos de contacto:», «Nombre:», «Sr./Sra.», «paciente
  <Nombre Apellido>») y secuencias de ≥ 2 palabras capitalizadas fuera del léxico clínico permitido.
- Preferir falsos positivos (redactar de más) a falsos negativos; medir ambos con fixtures sintéticos.

## Redacción
- Reemplazar por placeholders fijos y registrar solo tipo y conteo por nota.
- Extraer evidencia solo desde el texto protegido; si una cita toca un placeholder, se rechaza
  (no está literal en el original) y el criterio queda `sin_informacion`.

## Validación de salidas
- Escáner de fuga: (a) los valores PII detectados en memoria no aparecen en ninguna salida;
  (b) los patrones de correo, teléfono y RUT no aparecen en salidas; (c) el texto original no se
  persiste.
- Cubrir: JSON/CSV de `data/output/`, SQLite de auditoría, logs, avisos, reportes en `docs/`.
- Prueba estática: el paquete y la app no importan `requests`, `urllib.request`, `httpx`, `socket`.

## Reportar
- Solo agregados: notas con PII, entidades por tipo, pruebas ejecutadas y resultado.
