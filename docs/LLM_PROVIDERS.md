# Proveedores LLM

El sistema usa el LLM exclusivamente para:
1. Generar el blueprint funcional (reglas, descripciones, flujos).
2. Proponer fragmentos semánticos acotados por programa (condiciones, acciones, mensajes).
3. Asistir en reparaciones semánticas puntuales.

Toda la lógica de dimensionamiento, nomenclatura, render, métricas y validación es
determinística y no depende del LLM.

Ver el diagrama de secuencia en [docs/DIAGRAMS.md — Secuencia OpenAI](DIAGRAMS.md#3-secuencia-de-generación-con-openai).

---

## Interfaz unificada

Todos los proveedores implementan el mismo protocolo:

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

---

## OpenAIProvider

Usa el SDK oficial de OpenAI con `chat.completions.create()` y schema JSON normalizado
explícito mediante `normalize_openai_strict_schema()`. La normalización garantiza que cada
objeto del schema tenga `additionalProperties: false` y `required` con todas sus propiedades,
cumpliendo el modo estricto de OpenAI Structured Outputs.

### Configuración

```dotenv
LLM_PROVIDER=openai
OPENAI_API_KEY=sk-...
OPENAI_MODEL=gpt-4o
```

Para generaciones largas (ALTA o MUY_ALTA) se recomienda aumentar el timeout:

```dotenv
LLM_TIMEOUT_SECONDS=300
LLM_MAX_RETRIES=5
```

### Comportamiento

- Usa `chat.completions.create()` con `response_format.type = "json_schema"` y `strict: true`
- Schema normalizado con `normalize_openai_strict_schema()` antes de cada llamada
- Timeout configurable: `LLM_TIMEOUT_SECONDS` (por defecto 120s)
- Reintentos en errores transitorios: `LLM_MAX_RETRIES` (por defecto 3)
- No registra la clave en logs; usa el SDK que maneja auth internamente
- Errores tipados: `LLMAuthError`, `LLMHTTPError`, `LLMTimeoutError`, etc.

### Validación real

La generación con `--provider openai` fue validada de punta a punta:
`STRUCTURAL_VALID: true`, `PROFILE_VALID: true`.

### Modelos recomendados

| Modelo | Calidad | Costo | Notas |
|---|---|---|---|
| `gpt-4o` | Alta | Alto | Structured Outputs estricto; recomendado |
| `gpt-4o-mini` | Media | Bajo | Más rápido, menor calidad semántica |

---

## PwcGatewayProvider

Invoca `POST {base_url}/chat/completions` con auth Bearer, API compatible con OpenAI
chat completions. Valida la respuesta localmente con Pydantic.

### Configuración

```dotenv
LLM_PROVIDER=pwc_gateway
PWC_GENAI_API_KEY=<clave>
PWC_GENAI_BASE_URL=https://gateway.example.com
PWC_GENAI_MODEL=openai.gpt-4o-2024-11-20
```

### Comportamiento

- Solo registra `esquema://host` de la URL (nunca paths ni tokens)
- Reintentos en errores transitorios
- Errores tipados: `LLMAuthError` (401/403), `LLMHTTPError`, `LLMConnectionError`

---

## FakeLLMProvider

Proveedor de pruebas que devuelve respuestas predefinidas desde archivos JSON de fixtures,
sin realizar ninguna llamada de red.

Se usa en:
- `pytest` (suite estándar)
- Smoke tests (`smoke-test` CLI y CI)
- Generación con `--blueprint-file` + `--semantic-fixtures`

No requiere configuración de variables de entorno.

---

## Modo fixture (sin LLM)

Cuando se pasan `--blueprint-file` y `--semantic-fixtures` al comando `generate`, el LLM
no se instancia en ningún momento:

```powershell
altamira-gen generate `
  --complexity BAJA `
  --unit "Prestamos" `
  --blueprint-file tests/fixtures/blueprints/prestamos_baja.json `
  --semantic-fixtures tests/fixtures/semantic/prestamos_baja `
  --seed 123
```

Este modo es completamente determinístico y reproducible.

---

## Caché LLM

Las respuestas LLM se pueden cachear localmente bajo `.cache/llm/`, indexadas por hash de:

```
proveedor + modelo + system_prompt + user_prompt + schema
```

Si existe una entrada de caché válida, se devuelve sin llamar al proveedor. Esto permite
reproducibilidad en generaciones sucesivas con el mismo contenido de prompts.

```powershell
# Limpiar caché
Remove-Item -Recurse .cache\llm\*
```

---

## Ver estado de configuración

```powershell
altamira-gen providers
```

Muestra qué proveedor está activo y si las claves están configuradas, sin exponer los valores.

---

## Límites de reproducibilidad

Con el mismo seed, blueprint, catálogos y prompts:
- **Con caché LLM activo**: reproducibilidad total.
- **Sin caché (LLM real)**: el render determinístico y las métricas son reproducibles, pero
  el LLM puede producir variaciones semánticas (condiciones, mensajes, descripciones).
- **Modo fixture**: reproducibilidad total, sin dependencia del LLM.
