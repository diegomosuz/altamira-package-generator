# Arquitectura

## Decisión de diseño

La aplicación es un **monolito modular** en Python expuesto como CLI, ejecutable localmente o
en un contenedor Docker.

No hay framework multiagente, base de datos, colas, microservicios ni interfaz web. El
comportamiento agéntico se implementa como una máquina de estados con validaciones y un ciclo
de reparación limitado (máximo 3 iteraciones).

---

## Flujo de generación

```
GenerationRequest (CLI)
        │
        ▼
QuantityAllocator + PhysicalNameAllocator
        │  cantidades y nombres fijos antes de invocar al LLM
        ▼
FunctionalPlanner ──── LLM (solo semántica acotada) ────►
        │              Blueprint JSON/Pydantic
        ▼
BlueprintValidator
        │  valida cantidades, rangos, referencias, factibilidad
        ▼
ArtifactRegistry  ◄─── única autoridad de nombres físicos
        │
        ▼
SemanticBuilder ─── LLM (fragmentos pequeños por programa) ───►
        │           condiciones, acciones, mensajes, pseudocódigo
        ▼
RenderCoordinator + Jinja2 templates
        │  genera COBOL, copybooks, JCL, PROC, BMS, DDL, CSV, XML
        ▼
ExpansionCoordinator
        │  ajusta LOC, ciclomática, acoplamiento hasta targets
        ▼
MetricsEngine
        │  mide archivos reales (nunca acepta valores declarados)
        ▼
ValidationSuite (14 validadores)
        │
        ├── errores ──► RepairCoordinator (≤3 ciclos)
        │               1. reparación determinística
        │               2. LLM para inconsistencias semánticas
        │               3. recalcular métricas + revalidar
        │
        ▼  (sin errores)
ManifestBuilder  ──► manifest.xml
        │
        ▼
PackageBuilder ──► ZIP atómico + SHA-256 + result.json
```

---

## Módulos principales

### `cli.py`
Punto de entrada Typer. Orquesta las fases 2-8 y muestra progreso. No contiene lógica de negocio.

### `planning/`
- **`FunctionalPlanner`**: construye el `PackageBlueprint` llamando al LLM o cargando un fixture.
- **`QuantityAllocator`**: asigna cantidades exactas de artefactos basándose en el perfil y el seed.
- **`PhysicalNameAllocator`**: asigna nombres físicos Altamira `AR[PCRJM]{MOD3}{NNN3}`.
- **`BlueprintValidator`**: valida el blueprint antes de continuar.
- **`ComplexityProfileRepository`**: carga y expone `complexity_profiles.yaml`.

### `registry/`
- **`ArtifactRegistry`**: única fuente de verdad para todos los artefactos. Ningún renderer
  puede inventar una referencia fuera del registro.

### `generation/`
- **`Phase5Service`**: carga fixtures semánticos o invoca `SemanticBuilder`.
- **`RenderCoordinator`**: dirige los renderers por tipo de artefacto.
- **`SemanticBuilder`**: construye el `SemanticModel` de cada programa, llamando al LLM
  por fragmentos acotados.

### `expansion/`
- **`LocExpander`**: agrega párrafos de procesamiento hasta alcanzar `target_loc`.
- **`CyclomaticExpander`**: agrega estructuras `IF`/`EVALUATE` hasta alcanzar `target_cyclomatic`.
- **`CouplingExpander`**: agrega referencias `CALL` y accesos a tablas hasta `target_coupling`.
- **`ExpansionCoordinator`**: ejecuta los tres expansores en orden.

### `metrics/`
- **`MetricsEngine`**: mide LOC, ciclomática y acoplamiento sobre los archivos reales del workspace.
- **`MetricsAggregator`**: agrega métricas por programa, sistema y paquete.
- **`PackageClassifier`**: clasifica el paquete en `BAJA`/`MEDIA`/`ALTA`/`MUY_ALTA`.

### `validation/`
14 validadores independientes que implementan el protocolo `Validator`. Producen `ValidationIssue`
con código estable, severidad (`ERROR`/`WARNING`), archivo y sugerencia accionable.

### `repair/`
- **`DeterministicRepair`**: corrige referencias rotas, formato, LOC y cantidades por reglas.
- **`SemanticRepair`**: invoca al LLM solo para inconsistencias semánticas no resolubles por reglas.
- **`RepairCoordinator`**: ejecuta hasta 3 ciclos de reparación.

### `packaging/`
- **`ManifestBuilder`**: genera `manifest.xml` con metadatos, métricas e inventario.
- **`PackageBuilder`**: escribe el ZIP atómico, calcula SHA-256 y emite `result.json`.
- **`ZipInspector`**: lee ZIPs con protección ZIP Slip para `validate` e `inspect`.

### `llm/`
- **`OpenAIProvider`**: usa el SDK oficial, salida estructurada nativa cuando el modelo la soporta.
- **`PwcGatewayProvider`**: invoca `POST {base_url}/chat/completions` con auth Bearer.
- **`FakeLLMProvider`**: devuelve respuestas predefinidas para pruebas sin API.
- **`LLMProvider` (Protocol)**: interfaz unificada `generate_json(...)`.

### `smoke/`
- **`SmokeTestRunner`**: ejecuta pipeline completa para los cuatro perfiles usando fixtures y
  `FakeLLMProvider`. No realiza llamadas LLM reales.

---

## Principio de generación híbrida

1. **Semántica LLM**: fragmentos pequeños (condiciones, acciones, mensajes, pseudocódigo).
2. **Renderizado determinístico**: Jinja2 convierte modelos estructurados en artefactos.
3. **Expansión controlada**: los expansores agregan bloques funcionales para alcanzar targets
   sin generar código muerto ni comentarios repetidos.

---

## Por qué no hay UI, BD, microservicios ni Kubernetes

- El objetivo es un generador local, ejecutable en Docker Desktop sin infraestructura adicional.
- La complejidad operativa adicional no aporta valor para el caso de uso de generación de
  paquetes sintéticos.
- La arquitectura monolítica modular facilita el mantenimiento, las pruebas y la portabilidad.

---

## Límites del diseño

- Los artefactos son válidos en el subconjunto estructural generado (perfil `structural`).
- No se certifica compilación contra IBM Enterprise COBOL, precompiladores DB2/CICS ni
  entorno Altamira real sin esas herramientas y esquemas propietarios.
- Las referencias regulatorias proceden exclusivamente del catálogo versionado; el LLM no
  puede inventar normativa.
- La reproducibilidad con LLM real requiere caché. Sin caché, el LLM puede producir
  variaciones semánticas con igual seed.

---

## Diagramas

Ver [docs/DIAGRAMS.md](DIAGRAMS.md) para diagramas Mermaid de arquitectura, flujo de generación,
secuencia OpenAI, estructura del ZIP, validación, matriz de complejidad, componentes internos,
runbook operativo y límites de seguridad.

---

## Créditos

Desarrollado por el equipo AI Factory Argentina de PwC.
