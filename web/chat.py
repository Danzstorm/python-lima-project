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


def show_message(message, number):
    with st.chat_message(message["role"]):
        st.markdown(message["content"])
        for position, chart in enumerate(message.get("charts", [])):
            show_chart(chart, key=f"chart-{number}-{position}")
        if message["role"] == "assistant":
            show_calls(message["calls"])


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


def show_examples():
    st.markdown("Pregunta lo que quieras saber o empieza con un ejemplo:")
    for example in EXAMPLES:
        st.button(example, on_click=st.session_state.update, kwargs={"example": example})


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
