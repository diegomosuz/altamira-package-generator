# Diagramas y documentación visual

Diagramas Mermaid del generador sintético de paquetes Altamira.

> Los diagramas son documentación de referencia, no código ejecutable.
> Se renderizan automáticamente en GitHub, GitLab y VS Code (extensión Mermaid).

---

## Índice de diagramas

| Diagrama | Archivo | Descripción |
|---|---|---|
| [Arquitectura general](#1-arquitectura-general) | [architecture-overview.mmd](diagrams/architecture-overview.mmd) | Monolito modular con todos los componentes y sus relaciones |
| [Flujo de generate](#2-flujo-del-comando-generate) | [generate-flow.mmd](diagrams/generate-flow.mmd) | Flujo completo del comando `generate` con ramas y condiciones de error |
| [Secuencia OpenAI](#3-secuencia-de-generación-con-openai) | [openai-generate-sequence.mmd](diagrams/openai-generate-sequence.mmd) | UML sequence: 9 participantes, desde CLI hasta ZIP final |
| [Estructura del ZIP](#4-estructura-del-zip) | [package-structure.mmd](diagrams/package-structure.mmd) | Árbol de las cuatro capas + manifest.xml |
| [Flujo de validación](#5-flujo-de-validación) | [validation-flow.mmd](diagrams/validation-flow.mmd) | 14 validadores, ciclos de reparación, STRUCTURAL/PROFILE |
| [Matriz de complejidad](#6-matriz-de-complejidad) | [complexity-matrix.mmd](diagrams/complexity-matrix.mmd) | Los 4 perfiles × 9 dimensiones con rangos exactos |
| [Componentes internos](#7-componentes-internos) | [internal-components.mmd](diagrams/internal-components.mmd) | Grafo de dependencias entre paquetes Python |
| [Runbook operativo](#8-runbook-operativo) | [operations-runbook.mmd](diagrams/operations-runbook.mmd) | Flujo de operación desde instalación hasta evidencia de auditoría |
| [Límites de seguridad](#9-límites-de-seguridad) | [security-boundaries.mmd](diagrams/security-boundaries.mmd) | Claves, datos sintéticos, ZIP Slip y logging |

---

## Cómo visualizar

**GitHub / GitLab:** Los bloques ` ```mermaid ` se renderizan directamente en el navegador.

**VS Code:** Instalar la extensión [Mermaid Preview](https://marketplace.visualstudio.com/items?itemName=bierner.markdown-mermaid) o usar la extensión oficial de GitHub Markdown Preview.

**CLI local:**
```bash
npm install -g @mermaid-js/mermaid-cli
mmdc -i docs/diagrams/architecture-overview.mmd -o docs/diagrams/architecture-overview.svg
```

---

## 1. Arquitectura general

Monolito modular en Python 3.12. Sin base de datos, sin microservicios, sin interfaz web.
Ejecutable localmente o en Docker Desktop.

```mermaid
graph TD
    subgraph CLI["altamira-gen CLI — Typer"]
        GEN["generate"]
        VAL["validate"]
        INS["inspect"]
        PRV["providers"]
        SMK["smoke-test"]
    end

    subgraph PLAN["Planning — Fases 2-4"]
        QA["QuantityAllocator<br/>cantidades determinísticas por seed"]
        NA["PhysicalNameAllocator<br/>AR-PCRJM-MOD3-NNN3"]
        FP["FunctionalPlanner"]
        BV["BlueprintValidator"]
    end

    subgraph LLM["LLM Providers"]
        OAI["OpenAIProvider<br/>chat.completions — strict JSON schema"]
        PWC["PwcGatewayProvider<br/>POST /chat/completions — Bearer auth"]
        FAKE["FakeLLMProvider<br/>smoke-test y CI — sin red"]
    end

    AR["ArtifactRegistry<br/>única fuente de verdad para nombres físicos"]

    subgraph CORE["Pipeline de generación — Fases 5-7"]
        RC["RenderCoordinator<br/>Jinja2: COBOL, JCL, DDL, XML, CSV, BMS"]
        EC["ExpansionCoordinator<br/>LOC / ciclomática / acoplamiento"]
        ME["MetricsEngine<br/>métricas desde archivos reales en disco"]
        VS["ValidationSuite<br/>14 validadores independientes"]
        RP["RepairCoordinator<br/>hasta 3 ciclos de reparación"]
    end

    subgraph PKG["Packaging — Fase 8"]
        MB["ManifestBuilder<br/>manifest.xml"]
        PB["PackageBuilder<br/>ZIP atómico + SHA-256"]
    end

    RUNS["runs/run_id/<br/>request.json, blueprint.json,<br/>metrics.json, result.json"]
    OUT["output/packages/<br/>PAQ_ICBC_AR_..._BAJA_....zip"]

    GEN --> QA
    QA --> NA
    NA --> FP
    FP --> OAI
    FP --> PWC
    FP --> BV
    BV --> AR
    AR --> RC
    RC --> EC
    EC --> ME
    ME --> VS
    VS --> RP
    RP --> MB
    MB --> PB
    PB --> OUT
    GEN --> RUNS
    SMK --> FAKE
    SMK --> AR
    VAL --> OUT
    INS --> OUT
```

---

## 2. Flujo del comando generate

```mermaid
flowchart TD
    A([Usuario ejecuta altamira-gen generate]) --> B

    B["Validar GenerationRequest<br/>complejidad, unidad, provider, seed"]
    B --> C["QuantityAllocator + PhysicalNameAllocator<br/>cantidades y nombres determinísticos por seed"]
    C --> D{--blueprint-file?}

    D -- Sí --> E["Cargar blueprint desde disco<br/>sin invocar LLM"]
    D -- No --> F["FunctionalPlanner llama al LLM<br/>blueprint como respuesta Pydantic validada"]

    E --> G["BlueprintValidator<br/>valida cantidades, rangos, IDs, coherencia"]
    F --> G

    G --> H["ArtifactRegistry<br/>registrar todos los artefactos físicos"]
    H --> I{--semantic-fixtures?}

    I -- Sí --> J["Cargar SemanticModel<br/>desde fixtures en disco"]
    I -- No --> K["Generación determinística<br/>de SemanticModel por código"]

    J --> L["RenderCoordinator<br/>Jinja2: COBOL, copybooks, JCL, PROC,<br/>BMS, DDL, CSV, XML, Control-M"]
    K --> L

    L --> M["ExpansionCoordinator<br/>agregar párrafos hasta targets de<br/>LOC, ciclomática y acoplamiento"]
    M --> N["MetricsEngine<br/>LOC, ciclomática, acoplamiento<br/>medidos desde archivos reales"]
    N --> O["ValidationSuite<br/>14 validadores independientes"]

    O --> P{Errores de validación?}

    P -- No --> Q["ManifestBuilder<br/>manifest.xml con métricas e inventario"]
    P -- "Sí, ciclo ≤ 3" --> R["RepairCoordinator<br/>1. reparación determinística<br/>2. LLM para inconsistencias semánticas<br/>3. recalcular métricas + revalidar"]
    R --> O
    P -- "Sí, ciclos agotados" --> S[/"Exit 1 — ZIP no generado<br/>revisar validation-report.json"/]

    Q --> T["PackageBuilder<br/>ZIP atómico + ZIP_DEFLATED + SHA-256"]
    T --> U["result.json en runs/run_id/"]
    U --> V([ZIP disponible en output/packages/<br/>Exit 0])

    style S fill:#d32f2f,color:#fff
    style V fill:#388e3c,color:#fff
```

---

## 3. Secuencia de generación con OpenAI

```mermaid
sequenceDiagram
    actor Usuario
    participant CLI
    participant FunctionalPlanner
    participant OpenAIProvider
    participant ArtifactRegistry
    participant RenderCoordinator
    participant MetricsEngine
    participant ValidationSuite
    participant ManifestBuilder
    participant PackageBuilder

    Usuario->>CLI: altamira-gen generate --provider openai --complexity BAJA --unit Prestamos

    CLI->>FunctionalPlanner: create_blueprint(request, allocation)
    FunctionalPlanner->>OpenAIProvider: generate_json(system_prompt, user_prompt, PlannerResponse)
    Note over OpenAIProvider: normalize_openai_strict_schema(schema)<br/>chat.completions.create(response_format={type: json_schema, strict: true})
    OpenAIProvider-->>FunctionalPlanner: PlannerResponse (blueprint semántico)

    FunctionalPlanner->>FunctionalPlanner: BlueprintValidator.validate()
    FunctionalPlanner-->>CLI: PackageBlueprint validado y normalizado

    CLI->>ArtifactRegistry: construir desde blueprint
    ArtifactRegistry-->>CLI: registry con todos los artefactos registrados

    CLI->>RenderCoordinator: render_all() usando Jinja2 + SemanticModel
    Note over RenderCoordinator: COBOL, copybooks, JCL, PROC,<br/>BMS, DDL, CSV, XML, Control-M
    RenderCoordinator-->>CLI: workspace con artefactos en disco

    CLI->>MetricsEngine: compute() desde archivos reales en workspace
    MetricsEngine-->>CLI: PackageMetrics (LOC, ciclomática, acoplamiento)

    CLI->>ValidationSuite: run(ctx)
    Note over ValidationSuite: 14 validadores independientes
    ValidationSuite-->>CLI: ValidationReport

    alt ValidationReport con errores y ciclo menor 3
        CLI->>CLI: RepairCoordinator.run()
        Note over CLI: reparación determinística + LLM semántico
    end

    CLI->>ManifestBuilder: build() + write(manifest.xml)
    ManifestBuilder-->>CLI: manifest.xml con métricas, inventario y SHA-256 placeholder

    CLI->>PackageBuilder: build()
    Note over PackageBuilder: ZIP temporal → calcular SHA-256<br/>reescribir manifest.xml → ZIP final (os.replace)
    PackageBuilder-->>CLI: PackageBuildResult(zip_path, zip_sha256)

    CLI-->>Usuario: ZIP: output/packages/PAQ_...zip<br/>SHA-256: ...<br/>STRUCTURAL_VALID: true, PROFILE_VALID: true<br/>Exit 0
```

---

## 4. Estructura del ZIP

```mermaid
graph TD
    ZIP["PAQ_ICBC_AR_PRESTAMOS_BAJA_yyyymmdd_HHmmss.zip"]

    ZIP --> MANIFEST["manifest.xml<br/>metadatos, métricas, inventario completo, SHA-256"]
    ZIP --> L01["01-codigo/"]
    ZIP --> L02["02-parametria/"]
    ZIP --> L03["03-repositorio/"]
    ZIP --> L04["04-batch/"]

    L01 --> COBOL["cobol/<br/>ARPPRE001.cbl, ARPPRE002.cbl, ..."]
    L01 --> COPY["copybooks/<br/>ARCPRE001.cpy, ARCPRE002.cpy, ..."]
    L01 --> DCLGEN["dclgen/<br/>ARDPRE001.dclgen, ..."]
    L01 --> JCL["jcl/<br/>ARJPRE001.jcl, ARJPRE002.jcl, ..."]
    L01 --> PROC["procs/<br/>ARMPRE001.proc, ..."]
    L01 --> BMS["bms/<br/>ARBPRE001.bms, ..."]

    L02 --> DDL["ddl/<br/>TARPRE001.sql, TARPRE002.sql, ..."]
    L02 --> META["metadata/<br/>TARPRE001-meta.xml, ..."]
    L02 --> SNAP["snapshots/<br/>TARPRE001.csv, ..."]

    L03 --> MAPEO["mapeo-componentes.xml"]
    L03 --> VALID["validaciones/<br/>VALRN001.xml, VALRN002.xml, ..."]
    L03 --> OPER["operativas/<br/>OPRPRE001.xml, ..."]
    L03 --> DIAL["dialogos/<br/>DIAPRE001.xml, ..."]

    L04 --> CTM["controlm/<br/>ARJPRE001-ctm.xml, ..."]

    style ZIP fill:#1565c0,color:#fff
    style MANIFEST fill:#6a1b9a,color:#fff
    style L01 fill:#1b5e20,color:#fff
    style L02 fill:#1b5e20,color:#fff
    style L03 fill:#1b5e20,color:#fff
    style L04 fill:#1b5e20,color:#fff
```

---

## 5. Flujo de validación

```mermaid
flowchart TD
    START([Workspace generado]) --> SV

    subgraph SUITE["ValidationSuite — 14 validadores independientes"]
        SV["STRUCT-001..004<br/>StructureValidator<br/>4 capas, archivos registrados, integridad ZIP"]
        NV["NAME-001..003<br/>NamingValidator<br/>nomenclatura AR*, DCLGEN ARD*, tablas TAR*"]
        FV["FMT-001..002<br/>CobolFormatValidator<br/>cols 7-72, divisiones COBOL mínimas"]
        RV["REF-001..002<br/>CobolRefsValidator<br/>COPY y CALL existentes o externos declarados"]
        JV["JCL-001..002<br/>JclValidator<br/>programas referenciados en JCL existen"]
        CV["CTRL-001<br/>ControlMValidator<br/>jobs Control-M referencian JCL existentes"]
        SQ["SQL-001..004<br/>SqlValidator<br/>EXEC SQL vs DDL y columnas, DCLGEN coherente"]
        TV["TRACE-001..004<br/>TraceabilityValidator<br/>regla RN-NNN → programa → párrafo → XML → tabla"]
        XV["XML-001..003<br/>XmlValidator<br/>bien formado, sin tokens Jinja2, sin DTD externo"]
        SNV["SNAP-001<br/>SnapshotValidator<br/>CSV columnas y tipos coherentes con DDL"]
        MV["METRIC-001..004<br/>MetricsValidator<br/>LOC, ciclomática, acoplamiento dentro de rango"]
        SEC["SECRET-001..002<br/>SecretAndSyntheticDataValidator<br/>sin API keys ni datos personales reales"]
        REP["REPO-001..003<br/>RepositoryValidator<br/>operativas, diálogos y validaciones XML coherentes"]
        UN["UNIQUE-001<br/>UniqueNamesValidator<br/>sin nombres físicos duplicados"]
    end

    SV --> NV --> FV --> RV --> JV --> CV --> SQ --> TV --> XV --> SNV --> MV --> SEC --> REP --> UN

    UN --> AGG["Agregar todos los ValidationIssue<br/>clasificados como ERROR o WARNING"]
    AGG --> CHECK{Hay ERRORs?}

    CHECK -- No --> PASS["ValidationReport error_count=0<br/>ZIP puede generarse"]
    CHECK -- "Sí — ciclo ≤ 3" --> REPAIR["RepairCoordinator<br/>determinístico + LLM semántico"]
    REPAIR --> SV
    CHECK -- "Sí — ciclos agotados" --> FAIL["ValidationReport error_count > 0<br/>ZIP bloqueado — Exit 1"]

    PASS --> ZIP_VAL["altamira-gen validate ZIP<br/>post-generación"]
    ZIP_VAL --> STRUCT_F["STRUCTURAL_VALID<br/>ZIP íntegro, manifest.xml presente,<br/>XML bien formado, sin ZIP Slip"]
    ZIP_VAL --> PROF_F["PROFILE_VALID<br/>LOC, programas, copybooks, tablas,<br/>ciclomática dentro de rango del perfil"]

    STRUCT_F --> NOTE1["STRUCTURAL_VALID=true<br/>no implica PROFILE_VALID=true"]
    PROF_F --> NOTE2["PROFILE_VALID solo se evalúa<br/>cuando STRUCTURAL_VALID=true"]

    style PASS fill:#388e3c,color:#fff
    style FAIL fill:#d32f2f,color:#fff
    style NOTE1 fill:#f57c00,color:#fff
    style NOTE2 fill:#1565c0,color:#fff
```

---

## 6. Matriz de complejidad

Rangos exactos de `config/complexity_profiles.yaml`.

```mermaid
mindmap
  root((Matriz de Complejidad<br/>altamira-gen))
    BAJA
      Sistemas: 1
      Programas: 3-6
      Copybooks: 4-8
      Tablas: 2-4
      JCL: 1-3 / PROCs: 0-2
      LOC total: 8K-14K
      LOC por programa: 500-4 000
      Ciclomática: mediana ≤ 26
      Acoplamiento: 2-20
    MEDIA
      Sistemas: 1-2
      Programas: 8-18
      Copybooks: 10-25
      Tablas: 5-10
      JCL: 2-6 / PROCs: 1-4
      LOC total: 20K-55K
      LOC por programa: 2 000-8 000
      Ciclomática: mediana 27-32
      Acoplamiento: 14-60
    ALTA
      Sistemas: 2-3
      Programas: 20-40
      Copybooks: 25-50
      Tablas: 10-20
      JCL: 8-15 / PROCs: 3-8
      LOC total: 60K-240K
      LOC por programa: 4 000-9 000
      Ciclomática: mediana 33-41
      Acoplamiento: 40-200
    MUY_ALTA
      Sistemas: 3-5
      Programas: 40-80
      Copybooks: 50-120
      Tablas: 20-40
      JCL: 15-30 / PROCs: 8-20
      LOC total: 250K-500K
      LOC por programa: 3 500-5 500
      Ciclomática: mediana 42-78
      Acoplamiento: 100-500
```

---

## 7. Componentes internos

```mermaid
graph TD
    CLI["cli.py<br/>punto de entrada Typer"]

    subgraph INFRA["Infraestructura"]
        CONFIG["config<br/>Settings, lru_cache, env vars"]
        PATHS["_paths<br/>resolución de rutas en Docker"]
    end

    subgraph DOMAIN["domain"]
        MODELS["models<br/>GenerationRequest, ComplexityProfile,<br/>MetricsReport, ValidationIssue, ..."]
        BP_MOD["blueprint<br/>PackageBlueprint, SystemBlueprint,<br/>ProgramBlueprint, BusinessRule, ..."]
    end

    subgraph LLM_PKG["llm"]
        PROTO["LLMProvider Protocol<br/>generate_json(...)"]
        OAI_P["OpenAIProvider"]
        PWC_P["PwcGatewayProvider"]
        FAKE_P["FakeLLMProvider"]
        SCHEMA_M["_schema<br/>normalize_openai_strict_schema"]
        RETRY_M["_retry<br/>with_retry para errores transitorios"]
        CACHE_M["_cache<br/>LLMCache — JSON en .cache/llm/"]
    end

    subgraph PLAN_PKG["planning"]
        QA_P["QuantityAllocator"]
        NA_P["PhysicalNameAllocator"]
        FP_P["FunctionalPlanner"]
        BV_P["BlueprintValidator"]
        CPR["ComplexityProfileRepository<br/>complexity_profiles.yaml"]
    end

    REGISTRY["registry<br/>ArtifactRegistry<br/>única fuente de verdad"]

    subgraph GEN_PKG["generation"]
        P5["Phase5Service"]
        RCO["RenderCoordinator"]
        SB["SemanticBuilder"]
    end

    subgraph EXP_PKG["expansion"]
        ECOORD["ExpansionCoordinator"]
        LOC_E["LocExpander"]
        CYC_E["CyclomaticExpander"]
        COUP_E["CouplingExpander"]
    end

    subgraph METRICS_PKG["metrics"]
        ME_P["MetricsEngine"]
        CLS["PackageClassifier"]
    end

    subgraph VALID_PKG["validation"]
        VS_P["ValidationSuite"]
        V14["14 validadores independientes"]
    end

    subgraph REPAIR_PKG["repair"]
        RCO2["RepairCoordinator"]
    end

    subgraph PKG_PKG["packaging"]
        PB_P["PackageBuilder"]
        MB_P["ManifestBuilder"]
        ZI_P["ZipInspector"]
    end

    SMOKE_PKG["smoke<br/>SmokeTestRunner — FakeLLMProvider"]

    CLI --> CONFIG
    CLI --> PLAN_PKG
    CLI --> LLM_PKG
    CLI --> REGISTRY
    CLI --> GEN_PKG
    CLI --> VALID_PKG
    CLI --> REPAIR_PKG
    CLI --> PKG_PKG
    CLI --> SMOKE_PKG

    OAI_P --> SCHEMA_M
    OAI_P --> RETRY_M
    OAI_P --> CACHE_M
    PWC_P --> RETRY_M
    PWC_P --> CACHE_M

    PLAN_PKG --> DOMAIN
    PLAN_PKG --> LLM_PKG
    GEN_PKG --> REGISTRY
    GEN_PKG --> EXP_PKG
    GEN_PKG --> METRICS_PKG
    REPAIR_PKG --> VALID_PKG
    PKG_PKG --> METRICS_PKG
    SMOKE_PKG --> GEN_PKG
    SMOKE_PKG --> VALID_PKG
    SMOKE_PKG --> PKG_PKG
```

---

## 8. Runbook operativo

```mermaid
flowchart TD
    START([Inicio de operación]) --> INSTALL

    INSTALL["1. Preparar entorno<br/>python -m venv .venv<br/>pip install -e .[dev]<br/>Copiar .env.example a .env"]
    INSTALL --> PROVIDERS["2. altamira-gen providers<br/>verificar Configuración: COMPLETA"]

    PROVIDERS --> PRV_OK{Proveedor OK?}
    PRV_OK -- "No — INCOMPLETA" --> FIX_ENV["Configurar .env con API key<br/>NUNCA en consola compartida<br/>NUNCA en git"]
    FIX_ENV --> PROVIDERS
    PRV_OK -- Sí --> GENERATE

    GENERATE["3. altamira-gen generate<br/>--complexity X --unit Y<br/>--provider Z --seed N --output ./output"]
    GENERATE --> GEN_OK{ZIP creado en output/packages/?}

    GEN_OK -- "No — Exit 1" --> DIAG_GEN["Revisar runs/run_id/validation-report.json<br/>identificar ERRORs y códigos de validador"]
    DIAG_GEN --> GENERATE

    GEN_OK -- Sí --> VALIDATE["4. altamira-gen validate ZIP<br/>STRUCTURAL_VALID + PROFILE_VALID"]
    VALIDATE --> VAL_OK{Ambos flags true?}

    VAL_OK -- No --> DIAG_VAL["Revisar flags y mensajes de error"]
    DIAG_VAL --> GENERATE

    VAL_OK -- Sí --> INSPECT["5. altamira-gen inspect ZIP<br/>revisar metadatos, métricas e inventario"]
    INSPECT --> EVIDENCE["6. Conservar evidencia en runs/run_id/<br/>result.json, blueprint.json,<br/>metrics.json, validation-report.json"]

    EVIDENCE --> SMOKE["7. Smoke test periódico<br/>altamira-gen smoke-test<br/>--profiles BAJA,MEDIA,ALTA,MUY_ALTA"]
    SMOKE --> SMOKE_OK{overall_status: PASS?}

    SMOKE_OK -- No --> DIAG_SMOKE["Revisar fail_reasons en smoke report"]
    DIAG_SMOKE --> SMOKE

    SMOKE_OK -- Sí --> DONE([Operación completada])

    style DONE fill:#388e3c,color:#fff
    style FIX_ENV fill:#bf360c,color:#fff
```

---

## 9. Límites de seguridad

```mermaid
graph TD
    subgraph EXTERNAL["Externo — fuera del repositorio"]
        ENV_FILE[".env<br/>API keys — NUNCA en git<br/>excluido por .gitignore"]
        APIS["APIs externas<br/>OpenAI / PwC GenAI Gateway"]
    end

    subgraph APP["Aplicación — altamira-gen"]
        ENV_LOAD["pydantic-settings<br/>carga .env en runtime<br/>sin lectura directa de claves"]
        LOG["Logging<br/>solo esquema://host de URLs<br/>sin payloads completos<br/>sin claves en ningún nivel"]
        SYNTH["Datos sintéticos<br/>generados por LLM + Jinja2<br/>sin datos reales de personas"]

        subgraph VAL_SEC["Validadores de seguridad — pre-ZIP"]
            SEC1["SECRET-001<br/>API keys, tokens, credenciales<br/>en artefactos generados"]
            SEC2["SECRET-002<br/>DNI, SSN, email real<br/>en artefactos generados"]
        end

        subgraph ZIP_SEC["Seguridad del empaquetado"]
            SLIP["ZIP Slip protection<br/>_safe_arc_name() verifica<br/>que paths no escapen destino"]
            XML_SEC["XML seguro<br/>sin DTD externo<br/>sin entidades expandidas"]
            ATOMIC["Escritura atómica<br/>ZIP temporal + os.replace"]
        end
    end

    subgraph OUTPUT["Salida"]
        PKG_OUT["output/packages/PAQ_*.zip<br/>SHA-256 embebido en manifest.xml"]
        RUNS_OUT["runs/run_id/<br/>result.json, blueprint.json<br/>solo metadatos — sin claves"]
    end

    subgraph GITIGNORE_GRP["Ignorados por .gitignore"]
        GI1[".env"]
        GI2["output/"]
        GI3["runs/"]
        GI4[".cache/llm/"]
    end

    ENV_FILE --> ENV_LOAD
    ENV_LOAD --> APIS
    APIS --> LOG
    SYNTH --> VAL_SEC
    VAL_SEC --> ZIP_SEC
    ZIP_SEC --> PKG_OUT
    PKG_OUT --> RUNS_OUT

    ENV_FILE -. ignorado .-> GI1
    PKG_OUT -. ignorado .-> GI2
    RUNS_OUT -. ignorado .-> GI3

    style EXTERNAL fill:#4a148c,color:#fff
    style APP fill:#0d47a1,color:#fff
    style OUTPUT fill:#1b5e20,color:#fff
    style GITIGNORE_GRP fill:#37474f,color:#fff
```

---

## Notas

- Los rangos de la matriz de complejidad provienen de `config/complexity_profiles.yaml`, única fuente de verdad.
- El diagrama de secuencia describe el flujo con `--provider openai`. Con `FakeLLMProvider` el paso `OpenAIProvider` se reemplaza por respuestas desde fixtures en disco.
- `STRUCTURAL_VALID` y `PROFILE_VALID` son flags independientes; un ZIP puede ser estructuralmente válido pero fuera de rango de perfil.
- Los artefactos generados son sintéticos Altamira-like y no contienen código bancario productivo certificado para compilar en IBM z/OS.

---

Desarrollado por el equipo AI Factory Argentina de PwC.
