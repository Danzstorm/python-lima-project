"""The agent without internet: a fake model answers what each test tells it to."""

import groq
import httpx
import pytest
from langchain_core.language_models import GenericFakeChatModel
from langchain_core.messages import AIMessage

from agent import agent
from agent.agent import AgentError, ask


class FakeModel(GenericFakeChatModel):
    seen: list = []
    error: Exception | None = None

    def bind_tools(self, tools, **kwargs):
        return self

    def _generate(self, messages, *args, **kwargs):
        self.seen.append(messages)
        if self.error:
            raise self.error
        return super()._generate(messages, *args, **kwargs)


def fake(*replies, error=None):
    return FakeModel(messages=iter(replies), seen=[], error=error)


def call(name, **args):
    return AIMessage("", tool_calls=[{"name": name, "args": args, "id": name}])


def test_answers_with_the_data():
    sql = "SELECT count(*) > 10000 AS many FROM earthquakes"
    model = fake(call("query_catalog", sql=sql), AIMessage("Hay más de 10 000."))
    answer = ask("¿Cuántos?", model=model)
    assert answer["content"] == "Hay más de 10 000."
    assert answer["calls"] == [{"name": "query_catalog", "args": {"sql": sql}}]
    assert model.seen[1][-1].content == "many\nTrue"  # the model received the rows


def test_uses_two_tools_in_sequence():
    model = fake(
        call("earthquakes_near", city="Lima", radius_km=100, min_magnitude=6),
        call("make_chart", sql="SELECT 1 AS a, 2 AS b", kind="bar", x="a", y="b", title="T"),
        AIMessage("Listo."),
    )
    answer = ask("¿Qué pasó cerca de Lima?", model=model)
    assert [used["name"] for used in answer["calls"]] == ["earthquakes_near", "make_chart"]
    assert answer["charts"][0]["ys"] == [2.0]


def test_model_can_correct_its_sql():
    model = fake(
        call("query_catalog", sql="SELECT nope FROM earthquakes"),
        call("query_catalog", sql="SELECT 1"),
        AIMessage("Listo."),
    )
    assert ask("¿Cuántos?", model=model)["content"] == "Listo."
    assert model.seen[1][-1].content.startswith("ERROR")


def test_wrong_tool_arguments_go_back_to_the_model():
    model = fake(
        call("make_chart", sql="SELECT 1 AS a", kind="pie", x="a", y="a", title="T"),
        AIMessage("No pude."),
    )
    answer = ask("Haz una torta", model=model)
    assert answer["content"] == "No pude."
    assert answer["charts"] == []


def test_stops_after_too_many_calls():
    model = fake(*[call("query_catalog", sql="SELECT 1")] * 10)
    with pytest.raises(AgentError, match="vueltas"):
        ask("¿Cuántos?", model=model)
    assert len(model.seen) == agent.MAX_MODEL_CALLS


def test_empty_answer_is_an_error():
    with pytest.raises(AgentError, match="no terminó"):
        ask("¿Cuántos?", model=fake(AIMessage("")))


def test_history_is_trimmed():
    history = [{"role": "user", "content": "x" * 5000}] * 20
    model = fake(AIMessage("Listo."))
    ask("¿Cuántos?", history, model)
    assert len(model.seen[0]) == 1 + agent.MAX_HISTORY_MESSAGES + 1  # system + history + question
    assert len(model.seen[0][1].content) == agent.MAX_HISTORY_CHARS


@pytest.mark.parametrize(
    "kind, status, expected",
    [
        (groq.RateLimitError, 429, "límite"),
        (groq.AuthenticationError, 401, "clave"),
        (groq.BadRequestError, 400, "armó mal"),
        (groq.InternalServerError, 500, "no pudo responder"),
    ],
)
def test_groq_errors_are_friendly(kind, status, expected):
    response = httpx.Response(status, request=httpx.Request("POST", "https://api.groq.com"))
    with pytest.raises(AgentError, match=expected):
        ask("¿Cuántos?", model=fake(error=kind("secret detail", response=response, body=None)))


def test_connection_error_is_friendly():
    error = groq.APIConnectionError(request=httpx.Request("POST", "https://api.groq.com"))
    with pytest.raises(AgentError, match="conexión"):
        ask("¿Cuántos?", model=fake(error=error))


def test_missing_key_is_friendly(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    with pytest.raises(AgentError, match="GROQ_API_KEY"):
        ask("¿Cuántos?")
