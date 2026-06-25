# Arquitectura propuesta

## Decisión
Aplicación monolítica modular en Python, expuesta inicialmente como CLI y ejecutable en un único contenedor Docker.

No se requiere un framework multiagente. El comportamiento agéntico se implementa como un pipeline con estado, validaciones y un ciclo de reparación limitado.

## Flujo

```text
GenerationRequest
      |
      v
Request Validator
      |
      v
LLM Functional Planner ----> PackageBlueprint (JSON/Pydantic)
      |                                |
      |                                v
      |                         Blueprint Validator
      |                                |
      v                                v
Artifact Registry <------------- Normalized Blueprint
      |
      v
Semantic Generator (LLM, fragments only)
      |
      v
Deterministic Renderers + Metric Expanders
      |
      v
Workspace with 4 layers
      |
      v
Metrics Engine + Validation Suite
      |
      +---- errors ----> Repair Coordinator (max 3) ----+
      |                                                 |
      +<------------------------------------------------+
      |
      v
Manifest Builder -> ZIP Builder -> SHA-256 -> result.json
```

## Componentes

### 1. CLI
Recibe complejidad, unidad funcional, proveedor, seed y directorio de salida. Inicia la generación, muestra progreso y devuelve el JSON final.

### 2. Configuration Loader
Carga variables de entorno, perfiles de complejidad, unidades, módulos, catálogo regulatorio y programas externos permitidos.

### 3. LLM Provider Adapter
Oculta diferencias entre OpenAI y el gateway PwC. El resto del sistema sólo conoce `generate_json`.

### 4. Functional Planner
Genera un blueprint estructurado con sistemas, programas, reglas, tablas, flujos y objetivos por componente. No crea archivos.

### 5. Blueprint Validator
Comprueba cantidades, rangos, distribución, IDs, referencias regulatorias y factibilidad antes de gastar llamadas adicionales.

### 6. Artifact Registry
Asigna nombres y conserva el inventario completo. Es la única autoridad para COPY, CALL, tablas, jobs, BMS, XML y dependencias.

### 7. Semantic Generator
Produce por lotes pequeños condiciones, acciones, mensajes, párrafos funcionales y metadatos de reglas. No genera paquetes enteros.

### 8. Deterministic Renderers
Transforman modelos estructurados en archivos mediante Jinja2. Separar un renderer por tipo de artefacto.

### 9. Metric Expanders
Ajustan LOC, ciclomática y acoplamiento con bloques funcionales parametrizados. Operan sobre el blueprint y el registro, no con texto libre.

### 10. Metrics Engine
Mide los archivos reales. Es independiente del generador para evitar que una cifra declarada se acepte como verdadera.

### 11. Validation Suite
Ejecuta validaciones sintácticas, estructurales, semánticas y cruzadas. Produce issues con código, severidad, archivo y sugerencia.

### 12. Repair Coordinator
Aplica primero reparaciones determinísticas. Sólo invoca al LLM si la reparación requiere conocimiento semántico. Regenera artefactos puntuales.

### 13. Manifest Builder
Genera `manifest.xml` a partir del registro, las métricas y el reporte de validación final.

### 14. Package Builder
Crea el ZIP, calcula tamaño y SHA-256 y emite `result.json`.

## Persistencia
No hay base de datos. Cada ejecución persiste en archivos dentro de `runs/<run_id>`.

## Escalabilidad local
Los perfiles ALTA y MUY_ALTA deben generarse en streaming por archivo y por componente. Nunca mantener todos los contenidos en memoria ni enviarlos completos al LLM.

## Límites honestos
- La aplicación puede garantizar coherencia y validación del subconjunto sintético generado.
- No puede certificar compilación contra IBM Enterprise COBOL, precompiladores DB2/CICS ni runtime Altamira sin esas herramientas.
- Las referencias regulatorias deben proceder de un catálogo mantenido, no de memoria del LLM.
