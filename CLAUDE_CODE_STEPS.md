# Secuencia exacta para desarrollar con Claude Code

Ejecutar cada paso por separado. No pedir toda la aplicación en un único prompt.

## Paso 0 — Preparación
Copiar en la raíz del repositorio:
- `CLAUDE.md`
- `ARCHITECTURE.md`
- `PROMPTS.md`
- `.env.example`
- `schemas/package_blueprint.schema.json`

Luego iniciar Claude Code en esa carpeta.

## Prompt 1 — Plan y esqueleto

```text
Lee completos CLAUDE.md, ARCHITECTURE.md y PROMPTS.md. No implementes todavía la lógica de generación.

Crea un plan de implementación por fases y luego construye únicamente el esqueleto del proyecto:
- pyproject.toml;
- estructura src/altamira_gen;
- Typer CLI con comandos generate, validate, inspect y providers todavía mínimos;
- carga de configuración y .env;
- modelos básicos GenerationRequest y GenerationResult;
- Dockerfile, compose.yaml, .gitignore y README inicial;
- configuración de pytest, ruff y mypy.

Agrega pruebas para el parsing de la CLI y la configuración.
Ejecuta ruff, mypy y pytest. Corrige todo antes de finalizar.
Al terminar, resume archivos creados, decisiones y comandos ejecutados.
```

## Prompt 2 — Proveedores LLM

```text
Implementa la capa LLM definida en CLAUDE.md.

Requisitos:
- protocolo LLMProvider con generate_json;
- OpenAIProvider usando el SDK oficial y Pydantic/Structured Outputs cuando sea posible;
- PwcGatewayProvider con httpx y POST {base_url}/chat/completions;
- autenticación Bearer desde variables de entorno;
- timeout, reintentos transitorios y errores tipados;
- extracción robusta de JSON para el gateway;
- validación Pydantic obligatoria;
- nunca registrar secretos;
- FakeLLMProvider para pruebas.

No hagas llamadas reales en tests. Usa mocks.
Agrega el comando `altamira-gen providers` para verificar configuración sin mostrar claves.
Ejecuta ruff, mypy y pytest y corrige todo.
```

## Prompt 3 — Dominio, perfiles y asignación determinística

```text
Implementa los modelos de dominio y catálogos indicados en CLAUDE.md.

Crea:
- ComplexityProfile;
- PackageBlueprint y modelos hijos;
- BusinessRule, TableDefinition, flujos, programas y sistemas;
- YAML de perfiles BAJA, MEDIA, ALTA y MUY_ALTA según la especificación;
- YAML de unidades funcionales y códigos de módulo;
- catálogo regulatorio inicial claramente mantenible;
- asignador determinístico de cantidades exactas por seed;
- asignador determinístico de nombres físicos conforme a las convenciones.

Los nombres físicos no deben salir del LLM.
Agrega validaciones de rangos y pruebas parametrizadas para las cuatro complejidades.
Ejecuta ruff, mypy y pytest.
```

## Prompt 4 — Planner y blueprint

```text
Implementa el Functional Planner.

Requisitos:
- cargar prompts versionados desde archivos;
- construir un PackageBlueprint mediante LLMProvider.generate_json;
- inyectar cantidades exactas asignadas por código;
- prohibir regulaciones fuera del catálogo;
- normalizar y validar el blueprint;
- guardar request.json y blueprint.json en runs/<run_id>;
- permitir `--blueprint-file` para ejecutar sin LLM;
- incluir fixtures de blueprints BAJA y MEDIA.

No generes todavía artefactos finales.
Agrega pruebas con FakeLLMProvider y casos inválidos.
Ejecuta ruff, mypy y pytest.
```

## Prompt 5 — Registro y renderers

```text
Implementa ArtifactRegistry como única fuente de nombres y dependencias.
Después implementa renderers Jinja2 para:
- COBOL;
- copybooks;
- DCLGEN;
- JCL y PROC;
- BMS;
- DDL;
- snapshots CSV;
- metadata XML;
- operativas, diálogos, validaciones y mapeo-componentes;
- Control-M.

Usa un ProgramSemanticModel estructurado generado por LLM o fixture.
Ningún renderer puede crear referencias que no estén en ArtifactRegistry.
Genera primero un paquete BAJA end-to-end desde fixtures, sin API real.
Agrega pruebas de snapshots de plantillas y referencias.
Ejecuta ruff, mypy y pytest.
```

## Prompt 6 — Métricas y expansión

```text
Implementa MetricsEngine y los expansores determinísticos.

Requisitos:
- LOC calculado desde COBOL real generado;
- ciclomática por tokens definidos en la especificación;
- acoplamiento por destinos únicos CALL, DB2, MQ y VSAM;
- mediana y agregaciones por sistema y paquete;
- expansión funcional para alcanzar objetivos por programa;
- no usar comentarios repetidos, líneas vacías ni código muerto para inflar LOC;
- operar en streaming para ALTA y MUY_ALTA;
- métricas guardadas en metrics.json.

Agrega pruebas unitarias con archivos pequeños conocidos y una prueba de perfil BAJA completo.
Ejecuta ruff, mypy y pytest.
```

## Prompt 7 — Validadores y reparación

```text
Implementa toda la Validation Suite de CLAUDE.md y un RepairCoordinator con máximo tres ciclos.

Prioriza reparación determinística para:
- referencias rotas;
- nombres;
- XML/CSV/DDL;
- cantidades;
- LOC, ciclomática y acoplamiento;
- formato fijo COBOL.

Usa Semantic Repair por LLM sólo para issues semánticos.
Regenera únicamente archivos afectados.
Crea validation-report.json con códigos estables, severidad, archivo, detalle y reparación aplicada.
No continúes a packaging si queda algún ERROR.
Agrega paquetes de prueba intencionalmente rotos.
Ejecuta ruff, mypy y pytest.
```

## Prompt 8 — Manifest, ZIP y resultado

```text
Implementa ManifestBuilder, PackageBuilder y el flujo completo de `altamira-gen generate`.

Requisitos:
- estructura exacta de cuatro capas y manifest.xml en raíz;
- inventario por capa;
- reglas con ubicaciones reales después del renderizado;
- métricas finales reales;
- externos declarados;
- ZIP cerrado antes de calcular SHA-256;
- result.json con el formato exigido;
- ruta de salida configurable;
- `validate` debe aceptar directorio o ZIP;
- `inspect` debe mostrar resumen sin extraer permanentemente.

Agrega prueba end-to-end BAJA y MEDIA con FakeLLMProvider.
Ejecuta ruff, mypy y pytest.
```

## Prompt 9 — Docker y pruebas de las cuatro complejidades

```text
Finaliza la ejecución local con Docker Desktop.

Requisitos:
- imagen única de la CLI;
- volumen ./output y ./runs;
- variables de entorno para openai o pwc_gateway;
- comandos documentados para PowerShell;
- no incluir secretos en la imagen;
- smoke tests BAJA, MEDIA, ALTA y MUY_ALTA usando fixtures o FakeLLMProvider;
- prueba de memoria: generación por streaming, sin cargar todos los archivos en RAM;
- reporte final de cantidades, LOC, ciclomática, acoplamiento, referencias y SHA-256.

No agregues API web ni servicios adicionales.
Ejecuta la suite completa y corrige cualquier fallo.
```

## Prompt 10 — Auditoría final

```text
Realiza una auditoría final contra CLAUDE.md y la especificación funcional.

1. Enumera cada criterio de aceptación y muestra la prueba o archivo que lo demuestra.
2. Busca secretos, rutas absolutas, referencias rotas, TODO/FIXME, mocks usados fuera de tests y excepciones silenciadas.
3. Ejecuta ruff, mypy y pytest.
4. Genera un paquete BAJA y uno MEDIA completos con FakeLLMProvider.
5. Valídalos con el comando validate.
6. Corrige todos los defectos encontrados.
7. Actualiza README con pasos exactos para OpenAI y gateway PwC.

No declares terminado nada que no hayas ejecutado o comprobado.
```
