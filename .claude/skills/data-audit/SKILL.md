---
name: data-audit
description: Auditoría de un paquete de datos de entrada antes de modelar - inventario de archivos (formato, codificación, separador, tamaño, hash), perfilamiento de columnas, validación de esquema, relaciones entre notas, pacientes y etiquetas, duplicados, ausentes y anomalías, y documentación en docs/DATA_AUDIT.md. Usar al recibir datos nuevos, al cambiar el paquete o cuando una métrica sorprende; no para extraer criterios (clinical-nlp) ni para evaluar modelos (model-evaluation).
---
# data-audit

## Procedimiento
1. **Inventario físico** (no suponer): por archivo → nombre, extensión real (`file`), bytes, BOM,
   fin de línea, codificación, separador, filas, columnas, SHA-256. Registrar archivos ausentes.
2. **Esquema**: tipos inferidos vs esperados, cardinalidad, nulos, valores fuera de dominio
   (p. ej. códigos N°231), patrones de ID (`NOTA-###`, `PAC-###`, `MED-##`).
3. **Relaciones**: unicidad de claves, cobertura notas↔etiquetas, pacientes con varias notas,
   etiquetas huérfanas, coherencia entre columnas estructuradas y texto (sexo, edad).
4. **Texto libre** (solo agregados): longitud en palabras, plantillas de frase con números
   enmascarados, abreviaturas, expresiones temporales, negaciones, unidades.
5. **Etiquetas**: distribución por resultado y por criterio, vocabulario real vs vocabulario del
   sistema, consistencia lógica (resultado derivable desde los criterios según el protocolo).
6. **Criterios**: tabla normalizada (id, tipo, condición lógica, unidad, regla temporal, estado
   cuando falta dato, expresiones equivalentes) sin inventar criterios.

## Reglas
- Nunca imprimir notas completas ni PII; para inspeccionar estructura, enmascarar letras y dígitos.
- Contrastar cada cifra del enunciado con la inspección y registrar diferencias.
- Cada problema: evidencia (conteo o ID), severidad, implicancia para el modelamiento.
- Salida: `docs/DATA_AUDIT.md` con resumen ejecutivo, inventario, calidad, distribuciones,
  relaciones, problemas, riesgos, implicancias y recomendaciones.
