from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from agent import agent
from web import chat, dashboard

APP = str(Path(__file__).parent.parent / "app.py")


@pytest.fixture(autouse=True)
def no_credentials(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)


def run():
    return AppTest.from_file(APP, default_timeout=60).run()


def test_app_opens():
    app = run()
    assert not app.exception
    assert app.title[0].value == "Agente sísmico"
    assert [metric.label for metric in app.metric] == ["Sismos", "El más fuerte", "El más reciente"]


def test_filters_change_the_figures():
    app = run()
    before = app.metric[0].value
    app.slider[1].set_value(7.0).run()
    assert not app.exception
    assert app.metric[0].value != before


def test_empty_result_shows_a_message():
    app = run()
    app.slider[0].set_value((1960, 1960)).run()
    app.slider[1].set_value(8.0).run()
    assert not app.exception
    assert any("Ningún sismo" in info.value for info in app.info)


def test_missing_database_shows_the_command(monkeypatch, tmp_path):
    monkeypatch.setattr(dashboard, "DB_PATH", tmp_path / "none.duckdb")
    assert "pipeline.database" in run().error[0].value


def test_chat_without_key_explains_the_setup():
    app = run()
    assert any("console.groq.com" in info.value for info in app.info)
    assert not app.chat_input


def test_chat_shows_answer_tools_and_chart(monkeypatch):
    chart = {"kind": "line", "title": "T", "x": "a", "y": "b", "xs": [1, 2], "ys": [3.0, 4.0]}
    answer = {
        "role": "assistant",
        "content": "Hay 5.",
        "calls": [{"name": "make_chart", "args": {"sql": "SELECT 5", "kind": "line"}}],
        "charts": [chart, chart],  # two equal charts must not clash
    }
    monkeypatch.setenv("GROQ_API_KEY", "fake")
    monkeypatch.setattr(chat, "ask", lambda question, history: dict(answer))
    app = run()
    app.button[0].click().run()  # an example question
    app.run()  # the conversation survives a rerun
    assert not app.exception
    assert [message.name for message in app.chat_message] == ["user", "assistant"]
    assert app.code[0].value == "SELECT 5"
    assert any("make_chart" in text.value for text in app.markdown)
    next(button for button in app.button if button.label == "Borrar conversación").click().run()
    assert not app.chat_message


def test_chat_shows_friendly_errors(monkeypatch):
    def fail(question, history):
        raise agent.AgentError("Alcanzaste el límite de Groq.")

    monkeypatch.setenv("GROQ_API_KEY", "fake")
    monkeypatch.setattr(chat, "ask", fail)
    app = run()
    app.chat_input[0].set_value("¿Cuántos?").run()
    assert not app.exception
    assert "límite" in app.error[0].value
