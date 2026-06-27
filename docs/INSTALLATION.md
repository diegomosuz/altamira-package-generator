# Instalación

## Requisitos

| Componente | Versión mínima | Notas |
|---|---|---|
| Python | 3.12 | Probado con 3.12 y 3.13 |
| pip | 24+ | Actualizar con `pip install --upgrade pip` |
| Docker Desktop | 4.x | Solo para ejecución en contenedor |
| Git | 2.x | Para clonar el repositorio |

---

## Instalación local (Windows PowerShell)

### 1. Clonar el repositorio

```powershell
git clone <repo-url> altamira-package-generator
cd altamira-package-generator
```

### 2. Crear entorno virtual

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Verificar Python:

```powershell
python --version  # debe ser >= 3.12
```

### 3. Instalar la aplicación en modo editable

```powershell
pip install -e ".[dev]"
```

Esto instala tanto la aplicación (`altamira-gen`) como las herramientas de desarrollo
(`pytest`, `ruff`, `mypy`, `types-PyYAML`).

### 4. Verificar la instalación

```powershell
altamira-gen --help
python -m pytest --collect-only -q | Select-Object -Last 3
```

---

## Instalación local (Linux / macOS)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
altamira-gen --help
```

---

## Configuración de variables de entorno

Copiar la plantilla:

```powershell
Copy-Item .env.example .env
```

Editar `.env` con las claves necesarias. Ver [CONFIGURATION.md](CONFIGURATION.md) para el
detalle de cada variable.

**Importante:** `.env` está en `.gitignore`. Nunca commitearlo.

---

## Directorios creados en runtime

La aplicación crea estos directorios automáticamente al ejecutarse:

```
output/           Paquetes ZIP generados
output/packages/  ZIPs finales
output/workspace/ Workspaces intermedios
runs/             Metadatos de cada ejecución
.cache/llm/       Caché local de respuestas LLM
```

---

## Problemas comunes

### `altamira-gen` no se encuentra

El entorno virtual no está activado o la instalación editable falló.

```powershell
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
```

### `ModuleNotFoundError: No module named 'altamira_gen'`

Mismo problema. Verificar que el entorno esté activado:

```powershell
where altamira-gen  # debe apuntar a .venv\Scripts\altamira-gen
```

### Error de encoding en Windows

Agregar al perfil de PowerShell o al inicio de la sesión:

```powershell
$env:PYTHONUTF8 = "1"
```

### `pip install -e .` falla con hatchling

Actualizar pip y hatchling:

```powershell
pip install --upgrade pip hatchling
pip install -e ".[dev]"
```

### Python 3.11 o anterior

El proyecto requiere Python 3.12+ (uso de `StrEnum`, `match`, PEP 695). Instalar Python 3.12
desde [python.org](https://www.python.org/downloads/) y crear el entorno con esa versión:

```powershell
py -3.12 -m venv .venv
```
