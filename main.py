"""Usage: python main.py database.db "Which plant produced the most?" """

import sys

from agent import build_agent
from llm import chat_model

if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    result = build_agent(sys.argv[1], chat_model()).invoke({"question": sys.argv[2]})
    print(result["sql"])
    if result["error"]:
        sys.exit(f"No answer after {result['attempts']} attempts: {result['error']}")
    print(result["columns"])
    for row in result["rows"]:
        print(row)
