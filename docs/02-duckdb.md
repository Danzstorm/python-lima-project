# 02. Limpiar y consultar con DuckDB

**Objetivo:** convertir el CSV en una tabla confiable y consultarla con SQL.

## Concepto

En un CSV todo es texto: `"9"` es mayor que `"10"`. Una base de datos sabe qué es número y qué es fecha. **DuckDB** hace eso en un solo archivo, sin instalar un servidor.

```text
uv add duckdb
```

## Construcción: `pipeline/database.py`

**1. Rutas y carga.** Leemos todo como texto para decidir nosotros cada conversión.

✍️ Escribir en `pipeline/database.py`:

```python
"""Turn the raw CSV into a clean, typed DuckDB table."""

import os
from pathlib import Path

import duckdb

from pipeline.ingest import RAW_CSV

DB_PATH = Path(__file__).parent.parent / "data" / "earthquakes.duckdb"

CREATE_RAW = """
CREATE OR REPLACE TEMP TABLE raw AS
SELECT * FROM read_csv(?, header = true, all_varchar = true)
"""
```

**2. Limpiar.** Este SQL es largo: pégalo y léelo con calma.

- `CAST` convierte texto en números y fechas.
- `AT TIME ZONE` calcula la hora de Lima. Un sismo a las 3:00 UTC ocurrió la noche anterior en el Perú.
- `CASE` clasifica la profundidad.
- `QUALIFY` elimina repetidos y conserva la versión más reciente.

📋 Pegar en `pipeline/database.py`:

```python
# "reference_country" is the country named in the USGS place text. It tells us
# the nearest reference town, NOT on which side of a border the earthquake was.
CREATE_CLEAN = """
CREATE OR REPLACE TABLE earthquakes AS
SELECT
    id,
    CAST(time AS TIMESTAMPTZ) AT TIME ZONE 'UTC'          AS time_utc,
    CAST(time AS TIMESTAMPTZ) AT TIME ZONE 'America/Lima' AS time_lima,
    year(time_lima)           AS year,
    year(time_lima) // 10 * 10 AS decade,
    CAST(latitude AS DOUBLE)  AS latitude,
    CAST(longitude AS DOUBLE) AS longitude,
    CAST(depth AS DOUBLE)     AS depth_km,
    CAST(mag AS DOUBLE)       AS magnitude,
    CASE
        WHEN CAST(depth AS DOUBLE) < 70   THEN 'shallow'
        WHEN CAST(depth AS DOUBLE) <= 300 THEN 'intermediate'
        ELSE 'deep'
    END AS depth_class,
    place,
    CASE
        WHEN place ILIKE '%border region%' THEN 'Border region'
        ELSE coalesce(
            nullif(regexp_extract(place, 'Peru|Ecuador|Chile|Bolivia|Brazil|Colombia'), ''),
            'Other'
        )
    END AS reference_country
FROM raw
WHERE type = 'earthquake'
QUALIFY row_number() OVER (PARTITION BY id ORDER BY updated DESC) = 1
"""
```

> **No todo texto es verdad.** Más adelante busca el sismo del 31 de julio de 1970: el catálogo lo llama «1970 Ancash, Peru Earthquake», pero ocurrió a 645 km de profundidad, en Colombia. El terremoto de Áncash fue el 31 de mayo. Por eso la columna se llama `reference_country` y no `country`: es una etiqueta, no una prueba de ubicación.

**3. Desconfiar.** Cada consulta cuenta filas malas.

📋 Pegar en `pipeline/database.py`:

```python
# Each query counts the rows that break a rule. Zero means the rule holds.
QUALITY_CHECKS = {
    "missing values": """
        SELECT count(*) FROM earthquakes
        WHERE id IS NULL OR time_utc IS NULL OR latitude IS NULL
           OR longitude IS NULL OR depth_km IS NULL OR magnitude IS NULL""",
    "duplicated ids": "SELECT count(*) - count(DISTINCT id) FROM earthquakes",
    "magnitude out of range": """
        SELECT count(*) FROM earthquakes WHERE magnitude NOT BETWEEN 4 AND 10""",
    "location out of the search area": """
        SELECT count(*) FROM earthquakes
        WHERE latitude NOT BETWEEN -20 AND 1 OR longitude NOT BETWEEN -84 AND -68""",
    "depth out of range": """
        SELECT count(*) FROM earthquakes WHERE depth_km NOT BETWEEN -10 AND 800""",
    "empty table": "SELECT CASE WHEN count(*) = 0 THEN 1 ELSE 0 END FROM earthquakes",
}
```

**4. Transformar y revisar.** Si hay una fila mala, el programa se detiene.

✍️ Escribir en `pipeline/database.py`:

```python
def transform(con, csv_path):
    con.execute(CREATE_RAW, [str(csv_path)])
    con.execute(CREATE_CLEAN)


def check_quality(con):
    for name, sql in QUALITY_CHECKS.items():
        bad_rows = con.execute(sql).fetchone()[0]
        if bad_rows:
            raise ValueError(f"Quality check failed: {name} ({bad_rows} rows)")
```

**5. Construir.** Igual que antes: archivo temporal y renombrar al final.

✍️ Escribir en `pipeline/database.py`:

```python
def build(csv_path=RAW_CSV, db_path=DB_PATH):
    temp = db_path.with_suffix(".tmp")
    temp.unlink(missing_ok=True)
    with duckdb.connect(str(temp)) as con:
        transform(con, csv_path)
        check_quality(con)
        total = con.execute("SELECT count(*) FROM earthquakes").fetchone()[0]
    os.replace(temp, db_path)
    return total


def refresh():
    """Rebuild when the data or this file is newer, such as after a git pull."""
    newest = max(RAW_CSV.stat().st_mtime, Path(__file__).stat().st_mtime)
    if not DB_PATH.exists() or DB_PATH.stat().st_mtime < newest:
        build()


if __name__ == "__main__":
    print(f"{build():,} earthquakes saved to {DB_PATH}")
```

```text
uv run python -m pipeline.database
```

Debe mostrar unos `12,0xx earthquakes saved`.

## Construcción: `pipeline/query.py`

Más adelante una IA escribirá consultas. ¿Le darías permiso para borrar la tabla? Conviene una sola puerta, y que sea segura.

**6. Los límites.** Impiden leer archivos, salir a internet y desactivar estas mismas reglas.

✍️ Escribir en `pipeline/query.py`:

```python
"""Safe door to the database: one read-only SELECT at a time."""

from threading import Timer

import duckdb

from pipeline.database import DB_PATH

MAX_ROWS = 30
TIMEOUT_SECONDS = 10

SAFE_CONFIG = {
    "enable_external_access": "false",  # no files, no internet
    "python_enable_replacements": "false",  # no access to Python variables
    "autoinstall_known_extensions": "false",
    "autoload_known_extensions": "false",
    "memory_limit": "512MB",
    "lock_configuration": "true",  # nobody can undo the lines above
}
```

**7. Conectar y revisar.** `read_only=True` impide modificar. DuckDB nos dice qué tipo de instrucción es; solo aceptamos un `SELECT`.

✍️ Escribir en `pipeline/query.py`:

```python
def connect(db_path=DB_PATH):
    return duckdb.connect(str(db_path), read_only=True, config=SAFE_CONFIG)


def check_sql(con, sql):
    statements = con.extract_statements(sql)
    if len(statements) != 1:
        raise ValueError("Write exactly one SQL statement.")
    if statements[0].type != duckdb.StatementType.SELECT:
        raise ValueError("Only SELECT queries are allowed.")
```

**8. Ejecutar con freno.** Un temporizador interrumpe las consultas lentas y devolvemos un número limitado de filas.

✍️ Escribir en `pipeline/query.py`:

```python
def run_query(sql, params=None, max_rows=MAX_ROWS, db_path=DB_PATH, timeout=TIMEOUT_SECONDS):
    """Return columns, rows and whether the result was cut at max_rows."""
    with connect(db_path) as con:
        check_sql(con, sql)
        timer = Timer(timeout, con.interrupt)
        timer.start()
        try:
            result = con.execute(sql, params)
            rows = result.fetchmany(max_rows + 1)
            columns = [column[0] for column in result.description]
        finally:
            timer.cancel()
            timer.join()
    return columns, rows[:max_rows], len(rows) > max_rows
```

## Punto de control

```text
uv run python -c "from pipeline.query import run_query; print(run_query('SELECT depth_class, count(*) FROM earthquakes GROUP BY 1'))"
```

Deben salir tres clases: unos 6800 superficiales, 5200 intermedios y 140 profundos.

Ahora intenta romperla. Debe responder `Only SELECT queries are allowed.`:

```text
uv run python -c "from pipeline.query import run_query; run_query('DROP TABLE earthquakes')"
```

## Si algo falla

| Síntoma | Solución |
|---|---|
| `No files found` | Falta el CSV: vuelve a la lección 01 |
| `Quality check failed` | Lee el nombre de la regla: dice qué dato está mal |
| `PermissionError` en Windows | Otro programa tiene abierta la base: ciérralo |

## Trabajar con IA

| A mano | Con ayuda de IA |
|---|---|
| Las reglas de calidad: salen de conocer el tema | La sintaxis larga de SQL, como `QUALIFY` |
| Los permisos de `query.py`: es seguridad | Explicar una consulta ajena |

Instrucción para pegar:

```text
Explica línea por línea esta consulta de DuckDB a alguien que conoce SELECT y WHERE, pero no
QUALIFY ni funciones de ventana. Termina con un ejemplo de tres filas de entrada y su salida:
[pega la consulta]
```

Cómo revisar la respuesta:

- [ ] Es sintaxis de DuckDB y no de otra base de datos.
- [ ] Ejecuto el ejemplo y obtengo lo mismo.
- [ ] Cuento las filas antes y después: no se pierde nada sin explicación.

## Explícalo con tus palabras

1. ¿Por qué es mejor detener el programa que guardar un dato malo?
2. Si revisamos el SQL, ¿por qué además abrimos la base en modo de solo lectura?

## Ejercicio

Escribe la consulta que cuenta los sismos de magnitud 7 o más por década.

Siguiente: [03. El panel de datos](03-web.md)
