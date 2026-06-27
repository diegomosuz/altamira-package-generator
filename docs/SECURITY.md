# Seguridad

---

## Datos sintéticos — principio fundamental

Este proyecto genera **únicamente datos sintéticos**. Ningún artefacto generado debe contener:

- Números de clientes, cuentas o contratos reales
- Datos personales de ningún tipo (nombres, DNI, CUIT, emails, teléfonos)
- Credenciales, claves, tokens o hashes de contraseñas reales
- Información financiera real de ninguna entidad

El validador `SecretAndSyntheticDataValidator` (código `SECRET-001/002`) escanea todos los
artefactos generados antes del empaquetado y bloquea el ZIP si detecta patrones de secretos.

---

## Gestión de claves API

### No commitear `.env`

`.env` está en `.gitignore`. Verificar que no está siendo trackeado:

```powershell
git status .env  # no debe aparecer
git ls-files .env  # debe devolver vacío
```

Si accidentalmente fue commiteado, rotar las claves inmediatamente.

### No exponer claves en logs

El sistema está diseñado para no registrar claves:
- `OpenAIProvider`: usa el SDK de OpenAI que maneja auth internamente
- `PwcGatewayProvider`: registra solo `esquema://host` de la URL (no paths ni tokens)
- El comando `providers` muestra `(configurada)` o `(no configurada)`, nunca el valor

### Variables de entorno válidas

```powershell
# Verificar configuración sin exponer valores
altamira-gen providers
```

---

## Protección ZIP Slip

Al leer ZIPs en `validate` e `inspect`, el sistema verifica que ningún nombre de entrada
escape del directorio base usando `Path.resolve()`:

```python
# Ejemplo: un arc_name malicioso "../../etc/passwd" sería rechazado
ZipSlipError: Path traversal detectado: '../../etc/passwd'
```

Esto previene extracciones maliciosas que podrían sobrescribir archivos del sistema.

---

## XML seguro

El sistema usa `xml.etree.ElementTree` sin procesamiento de entidades externas ni DTD:
- No hay llamadas a `ET.parse()` con recursos de red
- Los archivos XML son generados internamente o validados antes de procesarse
- La nota `# noqa: S314` en el código documenta que los datos son propios generados

---

## Límites de tamaño

El sistema no impone límites explícitos de tamaño de ZIP en la versión actual. Para
entornos productivos, se recomienda agregar una validación de tamaño antes de aceptar
ZIPs externos para procesamiento.

---

## Revisión antes de compartir paquetes

Antes de distribuir un paquete ZIP generado:

1. Ejecutar `validate` y confirmar `STRUCTURAL_VALID=true` y `PROFILE_VALID=true`
2. Verificar que el SHA-256 coincide con el registrado en `result.json`
3. Revisar visualmente el manifest para confirmar que la unidad y complejidad son correctas
4. Confirmar que no hay datos reales usando el validador `SECRET-001/002`

```powershell
altamira-gen validate output\packages\PAQ_...zip
altamira-gen inspect output\packages\PAQ_...zip
```

---

## Usuario no-root en Docker

La imagen Docker ejecuta como `appuser` (UID/GID 1001), no como root. Esto reduce el
impacto de una vulnerabilidad de escape de contenedor.

Los directorios mutables (`/app/output`, `/app/runs`, `/app/.cache`) pertenecen a `appuser`.

---

## Dependencias de terceros

Las dependencias se gestionan con versiones mínimas en `pyproject.toml`. Actualizar
regularmente para recibir parches de seguridad:

```powershell
pip list --outdated
pip install --upgrade <paquete>
```

Dependencias críticas desde perspectiva de seguridad:
- `httpx` (cliente HTTP para PwC Gateway)
- `openai` (SDK oficial)
- `pydantic` (validación de entrada)
- `lxml` / `xml.etree` (procesamiento XML)
