# Changelog

Todos los cambios notables de este proyecto se documentan en este archivo.

Formato: [Keep a Changelog](https://keepachangelog.com/es/1.0.0/)
Versionado: [Semantic Versioning](https://semver.org/spec/v2.0.0.html)

---

## [0.1.0] — 2026-06-27

### Añadido

**Fase 1 — Esqueleto operativo**
- CLI Typer con comandos `generate`, `validate`, `inspect`, `providers`, `smoke-test`
- Configuración por variables de entorno con Pydantic Settings
- Estructura de proyecto con ruff, mypy y pytest configurados

**Fase 2 — Capa LLM**
- `OpenAIProvider` con salida estructurada nativa y fallback JSON
- `PwcGatewayProvider` con autenticación Bearer, sanitización de URL en logs
- `FakeLLMProvider` para pruebas sin API real
- Protocolo `LLMProvider` unificado
- Sistema de retry para errores transitorios
- Caché LLM local por hash de prompt

**Fase 3 — Dominio y allocators**
- Modelos Pydantic: `GenerationRequest`, `PackageBlueprint`, `SystemBlueprint`,
  `ProgramBlueprint`, `BusinessRule`, `TableDefinition`, etc.
- `QuantityAllocator`: asignación determinística de cantidades por perfil y seed
- `PhysicalNameAllocator`: nombres físicos `AR[PCRJM]{MOD3}{NNN3}`
- Catálogos YAML: `complexity_profiles.yaml`, `unit_modules.yaml`,
  `regulations_catalog.yaml`, `external_programs.yaml`

**Fase 4 — Planning**
- `FunctionalPlanner`: genera el blueprint llamando al LLM o cargando fixture
- `BlueprintValidator`: valida cantidades, rangos, IDs y referencias
- `RunStore`: persiste metadatos de cada ejecución en `runs/<run_id>/`
- `PromptLoader`: carga prompts versionados desde `prompts/`
- Fixtures de blueprint para BAJA y MEDIA

**Fase 5 — Generación de artefactos**
- `ArtifactRegistry`: única fuente de verdad para nombres y referencias
- `SemanticBuilder`: construye `SemanticModel` por programa (LLM acotado)
- `RenderCoordinator`: dirige 7 renderers (COBOL, copybooks, JCL, PROC, BMS, DDL, XML)
- 9 plantillas Jinja2 para todos los tipos de artefactos
- `Phase5Service`: orquesta Fases 5 completas

**Fase 6 — Métricas y expansión**
- `MetricsEngine`: mide LOC, ciclomática y acoplamiento sobre archivos reales
- `LocExpander`, `CyclomaticExpander`, `CouplingExpander`
- `ExpansionCoordinator`: ajusta métricas hasta targets
- `PackageClassifier`: clasifica paquetes en BAJA/MEDIA/ALTA/MUY_ALTA
- `Phase6Service`: orquesta Fases 5-6 con iteración de métricas

**Fase 7 — Validación y reparación**
- `ValidationSuite` con 14 validadores independientes (códigos estables)
- `RepairCoordinator`: hasta 3 ciclos determinísticos + LLM semántico
- Comando `validate` con flags `STRUCTURAL_VALID` y `PROFILE_VALID`

**Fase 8 — Empaquetado**
- `ManifestBuilder`: genera `manifest.xml` con métricas e inventario
- `PackageBuilder`: ZIP atómico con `ZIP_DEFLATED`
- Cálculo SHA-256 post-empaquetado
- `result.json` con estado completo de la ejecución
- Comandos `validate <zip>` e `inspect <zip>`
- Protección ZIP Slip en `ZipInspector`

**Fase 9 — Docker y smoke tests**
- Imagen Docker non-root (`python:3.12-slim`, usuario `appuser`)
- `SmokeTestRunner`: pipeline completa sin LLM para 4 perfiles
- Comando `smoke-test` en CLI con reporte JSON
- `_paths.py` para resolución de rutas dentro de la imagen

**Fase 10 — Auditoría y documentación**
- Corrección de matriz oficial en `complexity_profiles.yaml`
- Fixtures ALTA y MUY_ALTA alineados con la matriz oficial
- `total_copybooks` y `total_tablas` en manifest y validación de perfil
- 12 tests de alineación de matriz (`test_matrix_alignment.py`)
- Corrección de sentinel ZIP Slip (ruta `/tmp` → `tempfile.gettempdir()`)
- `FINAL_AUDIT_REPORT.md` — auditoría formal, estado APROBADO
- Documentación completa en `docs/`

**Fix OpenAI Structured Outputs (HTTP 400)**
- `TestCase` modelo Pydantic reemplaza `dict[str, str]` en `RuleSemantic.test_cases`
- `normalize_openai_strict_schema()` en `src/altamira_gen/llm/_schema.py`
- `OpenAIProvider` migrado a `chat.completions.create()` con schema normalizado explícito
- 13 tests nuevos: schema normalization + provider con la nueva API

**Fix generate — pipeline completa con proveedor LLM real**
- Bug: toda la pipeline (Fases 5-8) estaba dentro de `if semantic_fixtures is not None:`
- Sin `--semantic-fixtures`, el comando terminaba con exit 0 después del blueprint sin generar ZIP
- Fix: la pipeline ahora siempre se ejecuta, independientemente de `--semantic-fixtures`
- Fix: exit code 1 cuando hay errores de validación (no ZIP creado)
- 7 tests nuevos en `test_cli.py`: pipeline completa, exit codes, `--output`, provider mock

**Validación OpenAI real (end-to-end)**
- Generación con `--provider openai` completada de punta a punta: STRUCTURAL_VALID=true, PROFILE_VALID=true
- Pipeline completa ejecutada: planificación LLM → render → métricas → validación → ZIP + SHA-256
- `OpenAIProvider` usa `chat.completions.create()` con `normalize_openai_strict_schema()` (strict mode)

**Documentación interna**
- Docstrings técnicos agregados en módulos principales: CLI, providers LLM, packaging, validation,
  metrics, generation, planning, repair, smoke-test.
- Atribución institucional: AI Factory Argentina — PwC.
- `pyproject.toml`: campo `authors` con equipo AI Factory Argentina — PwC.

**Diagramas y documentación visual (Fase 13)**
- `docs/DIAGRAMS.md`: índice de diagramas con bloques Mermaid embebidos — renderizable en GitHub y VS Code.
- `docs/diagrams/architecture-overview.mmd`: arquitectura monolítica modular con todos los componentes.
- `docs/diagrams/generate-flow.mmd`: flujo completo del comando `generate` con condiciones de error.
- `docs/diagrams/openai-generate-sequence.mmd`: UML sequence con 9 participantes, desde CLI hasta ZIP final.
- `docs/diagrams/package-structure.mmd`: árbol de las cuatro capas del ZIP + `manifest.xml`.
- `docs/diagrams/validation-flow.mmd`: 14 validadores, ciclos de reparación, `STRUCTURAL_VALID`/`PROFILE_VALID`.
- `docs/diagrams/complexity-matrix.mmd`: mindmap con los 4 perfiles × 9 dimensiones (rangos del YAML).
- `docs/diagrams/internal-components.mmd`: grafo de dependencias entre paquetes Python internos.
- `docs/diagrams/operations-runbook.mmd`: flujo operativo desde instalación hasta evidencia de auditoría.
- `docs/diagrams/security-boundaries.mmd`: claves, datos sintéticos, ZIP Slip y logging.
- Enlace a `docs/DIAGRAMS.md` agregado en: `README.md`, `docs/ARCHITECTURE.md`, `docs/HANDOVER.md`,
  `docs/OPERATIONS_RUNBOOK.md`, `docs/VALIDATION.md`, `docs/LLM_PROVIDERS.md`, `docs/RELEASE_PROCESS.md`.

### Tests

- 840 tests unitarios e integración (sin llamadas LLM reales)
- Smoke test PASS para los cuatro perfiles: BAJA, MEDIA, ALTA, MUY_ALTA
- Matriz original: OK (todos los perfiles dentro de rangos oficiales)

### Resultados de smoke test (seed=42)

| Perfil | Programas | LOC total | Ciclomática mediana |
|---|---|---|---|
| BAJA | 3 | 8 507 | 6.0 |
| MEDIA | 8 | 31 919 | 27.0 |
| ALTA | 24 | 173 768 | 33.0 |
| MUY_ALTA | 80 | 353 008 | 42.0 |
