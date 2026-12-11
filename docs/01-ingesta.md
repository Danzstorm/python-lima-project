# 01. Descargar los datos

**Objetivo:** obtener más de 12 000 sismos reales en un archivo CSV.

## Concepto

Una **API** es una dirección web pensada para programas: pides datos con parámetros y recibes una respuesta. El USGS (Servicio Geológico de Estados Unidos) ofrece la suya gratis y sin registro.

Mírala primero en el navegador:
<https://earthquake.usgs.gov/fdsnws/event/1/query?format=csv&minmagnitude=7&starttime=2020-01-01&minlatitude=-20&maxlatitude=1&minlongitude=-84&maxlongitude=-68>

## Construcción: `pipeline/ingest.py`

Crea la carpeta `pipeline` y, dentro, el archivo `ingest.py`. En esa carpeta irá todo lo que trata los datos. Añade cada bloque debajo del anterior. Todo lo que usamos ya viene con Python.

**1. Importaciones y constantes.**

✍️ Escribir en `pipeline/ingest.py`:

```python
"""Download the earthquake catalogue from the USGS into one CSV file."""

import csv
import os
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen

API_URL = "https://earthquake.usgs.gov/fdsnws/event/1/query"
RAW_CSV = Path(__file__).parent.parent / "data" / "raw" / "earthquakes.csv"
FIRST_YEAR = 1960
YEARS_PER_REQUEST = 10
MIN_EXPECTED_ROWS = 12_000
```

**2. Dónde buscar.** El rectángulo encierra al Perú, pero también partes de los países vecinos.

✍️ Escribir en `pipeline/ingest.py`:

```python
# Rectangle around Peru. It also covers parts of the neighbouring countries.
SEARCH = {
    "format": "csv",
    "minlatitude": -20,
    "maxlatitude": 1,
    "minlongitude": -84,
    "maxlongitude": -68,
    "minmagnitude": 4,
    "orderby": "time-asc",
}
```

**3. Armar la dirección y pedir los datos.** `|` une los parámetros fijos con las fechas. Cada línea del CSV se convierte en un diccionario.

✍️ Escribir en `pipeline/ingest.py`:

```python
def build_url(start_year, end_year):
    dates = {"starttime": f"{start_year}-01-01", "endtime": f"{end_year}-01-01"}
    return f"{API_URL}?{urlencode(SEARCH | dates)}"


def download(url, timeout=120):
    with urlopen(url, timeout=timeout) as response:
        text = response.read().decode("utf-8")
    return list(csv.DictReader(text.splitlines()))
```

Pruébalo:

```text
uv run python -c "from pipeline.ingest import *; print(download(build_url(2020, 2021))[0]['place'])"
```

Debe mostrar el lugar de un sismo.

**4. Repetir por décadas.** La API entrega como máximo 20 000 filas por petición, así que pedimos de diez en diez años.

✍️ Escribir en `pipeline/ingest.py`:

```python
def download_all():
    rows = []
    last_year = datetime.now(timezone.utc).year
    for start in range(FIRST_YEAR, last_year + 1, YEARS_PER_REQUEST):
        chunk = download(build_url(start, start + YEARS_PER_REQUEST))
        print(f"{start}-{start + YEARS_PER_REQUEST - 1}: {len(chunk):>6,} earthquakes")
        rows.extend(chunk)
    return rows
```

**5. Guardar sin riesgo.** Escribimos un archivo temporal y lo renombramos al final. Si algo falla a mitad de camino, el CSV anterior queda intacto.

✍️ Escribir en `pipeline/ingest.py`:

```python
def save(rows, path=RAW_CSV):
    if len(rows) < MIN_EXPECTED_ROWS:
        raise ValueError(f"Only {len(rows)} rows downloaded; keeping the previous file.")
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    with temp.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=rows[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    os.replace(temp, path)
```

**6. Punto de entrada.** Este bloque solo corre cuando ejecutas el archivo, no cuando otro lo importa.

✍️ Escribir en `pipeline/ingest.py`:

```python
if __name__ == "__main__":
    rows = download_all()
    save(rows)
    print(f"Saved {len(rows):,} rows to {RAW_CSV}")
```

Ejecuta siempre desde la carpeta principal. `-m` busca el archivo dentro de la carpeta `pipeline`:

```text
uv run python -m pipeline.ingest
```

## Punto de control

Verás una línea por década y, al final, `Saved 12,0xx rows`. El número crece con el tiempo.

Fíjate: 139 sismos en los años sesenta y más de 3000 en la década de 2010. ¿Tembló veinte veces más? No: había muchos menos sensores. Todo dato refleja también **cómo se midió**.

## Si algo falla

| Síntoma | Solución |
|---|---|
| `URLError` o `timeout` | Sin internet: copia `data/raw/earthquakes.csv` del proyecto terminado |
| `HTTP Error 400` | Un parámetro está mal escrito: imprime la URL y ábrela en el navegador |
| `Only ... rows downloaded` | La descarga llegó incompleta; tu archivo anterior sigue a salvo |

## Trabajar con IA

| A mano | Con ayuda de IA |
|---|---|
| `build_url` y `download_all`: son la idea central | Detalles de `csv.DictWriter` que nadie memoriza |

Instrucción para pegar:

```text
Escribe en Python una función save(rows, path) que guarde una lista de diccionarios como CSV UTF-8.
Usa solo la biblioteca estándar. Escribe primero un archivo temporal y reemplaza el definitivo
al final, para no perder el archivo anterior si algo falla. Explica cada línea.
```

Cómo revisar la respuesta:

- [ ] No instala ninguna biblioteca.
- [ ] El reemplazo ocurre al final, no al principio.
- [ ] Provoco un fallo y compruebo que el archivo anterior sigue ahí.

## Explícalo con tus palabras

1. ¿Qué diferencia hay entre una página web y una API?
2. ¿Por qué no escribimos directamente sobre el CSV?

## Ejercicio

Cambia `"minmagnitude"` a 6 y ejecuta. ¿Qué ocurre y qué línea lo provoca? Devuelve el valor a 4.

Siguiente: [02. Limpiar y consultar](02-duckdb.md)
