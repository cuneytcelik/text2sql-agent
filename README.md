# text2sql-agent

A small agent that answers questions about a SQLite database. A language model writes a query, the agent runs it, and if the query fails the model gets the error and tries again. Built with LangGraph.

```mermaid
flowchart LR
    Q[Question] --> W[Write SQL] --> R[Run read-only]
    R -->|error, attempts left| W
    R -->|rows or limit reached| A[Answer]
```

## Run it

```bash
pip install -r requirements.txt
pytest

export LLM_BASE_URL=http://localhost:11434/v1   # any API in the OpenAI chat format
export LLM_MODEL=your-model
export LLM_API_KEY=...                          # if the API needs one
python main.py your.db "Which plant produced the most?"
```

The tests need no model and no key. They use a fake model with prepared answers, so they check the agent's own logic: the first try, the repair, the attempt limit and the write protection.

## Design choices

- **The model is a plain function** from prompt to text. That makes it easy to swap providers and to test.
- **The database decides what is allowed.** The connection is read-only and a SQLite authorizer refuses everything except reads. The prompt is not a safety measure.
- **Errors go back to the model as they are.** "no such column: title" is a better hint than "query failed".
- **There is a hard limit** of three attempts and 100 rows.

## Limits

- A query can run and still answer the wrong question. This project does not measure that. The next step would be a set of questions with known results.
- There is no time limit for slow queries.

## About this repository

A small demo project on synthetic data, written with the help of an AI assistant. It contains no code or data from an employer or client.

## License

MIT
