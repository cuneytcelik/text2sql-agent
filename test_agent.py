import json
import sqlite3

import httpx
import pytest

from agent import build_agent, clean_sql
from llm import chat_model


@pytest.fixture
def db(tmp_path):
    path = tmp_path / "plants.db"
    with sqlite3.connect(path) as con:
        con.execute("CREATE TABLE plant (name TEXT, mwh REAL)")
        con.executemany("INSERT INTO plant VALUES (?, ?)", [("Solar", 40), ("Wind", 90)])
    con.close()
    return path


class FakeModel:
    """Gives prepared answers and remembers the prompts it was sent."""

    def __init__(self, *answers):
        self.answers = list(answers)
        self.prompts = []

    def __call__(self, prompt):
        self.prompts.append(prompt)
        return self.answers[min(len(self.prompts), len(self.answers)) - 1]


def test_answers_on_the_first_try(db):
    model = FakeModel("SELECT name FROM plant ORDER BY mwh DESC LIMIT 1")
    result = build_agent(db, model).invoke({"question": "Which plant produced the most?"})
    assert result["rows"] == [("Wind",)]
    assert result["attempts"] == 1
    assert "CREATE TABLE plant" in model.prompts[0]


def test_repairs_a_failed_query(db):
    model = FakeModel("SELECT title FROM plant", "SELECT name FROM plant ORDER BY name")
    result = build_agent(db, model).invoke({"question": "List the plants"})
    assert result["rows"] == [("Solar",), ("Wind",)]
    assert result["attempts"] == 2
    assert "no such column: title" in model.prompts[1]


def test_gives_up_after_the_limit(db):
    result = build_agent(db, FakeModel("nonsense")).invoke({"question": "?"})
    assert result["attempts"] == 3
    assert result["error"]


@pytest.mark.parametrize("sql", ["DELETE FROM plant", "DROP TABLE plant", "PRAGMA user_version = 5"])
def test_never_writes(db, sql):
    result = build_agent(db, FakeModel(sql)).invoke({"question": "Remove everything"})
    assert result["error"]
    con = sqlite3.connect(db)
    assert con.execute("SELECT count(*) FROM plant").fetchone() == (2,)
    con.close()


def test_clean_sql():
    assert clean_sql("```sql\nSELECT 1;\n```") == "SELECT 1"


def test_chat_model_sends_the_prompt(monkeypatch):
    monkeypatch.setenv("LLM_BASE_URL", "http://llm.test/v1/")
    monkeypatch.setenv("LLM_MODEL", "demo")

    def reply(request):
        assert request.url.path == "/v1/chat/completions"
        prompt = json.loads(request.content)["messages"][0]["content"]
        return httpx.Response(200, json={"choices": [{"message": {"content": prompt.upper()}}]})

    ask = chat_model(httpx.Client(transport=httpx.MockTransport(reply)))
    assert ask("hello") == "HELLO"
