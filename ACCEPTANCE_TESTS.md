# Criterios de aceptación técnicos

## Generación
- La CLI rechaza complejidad o unidad ausentes.
- Puede generar con OpenAI, gateway PwC o FakeLLMProvider.
- La generación puede reanudarse desde blueprint válido.
- La misma seed mantiene asignaciones determinísticas.

## Estructura
- ZIP con `manifest.xml` y las cuatro capas exactas.
- No hay archivos fuera de las rutas permitidas.
- Nomenclatura válida en el 100 % de los artefactos.

## Coherencia
- Todo COPY existe.
- Todo CALL es interno o externo declarado.
- Toda tabla y columna SQL existe en DDL.
- Todo job ejecuta un programa registrado.
- Todo job está en Control-M.
- Todo XML referencia IDs existentes.
- Todo CSV coincide con su DDL.
- Toda regla es trazable a COBOL y validación XML.

## Métricas
- LOC, ciclomática y acoplamiento se calculan desde archivos.
- Cantidades y bandas coinciden con el perfil solicitado.
- La reparación se limita a tres ciclos.
- Si no hay coincidencia, el resultado no oculta el desvío.

## Seguridad
- No hay claves en repositorio, logs, ZIP ni resultados.
- `.env` está ignorado.
- No hay datos personales reales.
- Los CUIT sintéticos, si se generan, están marcados como sintéticos.

## Calidad
- `ruff check .` pasa.
- `mypy src` pasa en el alcance configurado.
- `pytest` pasa sin API real.
- Paquetes BAJA y MEDIA se generan end-to-end en CI local.
- ALTA y MUY_ALTA tienen smoke test por streaming y validación de rangos.
