"""Client for any chat API that follows the OpenAI format."""

import os

import httpx


def chat_model(client: httpx.Client | None = None):
    """Return a prompt-to-text function configured by LLM_BASE_URL, LLM_MODEL and LLM_API_KEY."""
    base_url = os.environ["LLM_BASE_URL"].rstrip("/")
    model = os.environ["LLM_MODEL"]
    headers = {"Authorization": f"Bearer {os.environ.get('LLM_API_KEY', '')}"}
    client = client or httpx.Client(timeout=60)

    def ask(prompt: str) -> str:
        response = client.post(
            f"{base_url}/chat/completions",
            headers=headers,
            json={"model": model, "messages": [{"role": "user", "content": prompt}]},
        )
        response.raise_for_status()
        return response.json()["choices"][0]["message"]["content"]

    return ask
