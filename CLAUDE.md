# CLAUDE.md — Generador sintético de paquetes Altamira

## 1. Objetivo del proyecto
Construir una aplicación Python local, ejecutable en Docker Desktop, que genere paquetes sintéticos `.zip` de artefactos Altamira coherentes para una unidad funcional bancaria y una complejidad solicitada: `BAJA`, `MEDIA`, `ALTA` o `MUY_ALTA`.

El resultado principal es un ZIP con cuatro capas, `manifest.xml`, métricas calculadas sobre los archivos reales, inventario, reglas de negocio trazables y SHA-256.

La aplicación genera datos sintéticos. No debe contener información personal, secretos, credenciales ni código propietario real.

## 2. Principio arquitectónico obligatorio
No pedir al LLM que produzca el paquete completo ni grandes volúmenes de código en una sola respuesta.

El LLM se utiliza únicamente para:
1. Diseñar un blueprint funcional estructurado.
2. Proponer reglas de negocio y fragmentos semánticos acotados.
3. Asistir en reparaciones semánticas cuando una validación falla.

La aplicación debe realizar de forma determinística:
- dimensionamiento exacto;
- asignación de nombres;
- construcción de referencias;
- renderizado de archivos desde plantillas;
- expansión de LOC;
- ajuste de complejidad ciclomática y acoplamiento;
- validaciones cruzadas;
- generación de manifest;
- empaquetado ZIP;
- cálculo SHA-256.

## 3. Alcance de la primera versión
La primera versión será una CLI. No crear interfaz web, base de datos, colas, microservicios, Kubernetes, vector database ni framework multiagente.

Comando objetivo:

```bash
altamira-gen generate \
  --complexity MEDIA \
  --unit "Préstamos" \
  --provider openai \
  --seed 12345 \
  --output ./output
```

Comandos complementarios:

```bash
altamira-gen validate ./output/PAQ_....zip
altamira-gen inspect ./output/PAQ_....zip
altamira-gen providers
```

## 4. Stack obligatorio
- Python 3.12
- Typer para CLI
- Pydantic v2 para modelos y validación
- Jinja2 para plantillas
- PyYAML para catálogos y configuración
- httpx para el gateway PwC
- SDK oficial de OpenAI para proveedor OpenAI
- lxml o ElementTree para XML
- sqlglot para validación SQL básica
- pytest para pruebas
- ruff para lint
- mypy para chequeo estático básico

Evitar dependencias pesadas salvo necesidad demostrada.

## 5. Proveedores LLM
Definir una interfaz única:

```python
class LLMProvider(Protocol):
    def generate_json(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_model: type[BaseModel],
        temperature: float = 0.0,
    ) -> BaseModel: ...
```

Implementaciones:
- `OpenAIProvider`: usa la API oficial y salida estructurada cuando el modelo la soporte.
- `PwcGatewayProvider`: usa `POST {base_url}/chat/completions`, autenticación Bearer y validación Pydantic local.

Ambos deben:
- tener timeout configurable;
- reintentar sólo errores transitorios;
- no registrar claves;
- no registrar payloads completos si pueden contener datos sensibles;
- devolver errores tipados;
- permitir modelo configurable por variables de entorno.

## 6. Variables de entorno
Nunca escribir secretos en código, pruebas, ejemplos o documentación.

```dotenv
LLM_PROVIDER=openai

OPENAI_API_KEY=
OPENAI_MODEL=

PWC_GENAI_API_KEY=
PWC_GENAI_BASE_URL=
PWC_GENAI_MODEL=openai.gpt-4o-2024-11-20

LLM_TIMEOUT_SECONDS=120
LLM_MAX_RETRIES=3
ALTAMIRA_GEN_OUTPUT_DIR=./output
```

`.env` debe estar en `.gitignore`. Incluir solamente `.env.example`.

## 7. Flujo de generación obligatorio
Implementar una máquina de estados simple en Python, no LangGraph:

1. `REQUEST_VALIDATED`
2. `BLUEPRINT_CREATED`
3. `BLUEPRINT_VALIDATED`
4. `REGISTRY_BUILT`
5. `ARTIFACTS_RENDERED`
6. `METRICS_CALCULATED`
7. `PACKAGE_VALIDATED`
8. `REPAIRED` — sólo si corresponde, máximo 3 ciclos
9. `MANIFEST_CREATED`
10. `ZIP_CREATED`
11. `COMPLETED`

Cada ejecución debe crear un directorio de trabajo:

```text
runs/<run_id>/
  request.json
  blueprint.json
  registry.json
  metrics.json
  validation-report.json
  result.json
  workspace/
  package.zip
```

## 8. Modelos de dominio mínimos
Crear modelos Pydantic para:
- `GenerationRequest`
- `ComplexityProfile`
- `PackageBlueprint`
- `SystemBlueprint`
- `ProgramBlueprint`
- `BusinessRule`
- `TableDefinition`
- `BatchFlow`
- `OnlineFlow`
- `ArtifactRegistry`
- `MetricsReport`
- `ValidationIssue`
- `ValidationReport`
- `GenerationResult`

Todos los IDs, nombres físicos e identificadores lógicos deben preasignarse por código. El LLM sólo puede referenciarlos y completar su semántica.

## 9. Catálogos locales
Crear archivos YAML versionados:
- `config/complexity_profiles.yaml`
- `config/unit_modules.yaml`
- `config/regulations_catalog.yaml`
- `config/external_programs.yaml`

El LLM sólo puede usar referencias regulatorias existentes en `regulations_catalog.yaml`. No puede inventar números de comunicaciones, resoluciones o normas.

Si no existe una referencia adecuada, usar `regulacion: null` y una descripción funcional genérica.

## 10. Blueprint
El blueprint es el contrato central del sistema. Debe incluir:
- unidad funcional y módulo;
- cantidad exacta de sistemas;
- cantidad exacta de programas, copybooks, jobs, procs, tablas y demás artefactos;
- objetivo LOC por programa;
- objetivo ciclomático por programa;
- objetivo de acoplamiento por programa;
- reglas de negocio normalizadas;
- flujos online y batch;
- tablas, columnas, claves e índices;
- grafo de llamadas;
- relación regla → programa → párrafo → validación XML → tabla paramétrica.

El blueprint generado por LLM se valida y se normaliza antes de crear archivos.

## 11. Registro central de artefactos
Implementar `ArtifactRegistry` como única fuente de verdad para:
- nombres de archivos;
- programas internos y externos;
- copybooks;
- tablas y columnas;
- jobs/procs;
- mapas BMS;
- operativas, diálogos y validaciones;
- reglas y ubicaciones.

Ningún renderer puede inventar una referencia fuera del registro.

## 12. Generación híbrida
Usar tres capas:

### 12.1 Semántica LLM
El LLM produce reglas, descripciones, condiciones, acciones, mensajes y fragmentos pequeños de pseudocódigo estructurado.

### 12.2 Renderizado determinístico
Jinja2 produce COBOL, copybooks, DCLGEN, JCL, PROC, BMS, DDL, CSV, XML y Control-M usando el blueprint y el registro.

### 12.3 Expansión controlada
Un expansor determinístico agrega párrafos de procesamiento, acceso a datos, validaciones, manejo de errores y recorridos batch para alcanzar los objetivos de LOC, ciclomática y acoplamiento sin romper referencias.

No generar líneas inútiles, comentarios repetidos ni código muerto únicamente para inflar métricas.

## 13. Reglas de negocio
Cada regla debe tener:
- ID estable `RN-NNN`;
- nombre;
- descripción;
- condición;
- acción;
- prioridad;
- datos de entrada;
- parámetros;
- referencia regulatoria opcional tomada del catálogo;
- programa y párrafo objetivo;
- validación XML correspondiente;
- tabla paramétrica cuando aplique;
- casos de prueba sintéticos.

Cada regla se debe materializar al menos en COBOL y en XML de validación. Cuando aplique, también en tabla paramétrica y snapshot.

## 14. Métricas
Calcular métricas desde los archivos generados, nunca desde valores declarados por el LLM.

### LOC
Contar líneas COBOL con lógica de negocio. Excluir líneas vacías, comentarios, copybooks, DCLGEN, JCL y configuración.

### Ciclomática
Por programa:

```text
1 + cantidad de IF + WHEN + UNTIL + VARYING + SEARCH +
ON SIZE ERROR + INVALID KEY + AT END
```

La mediana del sistema y del paquete debe derivarse de los archivos reales.

### Acoplamiento
Definir y documentar una unidad reproducible basada en referencias reales:
- CALL internos y externos;
- tablas DB2 distintas;
- colas MQ distintas;
- datasets o archivos VSAM distintos.

No contar múltiples apariciones del mismo destino como acoplamientos diferentes salvo que la especificación del perfil lo indique explícitamente.

## 15. Validaciones obligatorias
Crear validadores independientes, con código de error estable:
- estructura ZIP;
- nomenclatura;
- COBOL en formato fijo, columnas 7–72;
- divisiones COBOL mínimas;
- COPY existentes;
- CALL existentes o externos declarados;
- EXEC SQL contra DDL y columnas;
- DCLGEN contra DDL;
- JCL → programas;
- Control-M → jobs;
- operativas → programas;
- diálogos → BMS cuando corresponda;
- validaciones XML → reglas y programas;
- CSV → DDL por columnas y tipos;
- XML well-formed;
- SQL parseable;
- unicidad de nombres;
- cantidades y rangos del perfil;
- reglas trazables;
- ausencia de secretos y datos personales obvios.

Clasificar issues como `ERROR` o `WARNING`. No construir el ZIP final si hay errores.

## 16. Reparación
Máximo tres ciclos.

Orden:
1. Reparaciones determinísticas: referencias, nombres, cantidades, formato, LOC y métricas.
2. Reparación LLM solamente para inconsistencias semánticas que no puedan resolverse por reglas.
3. Regenerar únicamente los artefactos afectados.
4. Recalcular todas las métricas y ejecutar todas las validaciones.

No volver a generar el paquete completo por un error localizado.

## 17. Reproducibilidad
Toda generación acepta `--seed`.

Con igual request, seed, versión de plantillas, versión de catálogos y respuestas LLM cacheadas, el contenido debe ser reproducible.

Guardar hashes de:
- request;
- blueprint;
- catálogos;
- prompts;
- templates;
- artefactos finales.

## 18. Caché LLM
Crear caché local opcional por hash de proveedor + modelo + prompt + schema.

No usar Redis. Usar archivos JSON bajo `.cache/llm/`.

## 19. Validación COBOL realista
La aplicación debe garantizar coherencia estructural y sintáctica dentro del subconjunto generado.

No afirmar que un programa compila en IBM Enterprise COBOL, DB2/CICS precompiler o un entorno Altamira real si no se dispone de esas herramientas.

Agregar un perfil opcional `gnucobol` para programas compatibles o para una versión preprocesada sin sentencias propietarias. El perfil predeterminado es `structural`.

## 20. Estructura del repositorio

```text
.
├── CLAUDE.md
├── README.md
├── pyproject.toml
├── Dockerfile
├── compose.yaml
├── .env.example
├── .gitignore
├── config/
│   ├── complexity_profiles.yaml
│   ├── unit_modules.yaml
│   ├── regulations_catalog.yaml
│   └── external_programs.yaml
├── prompts/
│   ├── planner.md
│   ├── semantic_generator.md
│   └── semantic_repair.md
├── templates/
│   ├── cobol/
│   ├── copybooks/
│   ├── jcl/
│   ├── procs/
│   ├── bms/
│   ├── dclgen/
│   ├── ddl/
│   ├── xml/
│   └── manifest/
├── src/altamira_gen/
│   ├── cli.py
│   ├── config.py
│   ├── domain/
│   ├── llm/
│   ├── planning/
│   ├── registry/
│   ├── generation/
│   ├── metrics/
│   ├── validation/
│   ├── repair/
│   └── packaging/
└── tests/
    ├── unit/
    ├── integration/
    └── fixtures/
```

## 21. Pruebas mínimas
- unit tests para modelos, nombres, métricas y cada validador;
- tests de proveedor con HTTP mock, sin llamadas reales;
- generación end-to-end `BAJA` sin LLM usando fixture de blueprint;
- generación end-to-end `MEDIA` con proveedor LLM falso;
- validación de un paquete intencionalmente roto;
- prueba de reproducibilidad por seed;
- prueba de SHA-256;
- prueba de ZIP sin referencias rotas.

No depender de una API real en la suite estándar.

## 22. Definition of Done
Una funcionalidad se considera terminada sólo cuando:
- está implementada;
- tiene pruebas;
- `ruff check .` pasa;
- `mypy src` pasa en el alcance configurado;
- `pytest` pasa;
- el README documenta su uso;
- no hay secretos;
- no hay rutas absolutas hardcodeadas;
- los errores son accionables.

## 23. Forma de trabajo para Claude Code
Antes de editar:
1. Leer este archivo.
2. Inspeccionar el repositorio.
3. Proponer un plan breve.
4. Implementar por incrementos pequeños.
5. Ejecutar pruebas al final de cada incremento.
6. Corregir antes de continuar.

No reescribir módulos completos cuando basta un cambio localizado.
No introducir componentes no solicitados.
No ocultar fallos ni reemplazar validaciones por mocks en producción.
