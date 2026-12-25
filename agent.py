"""A small text-to-SQL agent: write a query, run it, repair it if it fails."""

import sqlite3
from typing import Callable, TypedDict

from langgraph.graph import END, START, StateGraph

MAX_ATTEMPTS = 3
MAX_ROWS = 100

PROMPT = """You write SQLite queries. Answer with one SELECT statement and nothing else.

Schema:
{schema}

Question: {question}
"""
REPAIR = """
Your last query failed.
Query: {sql}
Error: {error}
Write a corrected query.
"""


class State(TypedDict, total=False):
    question: str
    sql: str
    error: str | None
    columns: list[str]
    rows: list[tuple]
    attempts: int


def clean_sql(text: str) -> str:
    """Remove the Markdown fence that many models put around SQL."""
    text = text.strip()
    if text.startswith("```"):
        text = text.strip("`").removeprefix("sql")
    return text.strip().rstrip(";")


def read_only(path) -> sqlite3.Connection:
    con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    allowed = {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION}
    con.set_authorizer(lambda action, *_: sqlite3.SQLITE_OK if action in allowed else sqlite3.SQLITE_DENY)
    return con


def load_schema(path) -> str:
    con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    try:
        return "\n".join(r[0] for r in con.execute("SELECT sql FROM sqlite_master WHERE type = 'table'"))
    finally:
        con.close()


def build_agent(db_path, llm: Callable[[str], str], max_attempts: int = MAX_ATTEMPTS):
    """Return a compiled graph. ``llm`` is any function from prompt to text."""
    schema = load_schema(db_path)

    def write(state: State) -> State:
        prompt = PROMPT.format(schema=schema, question=state["question"])
        if state.get("error"):
            prompt += REPAIR.format(sql=state["sql"], error=state["error"])
        return {"sql": clean_sql(llm(prompt)), "attempts": state.get("attempts", 0) + 1}

    def run(state: State) -> State:
        con = read_only(db_path)
        try:
            cur = con.execute(state["sql"])
            if cur.description is None:
                return {"error": "The answer was not a SELECT statement."}
            return {"columns": [c[0] for c in cur.description], "rows": cur.fetchmany(MAX_ROWS), "error": None}
        except sqlite3.Error as exc:
            return {"error": str(exc)}
        finally:
            con.close()

    def next_step(state: State) -> str:
        return "write" if state["error"] and state["attempts"] < max_attempts else END

    graph = StateGraph(State)
    graph.add_node("write", write)
    graph.add_node("run", run)
    graph.add_edge(START, "write")
    graph.add_edge("write", "run")
    graph.add_conditional_edges("run", next_step, ["write", END])
    return graph.compile()
