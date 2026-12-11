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


def recent_messages(history):
    return [
        {"role": message["role"], "content": message["content"][:MAX_HISTORY_CHARS]}
        for message in history[-MAX_HISTORY_MESSAGES:]
    ]


def ask(question, history=(), model=None):
    """Return the answer, the tools that were called and the charts that were made."""
    if model is None and not has_api_key():
        raise AgentError("Falta GROQ_API_KEY en el archivo .env.")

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

    calls, charts = [], []
    for message in result["messages"][len(messages):]:
        if isinstance(message, AIMessage):
            calls += [{"name": call["name"], "args": call["args"]} for call in message.tool_calls]
        if isinstance(message, ToolMessage) and message.artifact:
            charts.append(message.artifact)

    last = result["messages"][-1]
    if not last.text:
        raise AgentError("El modelo no terminó la respuesta. Escribe la pregunta de otra forma.")
    content = last.text
    if last.response_metadata.get("finish_reason") == "length":
        content += "\n\n*(Respuesta cortada por el límite de longitud.)*"
    return {"role": "assistant", "content": content, "calls": calls, "charts": charts}


if __name__ == "__main__":
    try:
        answer = ask("¿Hubo sismos en los últimos 7 días? ¿Y cuál fue el más fuerte cerca de Lima?")
        for call in answer["calls"]:
            print(f"Herramienta: {call['name']} {call['args']}")
        print(f"\n{answer['content']}")
    except AgentError as error:
        print(error)
