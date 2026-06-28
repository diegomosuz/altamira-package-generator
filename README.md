# altamira-gen

Generador sintético de paquetes Altamira para core bancario IBM z/OS.

> **Advertencia:** este proyecto genera paquetes *sintéticos Altamira-like*. Los artefactos
> (COBOL, JCL, DDL, BMS, XML, CSV) son coherentes estructuralmente y semánticamente dentro del
> subconjunto generado, pero **no son código bancario productivo certificado para compilar o
> ejecutar en IBM z/OS**. No contienen datos reales ni código propietario.

> Estado actual: **Fase 10 — Auditoría final completada. Estado: APROBADO.**

---

## ¿Qué hace?

Genera paquetes `.zip` con artefactos COBOL, JCL, DDL, BMS, XML y CSV coherentes para una
unidad funcional bancaria, con cuatro niveles de complejidad: `BAJA`, `MEDIA`, `ALTA` y
`MUY_ALTA`.

Cada paquete incluye:
- Programas COBOL con reglas de negocio trazables
- Copybooks, DCLGEN, JCL, PROCs, mapas BMS
- Tablas DB2 con DDL, snapshots CSV y metadatos XML
- Repositorio de operativas, diálogos y validaciones XML
- Definiciones Control-M para scheduling batch
- `manifest.xml` con métricas, inventario y SHA-256

---

## Instalación rápida

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
altamira-gen --help
```

---

## Ejecución rápida (sin LLM)

```powershell
altamira-gen generate `
  --complexity BAJA `
  --unit "Prestamos" `
  --blueprint-file tests/fixtures/blueprints/prestamos_baja.json `
  --semantic-fixtures tests/fixtures/semantic/prestamos_baja `
  --seed 123 `
  --output ./output
```

---

## Generación con OpenAI

> **Advertencia:** nunca pegue su API key en la consola compartida ni en commits.

1. Verificar la configuración del proveedor:
   ```powershell
   altamira-gen providers
   ```
   Debe mostrar `Configuración: COMPLETA` para OpenAI.

2. Generar el paquete:
   ```powershell
   altamira-gen generate `
     --complexity BAJA `
     --unit "Prestamos" `
     --provider openai `
     --seed 123 `
     --output ./output
   ```

3. Validar e inspeccionar:
   ```powershell
   $zip = (Get-ChildItem output\packages -Name | Sort-Object | Select-Object -Last 1)
   altamira-gen validate "output\packages\$zip"
   altamira-gen inspect "output\packages\$zip"
   ```

La generación con `--provider openai` fue validada de punta a punta:
`STRUCTURAL_VALID: true`, `PROFILE_VALID: true`.

---

## Smoke test

```powershell
altamira-gen smoke-test --profiles BAJA,MEDIA,ALTA,MUY_ALTA --seed 42
```

Resultado esperado: `overall_status: PASS, profiles_passed: 4`.

---

## Validar e inspeccionar un ZIP

```powershell
$zip = (Get-ChildItem output\packages -Name | Select-Object -Last 1)
altamira-gen validate "output\packages\$zip"
altamira-gen inspect "output\packages\$zip"
```

---

## Arquitectura resumida

```
CLI (Typer)
  → QuantityAllocator + PhysicalNameAllocator
  → FunctionalPlanner [LLM opcional]
  → ArtifactRegistry
  → RenderCoordinator (Jinja2)
  → ExpansionCoordinator (LOC / ciclomática / acoplamiento)
  → MetricsEngine
  → ValidationSuite (14 validadores)
  → RepairCoordinator (≤3 ciclos)
  → ManifestBuilder + PackageBuilder (ZIP + SHA-256)
```

Monolito modular en Python 3.12. Sin base de datos, sin microservicios, sin interfaz web.
Ejecutable localmente o en Docker Desktop.

---

## Stack

| Componente | Tecnología |
|---|---|
| CLI | Typer |
| Modelos | Pydantic v2 |
| Templates | Jinja2 |
| Catálogos | PyYAML |
| Cliente HTTP (PwC) | httpx |
| SDK LLM | openai |
| XML | lxml / ElementTree |
| SQL | sqlglot |
| Tests | pytest |
| Lint | ruff |
| Tipos | mypy |

---

## Comandos CLI

| Comando | Propósito |
|---|---|
| `generate` | Genera un paquete ZIP con artefactos Altamira |
| `validate` | Verifica estructura y perfil de un ZIP |
| `inspect` | Muestra metadatos y contenido de un ZIP |
| `providers` | Muestra estado de proveedores LLM sin exponer claves |
| `smoke-test` | Verifica los cuatro perfiles sin LLM real |

---

## Documentación

| Documento | Descripción |
|---|---|
| [docs/DIAGRAMS.md](docs/DIAGRAMS.md) | Diagramas Mermaid: arquitectura, flujos, validación, seguridad |
| [docs/GETTING_STARTED.md](docs/GETTING_STARTED.md) | Guía de inicio rápido (10 minutos) |
| [docs/INSTALLATION.md](docs/INSTALLATION.md) | Instalación detallada |
| [docs/USAGE_CLI.md](docs/USAGE_CLI.md) | Referencia completa de comandos CLI |
| [docs/CONFIGURATION.md](docs/CONFIGURATION.md) | Variables de entorno y catálogos |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Arquitectura y módulos |
| [docs/PACKAGE_SPEC.md](docs/PACKAGE_SPEC.md) | Especificación del ZIP generado |
| [docs/COMPLEXITY_MATRIX.md](docs/COMPLEXITY_MATRIX.md) | Matriz oficial de complejidad |
| [docs/VALIDATION.md](docs/VALIDATION.md) | Validadores y flags STRUCTURAL/PROFILE |
| [docs/LLM_PROVIDERS.md](docs/LLM_PROVIDERS.md) | OpenAI, PwC Gateway, FakeLLMProvider |
| [docs/DOCKER.md](docs/DOCKER.md) | Ejecución con Docker Desktop |
| [docs/TESTING.md](docs/TESTING.md) | Suite de tests y criterios de aprobación |
| [docs/OPERATIONS_RUNBOOK.md](docs/OPERATIONS_RUNBOOK.md) | Runbook operativo |
| [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md) | Problemas comunes y soluciones |
| [docs/SECURITY.md](docs/SECURITY.md) | Seguridad y datos sintéticos |
| [docs/RELEASE_PROCESS.md](docs/RELEASE_PROCESS.md) | Proceso de release y checklist |
| [docs/HANDOVER.md](docs/HANDOVER.md) | Handover técnico para otro equipo |
| [SPEC_DECISIONS.md](SPEC_DECISIONS.md) | Decisiones de interpretación de especificación |
| [FINAL_AUDIT_REPORT.md](FINAL_AUDIT_REPORT.md) | Auditoría final Fase 10 |
| [CONTRIBUTING.md](CONTRIBUTING.md) | Guía de contribución |
| [CHANGELOG.md](CHANGELOG.md) | Historial de cambios |

---

## Requisitos

- Python ≥ 3.12
- Docker Desktop 4.x (para ejecución en contenedor)

---

## Variables de entorno

Copiar `.env.example` a `.env` y configurar:

```dotenv
LLM_PROVIDER=openai
OPENAI_API_KEY=
OPENAI_MODEL=gpt-4o
```

La generación sin LLM (usando `--blueprint-file` y `--semantic-fixtures`) no requiere claves.

---

## Ejecución con Docker

```powershell
docker build -t altamira-gen:local .
docker run --rm altamira-gen:local --help

docker run --rm `
  -v "${PWD}/output:/app/output" `
  -v "${PWD}/runs:/app/runs" `
  altamira-gen:local `
  smoke-test --profiles BAJA,MEDIA,ALTA,MUY_ALTA
```

Ver [docs/DOCKER.md](docs/DOCKER.md) para más opciones.

---

## Desarrollo

```powershell
python -m ruff check .
python -m mypy src
python -m pytest
altamira-gen smoke-test --profiles BAJA,MEDIA,ALTA,MUY_ALTA --seed 42
```

Los cuatro comandos deben pasar antes de cualquier merge.

---

## Créditos

Desarrollado por el equipo AI Factory Argentina de PwC.
