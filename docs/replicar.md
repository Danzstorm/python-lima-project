# Replicar el proyecto en vivo

Desde una carpeta vacía hasta la aplicación completa: unas **4 horas y media** más una pausa. También sirve en dos sesiones: la primera termina con el panel de datos funcionando (paso 7).

## Antes de empezar

- [ ] En el proyecto terminado, ejecuta `uv sync --frozen` y `uv run pytest`. Déjalo abierto para copiar los bloques marcados con 📋.
- [ ] Ejecuta una vez todos los `uv add` en una carpeta de prueba: uv los guarda y en clase serán casi instantáneos.
- [ ] Lleva en una memoria USB las carpetas `.streamlit`, `static`, `data/map` y `data/raw`.
- [ ] Pide a los estudiantes que traigan uv instalado y cuentas propias de Groq y GitHub.
- [ ] Prueba tu clave con `uv run python -m agent.agent` y revisa tus límites en <https://console.groq.com/settings/limits>.

## Los pasos

✍️ se escribe en vivo. 📋 se pega y se explica. Los números son líneas de código. 🔑 necesita clave de Groq; lo demás funciona sin ella.

| # | Archivo | ✍️ / 📋 | Comando | Debe verse | Min |
|---|---|---|---|---|---|
| 1 | [Carpeta](00-preparacion.md) | - | `uv init --bare --name sismos --python 3.13` | `listo` | 10 |
| 2 | [`pipeline/ingest.py`](01-ingesta.md) | 51 / 0 | `uv run python -m pipeline.ingest` | `Saved 12,0xx rows` | 35 |
| 3 | [`pipeline/database.py`](02-duckdb.md) | 36 / 45 | `uv add duckdb`<br>`uv run python -m pipeline.database` | `12,0xx earthquakes saved` | 25 |
| 4 | [`pipeline/query.py`](02-duckdb.md) | 36 / 0 | `uv run python -c ...` | Tres clases; rechaza `DROP` | 20 |
| 5 | [`web/theme.py`](03-web.md) | 0 / 34 | `uv add streamlit plotly pandas` | - | 10 |
| 6 | [`web/charts.py`](03-web.md) | 5 / 45 | - | - | 10 |
| 7 | [`web/dashboard.py`](03-web.md) y `app.py` | 38 / 0 | `uv run streamlit run app.py` | Cifras, mapa y barras | 25 |
| | **Pausa o fin de la primera sesión** | | | | 15 |
| 8 | [`prueba.py`](04-agente.md) 🔑 | 22 / 18 | `uv add langchain langchain-groq python-dotenv`<br>`uv run prueba.py` | Cifras dudosas; después, el SQL y **21** | 35 |
| 9 | [`agent/tools.py`](04-agente.md) | 52 / 67 | `uv run python -c ...` | Cada herramienta responde | 25 |
| 10 | [`agent/agent.py`](04-agente.md) 🔑 | 71 / 33 | `uv run python -m agent.agent` | Dos herramientas usadas | 20 |
| 11 | [`web/chat.py`](05-chat.md) y `app.py` 🔑 | 66 / 30 | `uv run streamlit run app.py` | Chat y datos en una pantalla | 20 |
| 12 | [Ingesta automática](06-automatizacion.md) | 14 / 80 | **Run workflow** en GitHub | Marca verde e informe | 20 |
| 13 | [Cierre](07-cierre.md) | - | - | Cada uno explica un archivo | 10 |

Total del proyecto: unas 370 líneas escritas y 335 pegadas.

**Si vas con retraso**, pega entero el archivo de ese paso y sigue. No recortes el paso 8: es donde se entiende qué es un agente.

**Si Groq no responde**, usa `tests/test_agent.py`: muestra el ciclo completo con un modelo simulado.

## Método para cada bloque

1. **Predice:** ¿qué creen que hará?
2. **Escribe** el bloque y ejecútalo.
3. **Rompe:** cambia un valor y lean juntos el error.

Al usar IA rige una sola regla: **quien no puede explicar una línea, no la entrega**. Dedica más tiempo a revisar la respuesta que a pedirla.

## Respuestas de los ejercicios

- **00:** `uv init` crea `pyproject.toml` y `uv add` le agrega dependencias.
- **01:** falla con `Only ... rows downloaded` (hay unos 255 sismos de magnitud 6 o más). Lo provoca `MIN_EXPECTED_ROWS`, que protege el archivo anterior.
- **02:** con los datos incluidos resulta 9, 6, 5, 8, 6, 12 y 3, de la década de 1960 a la de 2020 (incompleta).

  ```sql
  SELECT year(time_lima) // 10 * 10 AS decada, count(*) AS sismos
  FROM earthquakes
  WHERE magnitude >= 7
  GROUP BY 1
  ORDER BY 1
  ```

- **03:** no hay temporada. Las diferencias entre meses vienen de réplicas de algunos terremotos grandes, no del clima.
- **04:** con la regla, debe negarse a predecir. Sin ella puede negarse también, pero ya no se lo pedimos.
- **05:** no sabe a qué se refiere «el segundo»: al borrar la conversación, ya no le reenviamos los mensajes anteriores.
- **06:** `0 1 * * *`, porque las 8:00 p. m. de Lima son la 1:00 UTC del día siguiente.
- **07:** (1) había menos sensores; (2) se conserva el CSV anterior; (3) conexión de solo lectura y aceptar únicamente `SELECT`; (4) no.

## Errores de interpretación frecuentes

- «Ahora tiembla más»: mejoró la detección. En los de magnitud 7 o más, que casi no se pierden, no hay esa subida tan marcada.
- «Es de Perú porque lo dice la etiqueta»: es la localidad de referencia del USGS.
- «El USGS y el IGP no coinciden»: usan redes y métodos distintos; es normal.
