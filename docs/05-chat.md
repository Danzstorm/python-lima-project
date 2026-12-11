# 05. El chat

**Objetivo:** conversar con el agente en la misma pantalla que los datos.

## Concepto

Streamlit reinicia el programa en cada clic, así que olvidaría la conversación. La guardamos en `st.session_state`, que sobrevive mientras la pestaña siga abierta.

## Construcción: `web/chat.py`

**1. Importaciones y ejemplos.** Escribe un ejemplo por herramienta: así quien llega sabe qué puede preguntar.

✍️ Escribir en `web/chat.py`:

```python
"""The chat with the agent."""

import plotly.express as px
import streamlit as st

from agent.agent import AgentError, ask, has_api_key
from web.theme import show_figure

CHAT_HEIGHT = 560
EXAMPLES = [
    "¿Cuántos sismos de magnitud 7 o más hubo desde 2000?",
    "¿Cuál fue el sismo más fuerte cerca de Arequipa?",
    "¿Hubo sismos esta semana?",
    "Haz un gráfico de los sismos fuertes por década.",
]
```

**2. Dibujar y mostrar qué hizo el agente.** Confiar, pero verificar: el SQL queda a un clic.

📋 Pegar en `web/chat.py`:

```python
def show_chart(chart, key):
    draw = {"bar": px.bar, "line": px.line, "scatter": px.scatter}[chart["kind"]]
    figure = draw(x=chart["xs"], y=chart["ys"], title=chart["title"])
    figure.update_layout(
        xaxis_title=chart["x"], yaxis_title=chart["y"], margin_t=40, height=260, title_font_size=14
    )
    show_figure(figure, key=key)


def show_calls(calls):
    if not calls:
        st.caption("Esta respuesta no usó ninguna herramienta: no la tomes como un dato.")
        return
    with st.expander("Ver qué hizo el agente"):
        for call in calls:
            details = dict(call["args"])
            sql = details.pop("sql", None)
            st.markdown(f"**Herramienta:** `{call['name']}`")
            if details:
                st.json(details)
            if sql:
                st.code(sql, language="sql")
```

**3. Un mensaje.**

✍️ Escribir en `web/chat.py`:

```python
def show_message(message, number):
    with st.chat_message(message["role"]):
        st.markdown(message["content"])
        for position, chart in enumerate(message.get("charts", [])):
            show_chart(chart, key=f"chart-{number}-{position}")
        if message["role"] == "assistant":
            show_calls(message["calls"])
```

**4. Ayuda cuando falta la clave.**

📋 Pegar en `web/chat.py`:

```python
def show_setup_help():
    st.info(
        "Para activar el agente:\n\n"
        "1. Crea tu clave en https://console.groq.com/keys\n"
        "2. Copia `.env.example` como `.env` y pega la clave.\n"
        "3. Detén la aplicación con Ctrl + C y vuelve a ejecutarla."
    )
    st.markdown("Después podrás preguntar, por ejemplo:")
    for example in EXAMPLES:
        st.markdown(f"- {example}")
```

**5. Los ejemplos como botones.** Al pulsar uno, guarda su texto en la sesión.

✍️ Escribir en `web/chat.py`:

```python
def show_examples():
    st.markdown("Pregunta lo que quieras saber o empieza con un ejemplo:")
    for example in EXAMPLES:
        st.button(example, on_click=st.session_state.update, kwargs={"example": example})
```

**6. Preguntar y responder.** La conversación se guarda solo si hubo respuesta.

✍️ Escribir en `web/chat.py`:

```python
def answer(question, history):
    user_message = {"role": "user", "content": question}
    show_message(user_message, len(history))
    try:
        with st.spinner("Consultando..."):
            agent_message = ask(question, history)
    except AgentError as error:
        st.error(str(error))
        return
    show_message(agent_message, len(history) + 1)
    history.extend([user_message, agent_message])
```

**7. La conversación.** `box` es una caja de altura fija: los mensajes se desplazan dentro y el cuadro para escribir queda siempre a la vista.

✍️ Escribir en `web/chat.py`:

```python
def show_chat():
    if not has_api_key():
        show_setup_help()
        return

    history = st.session_state.setdefault("messages", [])
    box = st.container(height=CHAT_HEIGHT)
    typed = st.chat_input("Escribe tu pregunta", max_chars=400)
    question = typed or st.session_state.pop("example", None)
    with st.container(horizontal=True, vertical_alignment="center"):
        st.caption("Las preguntas se envían a Groq. El agente puede equivocarse y no predice sismos.")
        st.button("Borrar conversación", on_click=history.clear)

    with box:
        for number, message in enumerate(history):
            show_message(message, number)
        if question:
            answer(question, history)
        elif not history:
            show_examples()
```

## Construcción: `app.py`

**8. Dos columnas.** Reemplaza **todo** el contenido de `app.py`. Dibujamos primero los datos para que no esperen al agente.

✍️ Escribir en `app.py`:

```python
"""Entry point: uv run streamlit run app.py"""

import streamlit as st

from web.chat import show_chat
from web.dashboard import show_dashboard
from web.theme import apply_theme

st.set_page_config(page_title="Agente sísmico", page_icon="static/icon.svg", layout="wide")
apply_theme()
st.title("Agente sísmico", anchor=False)
st.caption("Sismos en Perú y alrededores")

chat_column, data_column = st.columns([45, 55], gap="large")
with data_column:  # first, so the data does not wait for the agent
    show_dashboard()
with chat_column:
    show_chat()
```

## Punto de control

```text
uv run streamlit run app.py
```

Pulsa el primer ejemplo: la respuesta debe ser **21**. Después pide «Muéstralos por década en un gráfico de barras». En cada respuesta abre **Ver qué hizo el agente** y comprueba si eligió bien.

## Si algo falla

| Síntoma | Solución |
|---|---|
| Pide una clave y ya la pusiste | Detén con `Ctrl + C` y vuelve a ejecutar |
| `No module named 'web'` | Ejecuta desde la carpeta del proyecto |
| «Esta respuesta no usó ninguna herramienta» | No la tomes como un dato: pide la cifra de forma más concreta |

## Trabajar con IA

| A mano | Con ayuda de IA |
|---|---|
| La memoria del chat | Textos de ayuda y botones |

Instrucción para pegar:

```text
En una app de Streamlit tengo una lista de mensajes {"role", "content"} en st.session_state.
Añade un botón que descargue la conversación como archivo de texto. Sin bibliotecas nuevas.
Muestra solo las líneas que cambian y explica por qué.
```

Cómo revisar la respuesta:

- [ ] El archivo descargado contiene todas las preguntas y respuestas.
- [ ] Muevo un filtro y la conversación sigue ahí.
- [ ] No cambió nada fuera de `web/chat.py`.

## Explícalo con tus palabras

1. ¿Qué pasaría sin `st.session_state`?
2. ¿Por qué el panel funciona sin clave y el chat no?

## Ejercicio

Haz una pregunta, pulsa **Borrar conversación** y pregunta «¿y el segundo?». ¿Qué responde y por qué?

Siguiente: [06. Automatizar la ingesta](06-automatizacion.md)
