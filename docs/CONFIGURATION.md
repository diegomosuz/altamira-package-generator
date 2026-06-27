# Configuración

La aplicación se configura exclusivamente mediante variables de entorno cargadas desde `.env`
(o inyectadas directamente en el entorno). No hay archivo de configuración con secretos.

---

## Variables de entorno

Ver `.env.example` para la plantilla completa.

```powershell
Copy-Item .env.example .env
# Editar .env con las claves reales
```

### Proveedor LLM

| Variable | Por defecto | Valores válidos | Descripción |
|---|---|---|---|
| `LLM_PROVIDER` | `openai` | `openai`, `pwc_gateway` | Proveedor activo |
| `LLM_TIMEOUT_SECONDS` | `120` | entero ≥ 1 | Timeout en segundos por llamada |
| `LLM_MAX_RETRIES` | `3` | entero ≥ 0 | Reintentos en errores transitorios |

### OpenAI

| Variable | Por defecto | Descripción |
|---|---|---|
| `OPENAI_API_KEY` | vacío | Clave de API de OpenAI. Requerida para usar este proveedor |
| `OPENAI_MODEL` | `gpt-4o` | Modelo a usar (ej. `gpt-4o-mini`, `gpt-4-turbo`) |

### PwC GenAI Gateway

| Variable | Por defecto | Descripción |
|---|---|---|
| `PWC_GENAI_API_KEY` | vacío | Clave Bearer del gateway. Requerida para este proveedor |
| `PWC_GENAI_BASE_URL` | vacío | URL base (ej. `https://gateway.example.com`). Requerida |
| `PWC_GENAI_MODEL` | `openai.gpt-4o-2024-11-20` | Identificador de modelo en el gateway |

### Directorios de trabajo

| Variable | Por defecto | Descripción |
|---|---|---|
| `ALTAMIRA_GEN_OUTPUT_DIR` | `./output` | Directorio base para ZIPs y workspaces |
| `ALTAMIRA_GEN_RUNS_DIR` | `./runs` | Directorio de metadatos de ejecuciones |
| `ALTAMIRA_GEN_CACHE_DIR` | `./.cache/llm` | Caché local de respuestas LLM |

---

## Modo sin LLM (fixture-based)

No requiere ninguna variable de entorno de proveedor. Pasar `--blueprint-file` y
`--semantic-fixtures` al comando `generate`. Ver [USAGE_CLI.md](USAGE_CLI.md).

---

## Caché LLM

Cuando `ALTAMIRA_GEN_CACHE_DIR` está configurado, las respuestas LLM se guardan como archivos
JSON bajo esa ruta, indexados por hash de `proveedor + modelo + prompt + schema`.

El caché es transparente: si existe una entrada válida, se usa sin llamar al proveedor.
Si se quiere forzar una llamada nueva, eliminar el archivo de caché correspondiente.

```powershell
Remove-Item -Recurse .cache\llm\*
```

---

## Catálogos locales

Los catálogos están en `config/` y son parte del proyecto (versionados en git):

| Archivo | Propósito |
|---|---|
| `config/complexity_profiles.yaml` | Matriz oficial de rangos por perfil — **única fuente de verdad** |
| `config/unit_modules.yaml` | Catálogo de unidades funcionales bancarias y sus códigos de módulo |
| `config/regulations_catalog.yaml` | Referencias regulatorias permitidas (no se puede inventar normativa) |
| `config/external_programs.yaml` | Programas externos declarados (puede ser referenciado desde COBOL) |

Para agregar una unidad funcional nueva, editar `config/unit_modules.yaml`. Ver
[CONTRIBUTING.md](../CONTRIBUTING.md).

---

## Seguridad de configuración

- Nunca commitear `.env` (está en `.gitignore`)
- Las claves no se registran en logs — el logger solo registra el `sanitized_url` del gateway
- El comando `providers` muestra el estado de configuración sin exponer valores
- Ver [SECURITY.md](SECURITY.md) para más detalles
