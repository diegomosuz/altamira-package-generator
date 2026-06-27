# Matriz de complejidad oficial

> **Fuente única de verdad:** `config/complexity_profiles.yaml`
>
> Todos los validadores, smoke tests y el comando `validate` usan exclusivamente los rangos
> definidos en ese archivo. No hay rangos en código fuente.

---

## Tabla resumen

| Dimensión | BAJA | MEDIA | ALTA | MUY_ALTA |
|---|---|---|---|---|
| Sistemas | 1 | 1–2 | 2–3 | 3–5 |
| Programas (total) | 3–6 | 8–18 | 20–40 | 40–80 |
| Copybooks (total) | 4–8 | 10–25 | 25–50 | 50–120 |
| JCL/Jobs | 1–3 | 2–6 | 8–15 | 15–30 |
| PROCs | 0–2 | 1–4 | 3–8 | 8–20 |
| Mapas BMS | 0–2 | 1–5 | 5–15 | 15–40 |
| Tablas DB2 | 2–4 | 5–10 | 10–20 | 20–40 |
| Reglas de negocio | 8–12 | 13–20 | 21–30 | 31–40 |
| LOC total paquete | 8 000–14 000 | 20 000–55 000 | 60 000–240 000 | 250 000–500 000 |
| LOC por programa | 500–4 000 | 2 000–8 000 | 4 000–9 000 | 3 500–5 500 |
| Ciclomática/programa | 2–26 | 27–32 | 33–41 | 42–78 |
| Ciclomática sistema (máx.) | 26 | 32 | 41 | 78 |
| Acoplamiento/programa | 2–20 | 14–60 | 40–200 | 100–500 |
| Acoplamiento/sistema | 5–51 | 52–277 | 278–1317 | 1318–5000 |

---

## Descripción de cada perfil

### BAJA

Una unidad funcional pequeña con un único sistema. Programas de estructura sencilla con pocas
reglas y baja densidad de acoplamiento. Típico de módulos de consulta o reportes simples.

### MEDIA

Una o dos unidades funcionales con complejidad moderada. Múltiples programas con flujos online
y batch, tablas DB2 y copybooks compartidos. Ciclomática significativamente superior a BAJA.

### ALTA

Dos o tres sistemas con alta densidad de programas, copybooks y tablas. Los programas tienen
lógica de negocio compleja (33–41 de ciclomática media) y alto acoplamiento. Típico de módulos
como Tarjetas o Préstamos complejos.

### MUY_ALTA

Tres a cinco sistemas con decenas de programas. LOC total supera 250 000. Ciclomática media
superior a 42. Representa áreas críticas de core bancario como liquidación o comercio exterior.

---

## Dimensiones de métricas

### LOC (Lines of Code)

Se cuentan **únicamente líneas con lógica de negocio** en los archivos COBOL generados.
Se excluyen: líneas vacías, comentarios, copybooks, DCLGEN, JCL y configuración.

```
LOC = líneas en columnas 8–72 que no son comentarios (* en col 7) ni líneas vacías
```

La métrica se calcula sobre los archivos reales del workspace; nunca desde valores declarados.

### Ciclomática

Por programa:

```
ciclomática = 1 + #IF + #WHEN + #UNTIL + #VARYING + #SEARCH
              + #ON SIZE ERROR + #INVALID KEY + #AT END
```

Se reporta la **mediana del sistema** (no la media) para evitar distorsión por outliers.

### Acoplamiento

Cuenta referencias únicas por programa:

```
acoplamiento = CALL internos + CALL externos declarados
             + tablas DB2 distintas accedidas
             + colas MQ distintas
             + datasets/archivos VSAM distintos
```

Múltiples referencias al mismo destino cuentan como uno solo.

---

## Regla `coincide`

`coincide = true` solo cuando se cumplen **todas** las condiciones simultáneamente:

```
coincide = (
    program_target_loc_met        # LOC real ≈ target_loc del blueprint
    AND package_loc_range_met     # LOC total ∈ [loc_system.min, loc_system.max]
    AND system_cyclomatic_range_met  # ciclomática mediana ∈ banda del perfil
    AND system_coupling_range_met    # acoplamiento por sistema ∈ rango
    AND quantity_matrix_met          # #programas, #copybooks, #tablas ∈ rangos
    AND package_generated            # ZIP + SHA-256 existen
    AND package_validated            # 0 errores de validación
    AND clasificacion == complejidad_solicitada  # el clasificador confirma el nivel
    AND validation_errors == 0
)
```

Si `coincide = false`, el smoke test reporta el motivo específico en `fail_reasons`.

---

## Clasificación de paquetes

El clasificador (`metrics/classifier.py`) asigna un nivel a cada paquete según sus métricas
reales. Esta clasificación es **independiente** de la complejidad solicitada y debe coincidir
con ella para que `coincide = true`.

Las bandas del clasificador para LOC son propiedades internas del clasificador y son distintas
de los rangos de validación del perfil. La fuente oficial de rangos de validación es siempre
`config/complexity_profiles.yaml`.
