# Guía de inicio rápido (10 minutos)

Esta guía lleva al desarrollador desde cero hasta generar, validar e inspeccionar un paquete
Altamira sintético en menos de 10 minutos.

> **Advertencia:** este proyecto genera paquetes *sintéticos Altamira-like*. Los artefactos
> (COBOL, JCL, DDL, etc.) son coherentes estructuralmente pero no son código bancario productivo
> certificado para compilar o ejecutar en IBM z/OS.

---

## 1. Requisitos previos

- Python 3.12 o superior
- Windows PowerShell 7+ (o bash en Linux/macOS)
- Docker Desktop (solo si se ejecuta en contenedor)
- Git

---

## 2. Clonar e instalar

```powershell
git clone <repo-url> altamira-package-generator
cd altamira-package-generator

python -m venv .venv
.\.venv\Scripts\Activate.ps1

pip install -e ".[dev]"
```

Verificar la instalación:

```powershell
altamira-gen --help
```

Salida esperada:

```
Usage: altamira-gen [OPTIONS] COMMAND [ARGS]...

 Generador sintético de paquetes Altamira para core bancario IBM z/OS.

Commands:
  generate    Genera un paquete sintético Altamira .zip ...
  validate    Valida la estructura y coherencia de un workspace o ZIP ...
  inspect     Muestra un resumen del contenido de un paquete ...
  providers   Muestra la configuración activa de proveedores LLM ...
  smoke-test  Ejecuta smoke tests para los perfiles solicitados ...
```

---

## 3. Configurar variables de entorno (opcional para modo fixture)

```powershell
Copy-Item .env.example .env
```

Para este tutorial no se necesita una clave LLM real, ya que se usan fixtures.

---

## 4. Generar paquete BAJA con fixtures (sin LLM)

```powershell
altamira-gen generate `
  --complexity BAJA `
  --unit "Prestamos" `
  --blueprint-file tests/fixtures/blueprints/prestamos_baja.json `
  --semantic-fixtures tests/fixtures/semantic/prestamos_baja `
  --seed 123 `
  --output ./output
```

Al finalizar se imprime la ruta del ZIP generado y su SHA-256:

```
[altamira-gen] ZIP: output\packages\PAQ_ICBC_AR_PRESTAMOS_BAJA_<ts>.zip
[altamira-gen] SHA-256: <hash>
[altamira-gen] Generación completada
```

---

## 5. Validar el ZIP

```powershell
$zip = (Get-ChildItem output\packages -Name | Select-Object -Last 1)
altamira-gen validate "output\packages\$zip"
```

Salida esperada:

```
[altamira-gen] STRUCTURAL_VALID: true
[altamira-gen] PROFILE_VALID:    true
[altamira-gen] ZIP válido — estructura y perfil correctos
```

---

## 6. Inspeccionar el ZIP

```powershell
altamira-gen inspect "output\packages\$zip"
```

Muestra los metadatos del manifest y el listado de archivos con sus tamaños.

---

## 7. Correr smoke test completo

```powershell
altamira-gen smoke-test --profiles BAJA,MEDIA --seed 42
```

Para los cuatro perfiles (tarda varios minutos en ALTA/MUY_ALTA):

```powershell
altamira-gen smoke-test --profiles BAJA,MEDIA,ALTA,MUY_ALTA --seed 42
```

El reporte se escribe en `runs/smoke-tests/<timestamp>/report.json`.

---

## Próximos pasos

- [Instalación detallada](INSTALLATION.md)
- [Comandos CLI completos](USAGE_CLI.md)
- [Configuración de proveedores LLM](LLM_PROVIDERS.md)
- [Ejecutar con Docker](DOCKER.md)
- [Correr tests](TESTING.md)
