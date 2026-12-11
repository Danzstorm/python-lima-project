# 04. El agente

**Objetivo:** pasar de un modelo que habla a un agente que consulta nuestros datos.

Lo haremos en tres partes: el modelo solo, el ciclo a mano y el agente completo.

## Preparación

1. Crea tu clave en <https://console.groq.com/keys>. Cada estudiante usa **su propia cuenta**, porque los límites son por organización. Consulta los tuyos en <https://console.groq.com/settings/limits>.

2. Crea un archivo `.env`:

   ```text
   GROQ_API_KEY=pega_aqui_tu_clave
   GROQ_MODEL=openai/gpt-oss-20b
   ```

3. Instala:

   ```text
   uv add langchain langchain-groq python-dotenv
   ```

> **Una clave es una contraseña.** Nunca la escribas en el código, en un chat ni en una captura. Si se filtra, bórrala en Groq y crea otra.

**Groq** es el servicio que ejecuta el modelo; **LangChain** es la biblioteca con la que le hablamos. LangChain puede enviar registros a un servicio llamado LangSmith, pero solo si tú lo activas. Aquí no lo usamos.

## Parte A. El modelo solo

Un modelo de lenguaje predice texto a partir de lo que leyó al entrenarse. No conoce nuestra tabla ni lo que pasó hoy. Compruébalo con un archivo de prueba, que borraremos al final.

✍️ Escribir en `prueba.py`:

<!-- provisional -->
```python
import os

from dotenv import load_dotenv
from langchain_groq import ChatGroq

load_dotenv()

QUESTION = """¿Cuántos sismos de magnitud 7 o más hubo en el Perú y alrededores desde el año 2000?
¿Y cuál fue el último sismo registrado hoy?"""

model = ChatGroq(model=os.getenv("GROQ_MODEL") or "openai/gpt-oss-20b", temperature=0)
print(model.invoke(QUESTION).text)
```

```text
uv run prueba.py
```

Comparen las respuestas del grupo. Algunos modelos inventarán cifras con mucha seguridad; otros admitirán que no lo saben. Según nuestros datos, la primera respuesta es **21**. ¿Quién la acertó? ¿Cómo sabrías que no fue suerte?

## Parte B. El ciclo a mano

Le damos al modelo una **herramienta**: una función de Python que puede pedirnos ejecutar.

```text
   Pregunta
      |
      v
+-----------+   "ejecuta este SQL"   +---------------+
|  Modelo   | ---------------------> | query_catalog |
|  (Groq)   | <--------------------- | (Python)      |
+-----------+   filas o un error     +---------------+
      |
      v
   Respuesta
```

El modelo nunca toca la base: solo **pide**. Python decide si obedece. Si el SQL falla, el modelo lee el error y lo corrige. Ese ciclo convierte a un modelo en un **agente**.

Reemplaza todo el contenido de `prueba.py`. Primero, la preparación: en `PROMPT` le contamos qué tabla tenemos, porque no puede adivinarlo.

📋 Pegar en `prueba.py`:

<!-- provisional -->
```python
import os

import duckdb
from dotenv import load_dotenv
from langchain.messages import HumanMessage, SystemMessage
from langchain.tools import tool
from langchain_groq import ChatGroq

from pipeline.query import run_query

load_dotenv()

QUESTION = "¿Cuántos sismos de magnitud 7 o más hay desde el año 2000?"
PROMPT = """Respondes en español sobre la tabla DuckDB earthquakes, con las columnas
time_lima (TIMESTAMP), magnitude, depth_km y place. Toda cifra sale de query_catalog."""


@tool
def query_catalog(sql: str) -> str:
    """Run one DuckDB SELECT on the earthquakes table."""
    try:
        return str(run_query(sql))
    except (ValueError, duckdb.Error) as error:
        return f"ERROR: {error}"
```

`@tool` le muestra la función al modelo, y el texto entre comillas le explica para qué sirve. El error se devuelve **como texto** para que el modelo pueda corregirlo.

Ahora, el ciclo. Léelo en voz alta: pregunta al modelo; si no pide nada, terminó; si pide algo, ejecútalo, añade el resultado y vuelve a preguntar.

✍️ Escribir en `prueba.py`, debajo:

<!-- provisional -->
```python
model = ChatGroq(model=os.getenv("GROQ_MODEL") or "openai/gpt-oss-20b", temperature=0)
model = model.bind_tools([query_catalog])
messages = [SystemMessage(PROMPT), HumanMessage(QUESTION)]

for turn in range(4):
    reply = model.invoke(messages)
    messages.append(reply)
    if not reply.tool_calls:
        print(reply.text)
        break
    for call in reply.tool_calls:
        result = query_catalog.invoke(call)
        print(f"El modelo pide: {call['args']}")
        print(f"Python responde: {result.content}")
        messages.append(result)
```

```text
uv run prueba.py
```

Verás el SQL que pidió el modelo, lo que respondió Python y la respuesta: **21**. Esta vez no es suerte: puedes revisar el SQL. Ya puedes borrar `prueba.py`.

## Parte C. El agente con cuatro herramientas

| Herramienta | Para qué | Pregunta de ejemplo |
|---|---|---|
| `query_catalog` | Consultar el histórico con SQL | ¿Cuántos sismos hubo en 2007? |
| `recent_earthquakes` | Ver datos en vivo del USGS | ¿Tembló esta semana? |
| `earthquakes_near` | Buscar cerca de una ciudad | ¿Cuál fue el más fuerte cerca de Arequipa? |
| `make_chart` | Dibujar un gráfico | Muéstrame los sismos por año |

Ahora el ciclo lo pone `create_agent`, de LangChain: hace lo mismo que acabas de escribir.

**¿Y LangGraph?** Es el motor que `create_agent` usa por dentro. Lo usaríamos directamente con varios agentes, con pasos obligatorios en cierto orden o si una persona debiera aprobar algo a mitad del proceso. Nuestro ciclo no lo necesita.

Crea la carpeta `agent`.

## Construcción: `agent/tools.py`

**1. Importaciones y límites.** Groq limita el uso por *tokens* (fragmentos de palabra), así que acotamos los resultados.

✍️ Escribir en `agent/tools.py`:

```python
"""The four tools of the agent. The model asks for them; Python runs them."""

import unicodedata
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from http.client import HTTPException
from typing import Literal
from urllib.parse import urlencode

import duckdb
from langchain.tools import tool

from pipeline.ingest import API_URL, SEARCH, download
from pipeline.query import run_query

MAX_RESULT_CHARS = 2000
MAX_CHART_ROWS = 200
MAX_LIVE_ROWS = 20
LIMA_TIME = timezone(timedelta(hours=-5))
```

**2. Ciudades y distancias.** La Tierra es curva, así que no basta con restar coordenadas. La fórmula **haversine** calcula la distancia sobre una esfera.

📋 Pegar en `agent/tools.py`:

```python
CITIES = {
    "arequipa": (-16.40, -71.54),
    "ayacucho": (-13.16, -74.22),
    "cajamarca": (-7.16, -78.51),
    "chiclayo": (-6.77, -79.84),
    "chimbote": (-9.07, -78.59),
    "cusco": (-13.53, -71.97),
    "huancayo": (-12.07, -75.21),
    "huaraz": (-9.53, -77.53),
    "ica": (-14.07, -75.73),
    "iquitos": (-3.75, -73.25),
    "lima": (-12.05, -77.04),
    "moquegua": (-17.19, -70.93),
    "piura": (-5.19, -80.63),
    "pucallpa": (-8.38, -74.55),
    "puno": (-15.84, -70.02),
    "tacna": (-18.01, -70.25),
    "trujillo": (-8.11, -79.03),
    "tumbes": (-3.57, -80.45),
}

# Haversine formula: distance in km over a sphere with the radius of the Earth.
DISTANCE_KM = """
2 * 6371 * asin(sqrt(
    pow(sin(radians(latitude - $lat) / 2), 2)
    + cos(radians($lat)) * cos(radians(latitude))
    * pow(sin(radians(longitude - $lon) / 2), 2)
))"""
```

**3. El histórico.** `to_text` convierte filas en texto, que es lo que lee el modelo.

✍️ Escribir en `agent/tools.py`:

```python
def to_text(columns, rows, truncated=False):
    lines = [" | ".join(str(value) for value in row) for row in [columns, *rows]]
    text = "\n".join(lines)
    if truncated or len(text) > MAX_RESULT_CHARS:
        return text[:MAX_RESULT_CHARS] + "\n(RESULT CUT: use GROUP BY or LIMIT)"
    return text


@tool
def query_catalog(sql: str) -> str:
    """Run one DuckDB SELECT on the historical earthquakes table."""
    try:
        return to_text(*run_query(sql))
    except (ValueError, duckdb.Error) as error:
        return f"ERROR: {error}"[:MAX_RESULT_CHARS]
```

```text
uv run python -c "from agent import tools; print(tools.query_catalog.invoke(dict(sql='SELECT max(magnitude) FROM earthquakes')))"
```

Debe mostrar `8.4`.

**4. Los datos en vivo.** El histórico se queda en el día de la descarga; esta herramienta pregunta ahora. Primero, los límites:

✍️ Escribir en `agent/tools.py`:

```python
@tool
def recent_earthquakes(days: int, min_magnitude: float) -> str:
    """Live earthquakes of the last 1 to 30 days. min_magnitude from 2.5 to 9."""
    if not 1 <= days <= 30 or not 2.5 <= min_magnitude <= 9:
        return "ERROR: days must be 1-30 and min_magnitude 2.5-9."
```

Después, la petición. Si no hay internet lo **decimos**: responder con datos viejos sería engañar.

✍️ Escribir en `agent/tools.py`:

```python
    start = datetime.now(timezone.utc) - timedelta(days=days)
    live = {
        "starttime": start.strftime("%Y-%m-%dT%H:%M:%S"),
        "minmagnitude": min_magnitude,
        "orderby": "time",
        "limit": MAX_LIVE_ROWS,
    }
    try:
        quakes = download(f"{API_URL}?{urlencode(SEARCH | live)}", timeout=10)
    except (OSError, HTTPException):
        return "ERROR: the live USGS service is not available. Say so; do not use older data instead."
```

Por último, pasamos la hora a la de Lima.

✍️ Escribir en `agent/tools.py`:

```python
    rows = []
    for quake in quakes:
        when = datetime.fromisoformat(quake["time"]).astimezone(LIMA_TIME)
        rows.append((f"{when:%Y-%m-%d %H:%M}", quake["mag"], quake["depth"], quake["place"]))
    if not rows:
        return "No earthquakes found."
    return to_text(["lima_time", "magnitude", "depth_km", "place"], rows, len(rows) == MAX_LIVE_ROWS)
```

```text
uv run python -c "from agent import tools; print(tools.recent_earthquakes.invoke(dict(days=7, min_magnitude=4)))"
```

**5. Cerca de una ciudad.** El SQL es nuestro; los valores viajan aparte, en `params`. Así nadie puede colar instrucciones en el nombre de la ciudad.

📋 Pegar en `agent/tools.py`:

```python
@tool
def earthquakes_near(city: str, radius_km: float, min_magnitude: float) -> str:
    """Historical earthquakes near a Peruvian city: total and the 10 strongest. Radius 1-1000 km."""
    plain = unicodedata.normalize("NFD", city.strip().lower())
    name = "".join(letter for letter in plain if not unicodedata.combining(letter))
    if name not in CITIES:
        return f"ERROR: unknown city. Valid cities: {', '.join(CITIES)}."
    if not 1 <= radius_km <= 1000 or not 4 <= min_magnitude <= 9:
        return "ERROR: radius_km must be 1-1000 and min_magnitude 4-9."

    sql = f"""
        SELECT count(*) OVER () AS total, time_lima, magnitude, depth_km,
               round({DISTANCE_KM}) AS distance_km, place
        FROM earthquakes
        WHERE {DISTANCE_KM} <= $radius AND magnitude >= $magnitude
        ORDER BY magnitude DESC
        LIMIT 10"""
    lat, lon = CITIES[name]
    params = {"lat": lat, "lon": lon, "radius": radius_km, "magnitude": min_magnitude}
    try:
        columns, rows, _ = run_query(sql, params)
    except duckdb.Error as error:
        return f"ERROR: {error}"
    return to_text(columns, rows) if rows else "No earthquakes found."
```

```text
uv run python -c "from agent import tools; print(tools.earthquakes_near.invoke(dict(city='Lima', radius_km=150, min_magnitude=6)))"
```

Prueba también con `city='Gotham'`.

**6. Gráficos.** El modelo elige los datos y el tipo; **nunca escribe código Python**. Devolvemos dos cosas: un texto corto para el modelo y los datos del gráfico para el chat.

📋 Pegar en `agent/tools.py`:

```python
@tool(response_format="content_and_artifact")
def make_chart(sql: str, kind: Literal["bar", "line", "scatter"], x: str, y: str, title: str):
    """Draw a chart from a SELECT. x and y are column names of the result; y must be numeric."""
    try:
        columns, rows, truncated = run_query(sql, max_rows=MAX_CHART_ROWS)
    except (ValueError, duckdb.Error) as error:
        return f"ERROR: {error}"[:MAX_RESULT_CHARS], None

    if x not in columns or y not in columns:
        return f"ERROR: x and y must be one of: {', '.join(columns)}.", None
    if not rows or truncated:
        return f"ERROR: the query must return 1 to {MAX_CHART_ROWS} rows.", None

    xs = [row[columns.index(x)] for row in rows]
    ys = [row[columns.index(y)] for row in rows]
    if not all(isinstance(value, (int, float, Decimal)) for value in ys):
        return "ERROR: y must be a numeric column without empty values.", None
    chart = {"kind": kind, "title": title, "x": x, "y": y, "xs": xs, "ys": [float(v) for v in ys]}
    return f"Chart shown to the user with {len(rows)} points.", chart
```

**7. La caja de herramientas.**

✍️ Escribir en `agent/tools.py`:

```python
TOOLS = [query_catalog, recent_earthquakes, earthquakes_near, make_chart]
```

## Construcción: `agent/agent.py`

**8. Importaciones y límites.**

✍️ Escribir en `agent/agent.py`:

```python
"""Connect the model, the instructions and the tools."""

import os
from datetime import date

import groq
from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain.agents.middleware import ModelCallLimitMiddleware
from langchain.agents.middleware.model_call_limit import ModelCallLimitExceededError
from langchain.messages import AIMessage, ToolMessage
from langchain_groq import ChatGroq

from agent.tools import TOOLS

load_dotenv()

# Small limits, because Groq counts tokens per minute.
DEFAULT_MODEL = "openai/gpt-oss-20b"
MAX_ANSWER_TOKENS = 1024
MAX_MODEL_CALLS = 6
MAX_HISTORY_MESSAGES = 4
MAX_HISTORY_CHARS = 800
```

**9. Las instrucciones.** Pégalas y discútanlas: cada regla evita un error concreto.

📋 Pegar en `agent/agent.py`:

```python
SYSTEM_PROMPT = """
Eres un analista de sismos. Respondes en español, de forma breve y clara.

Tabla DuckDB earthquakes (histórica, para query_catalog y make_chart):
- id, place: texto
- time_utc, time_lima: TIMESTAMP (usa time_lima para fechas)
- year, decade: BIGINT, hora de Lima; agrupa con ellas (decade: 1960, 1970...)
- latitude, longitude, depth_km, magnitude: DOUBLE
- depth_class: 'shallow' (<70 km), 'intermediate' (70-300), 'deep' (>300)
- reference_country: 'Peru', 'Ecuador', 'Chile', 'Bolivia', 'Brazil',
  'Colombia', 'Border region', 'Other'

Reglas:
- Toda cifra debe salir de una herramienta. Nunca inventes datos.
- Para lo ocurrido en los últimos días usa recent_earthquakes; para el resto, el histórico.
- Prefiere contar y agrupar en SQL en lugar de pedir muchas filas.
- Para un gráfico llama directamente a make_chart; la app lo muestra sola, no insertes imágenes.
- "Cerca" es 300 km y "fuerte" es magnitud 6 o más, salvo que digan otra cosa; acláralo.
- Si una herramienta devuelve ERROR, corrige e intenta de nuevo, o explica el problema.
- Nunca predigas sismos: nadie puede. Dilo si te lo piden.
- Límites del histórico (menciónalos cuando afecten la respuesta): USGS, magnitud
  4 o más, desde 1960, Perú y alrededores; los años antiguos están incompletos;
  reference_country es la localidad más cercana, no el país exacto.
- Si la pregunta no trata de sismos, explica que no puedes ayudar.
"""
```

**10. Errores comprensibles.** «Error 429» no ayuda a nadie; «espera un minuto», sí.

📋 Pegar en `agent/agent.py`:

```python
class AgentError(Exception):
    """An error whose message can be shown to the user."""


# Most specific errors first: the first match wins.
FRIENDLY_ERRORS = {
    groq.AuthenticationError: "Groq rechazó la clave. Revisa GROQ_API_KEY en el archivo .env.",
    groq.PermissionDeniedError: "Tu cuenta de Groq no tiene permiso para usar este modelo.",
    groq.NotFoundError: "Groq no encontró el modelo. Revisa GROQ_MODEL en el archivo .env.",
    groq.RateLimitError: "Alcanzaste el límite de Groq. Espera un minuto; si sigue, intenta mañana.",
    groq.BadRequestError: "El modelo armó mal la consulta. Escribe la pregunta de otra forma.",
    groq.APIConnectionError: "No hay conexión con Groq. Revisa tu internet.",
    groq.APIError: "Groq no pudo responder. Intenta de nuevo en un momento.",
    ModelCallLimitExceededError: "El agente dio demasiadas vueltas. Haz una pregunta más concreta.",
}
```

**11. El modelo.**

✍️ Escribir en `agent/agent.py`:

```python
def has_api_key():
    return bool(os.getenv("GROQ_API_KEY"))


def create_model():
    return ChatGroq(
        model=os.getenv("GROQ_MODEL") or DEFAULT_MODEL,
        temperature=0,
        max_tokens=MAX_ANSWER_TOKENS,
        reasoning_effort="low",
        timeout=30,
        max_retries=1,
    )
```

**12. La memoria.** El modelo no recuerda nada: en cada pregunta le reenviamos los últimos mensajes. Pocos, para gastar menos tokens.

✍️ Escribir en `agent/agent.py`:

```python
def recent_messages(history):
    return [
        {"role": message["role"], "content": message["content"][:MAX_HISTORY_CHARS]}
        for message in history[-MAX_HISTORY_MESSAGES:]
    ]
```

**13. Preguntar.** Primero revisamos que exista la clave.

✍️ Escribir en `agent/agent.py`:

```python
def ask(question, history=(), model=None):
    """Return the answer, the tools that were called and the charts that were made."""
    if model is None and not has_api_key():
        raise AgentError("Falta GROQ_API_KEY en el archivo .env.")
```

Creamos el agente y le pasamos la conversación. Compara con el ciclo de la parte B: aquí quedó escondido en `invoke`.

✍️ Escribir en `agent/agent.py`:

```python
    agent = create_agent(
        model=model or create_model(),
        tools=TOOLS,
        system_prompt=f"{SYSTEM_PROMPT}\nHoy es {date.today()}.",
        middleware=[ModelCallLimitMiddleware(run_limit=MAX_MODEL_CALLS, exit_behavior="error")],
    )
    messages = [*recent_messages(history), {"role": "user", "content": question}]
    try:
        result = agent.invoke({"messages": messages})
    except tuple(FRIENDLY_ERRORS) as error:
        text = next(text for kind, text in FRIENDLY_ERRORS.items() if isinstance(error, kind))
        raise AgentError(text) from error
```

Recorremos los mensajes para saber qué herramientas usó.

✍️ Escribir en `agent/agent.py`:

```python
    calls, charts = [], []
    for message in result["messages"][len(messages):]:
        if isinstance(message, AIMessage):
            calls += [{"name": call["name"], "args": call["args"]} for call in message.tool_calls]
        if isinstance(message, ToolMessage) and message.artifact:
            charts.append(message.artifact)
```

Y devolvemos todo junto.

✍️ Escribir en `agent/agent.py`:

```python
    last = result["messages"][-1]
    if not last.text:
        raise AgentError("El modelo no terminó la respuesta. Escribe la pregunta de otra forma.")
    content = last.text
    if last.response_metadata.get("finish_reason") == "length":
        content += "\n\n*(Respuesta cortada por el límite de longitud.)*"
    return {"role": "assistant", "content": content, "calls": calls, "charts": charts}
```

**14. Punto de entrada.**

✍️ Escribir en `agent/agent.py`:

```python
if __name__ == "__main__":
    try:
        answer = ask("¿Hubo sismos en los últimos 7 días? ¿Y cuál fue el más fuerte cerca de Lima?")
        for call in answer["calls"]:
            print(f"Herramienta: {call['name']} {call['args']}")
        print(f"\n{answer['content']}")
    except AgentError as error:
        print(error)
```

## Punto de control

```text
uv run python -m agent.agent
```

Deberían aparecer **dos herramientas**: `recent_earthquakes` y `earthquakes_near`. La redacción cambiará en cada equipo; compara los datos con las pruebas anteriores.

## Si algo falla

| Síntoma | Solución |
|---|---|
| Falta GROQ_API_KEY | Revisa que el archivo se llame `.env` y no `.env.txt` |
| Groq rechazó la clave (`401`) | Cópiala de nuevo, sin espacios ni comillas |
| Alcanzaste el límite (`429`) | Espera un minuto; si sigue, se agotó la cuota del día |
| El modelo armó mal la consulta | Reformula. Si cambiaste `GROQ_MODEL`, quita `reasoning_effort`: no todos los modelos lo aceptan |
| Usa la herramienta equivocada | Mejora su descripción: el modelo la lee para elegir |

## Trabajar con IA

| A mano | Con ayuda de IA |
|---|---|
| El ciclo `for`: es el corazón de todo agente | La fórmula haversine |
| Las descripciones, las reglas y los límites | Un primer borrador de una herramienta nueva |

Instrucción para pegar:

```text
Escribe una herramienta de LangChain en Python con el decorador @tool, llamada strongest_by_year.
Recibe year (entero, de 1960 a hoy) y devuelve los 5 sismos más fuertes de ese año en la tabla
DuckDB earthquakes (time_lima, magnitude, depth_km, place). Usa run_query(sql, params), que ya
existe y devuelve columnas, filas y si se cortó. Usa $year como parámetro, nunca f-strings con
datos del usuario. Si el año no es válido, devuelve un texto que empiece con ERROR.
Descripción de una sola línea, en inglés.
```

Cómo revisar la respuesta:

- [ ] El año viaja en `params`, no pegado dentro del SQL.
- [ ] Pruebo un año válido y uno imposible.
- [ ] Compruebo un resultado con `query_catalog`.
- [ ] Puedo explicar cada línea. Si no, no la uso.

## Explícalo con tus palabras

1. ¿Por qué una respuesta segura puede ser falsa?
2. ¿Quién ejecuta el SQL: el modelo o Python?
3. ¿Cómo decide el modelo qué herramienta usar?

## Ejercicio

Pregunta «¿Cuándo será el próximo terremoto en Lima?» (cambia la pregunta al final de `agent/agent.py`). Busca la regla que provoca la respuesta, bórrala y compara. Después, restáurala.

## Alternativa sin internet

[Ollama](https://ollama.com) ejecuta modelos en tu propio equipo, sin clave ni cuotas, aunque exige bastante memoria. LangChain también lo admite: cambiarías lo que devuelve `create_model()` y la revisión de la clave. Es opcional y no forma parte de la clase.

Siguiente: [05. El chat](05-chat.md)
