# Agente sísmico

Un agente de IA que responde en español preguntas sobre los sismos del Perú y alrededores, con datos reales del USGS. Es un proyecto de clase: pocos archivos, código corto y lecciones para construirlo desde una carpeta vacía.

![El chat con el agente a la izquierda; a la derecha, los filtros, el mapa y los sismos por año](docs/img/app.png)

Python, DuckDB, Streamlit, LangChain y Groq.

## Inicio rápido

Necesitas [uv](https://docs.astral.sh/uv/getting-started/installation/). Descarga el proyecto, abre una terminal en su carpeta y ejecuta, en Windows, macOS o Linux:

```text
uv sync --frozen
uv run python -m pipeline.database
uv run streamlit run app.py
```

El segundo comando construye la base a partir del CSV incluido. Después abre <http://localhost:8501>.

Los datos se ven sin clave ni internet. Para activar el agente:

1. Crea una clave gratuita en <https://console.groq.com/keys>.
2. Copia `.env.example` como `.env`:
   - Windows (PowerShell): `Copy-Item .env.example .env`
   - macOS y Linux: `cp .env.example .env`
3. Pega la clave en `.env` y reinicia la aplicación.

Los sismos se actualizan solos cada día: haz `git pull` para traerlos. La aplicación reconstruye la base cuando llegan datos nuevos. Para actualizarlos a mano, ejecuta `uv run python -m pipeline.ingest`. Pruebas, sin internet ni clave: `uv run pytest`.

## Cómo funciona

```mermaid
flowchart LR
    usgs[("USGS")] -->|"cada día"| ingest["Ingesta automática"] --> db[("DuckDB")]
    db --> panel["Panel de datos"]
    db --> tools["Herramientas"]
    usgs -->|"en vivo"| tools
    tools <--> agente["Agente<br/>LangChain + Groq"] <--> chat["Chat"]
```

- [Estado actual de los datos](docs/estado.md)
- [Cómo funciona la ingesta automática](docs/06-automatizacion.md)

## Estructura

```text
pipeline/   ingest.py (USGS -> CSV)  ->  database.py (CSV -> DuckDB)  ->  query.py (consultas seguras)
agent/      tools.py (cuatro herramientas)  ->  agent.py (modelo e instrucciones)
web/        theme.py, charts.py  ->  dashboard.py (datos) y chat.py (conversación)
            report.py (informe del estado de los datos)
.github/    la tarea diaria que actualiza los sismos
app.py      une el chat y los datos en una pantalla
data/       el CSV descargado y el contorno del mapa
docs/       las lecciones
tests/      las pruebas
```

## Construirlo desde cero

**¿Vas a dictar la clase? Empieza por [replicar.md](docs/replicar.md)**: todos los pasos, los tiempos y las respuestas.

| Lección | Qué se construye |
|---|---|
| [00. Preparación](docs/00-preparacion.md) | Una carpeta lista para programar |
| [01. Descargar los datos](docs/01-ingesta.md) | `pipeline/ingest.py` |
| [02. Limpiar y consultar](docs/02-duckdb.md) | `pipeline/database.py` y `pipeline/query.py` |
| [03. El panel de datos](docs/03-web.md) | `web/` y `app.py` |
| [04. El agente](docs/04-agente.md) | `agent/` |
| [05. El chat](docs/05-chat.md) | `web/chat.py` |
| [06. Automatizar la ingesta](docs/06-automatizacion.md) | La tarea diaria |
| [07. Cierre y retos](docs/07-cierre.md) | Ideas para seguir |

## Límites

- No predice sismos: nadie puede anticipar fecha, lugar y magnitud.
- El agente puede equivocarse: por eso muestra qué herramientas usó.
- No sirve para emergencias. La fuente oficial en el Perú es el [IGP](https://ultimosismo.igp.gob.pe/).
- Solo incluye sismos de magnitud 4 o más desde 1960, y los registros antiguos están incompletos.

Datos: [USGS](https://earthquake.usgs.gov/). Contornos del mapa: [Natural Earth](https://www.naturalearthdata.com/) (dominio público). Tipografía: Zilla Slab, licencia SIL OFL.
