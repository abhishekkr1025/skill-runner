import json

import requests

from config import DEFAULT_MODEL, NUM_CTX, OLLAMA_URL


def chat(system, user, model=None, temperature=0.2, json_mode=False):
    payload = {
        "model": model or DEFAULT_MODEL,
        "stream": False,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "options": {"temperature": temperature, "num_ctx": NUM_CTX},
    }
    if json_mode:
        payload["format"] = "json"
    response = requests.post(f"{OLLAMA_URL}/api/chat", json=payload, timeout=900)
    response.raise_for_status()
    return response.json()["message"]["content"]


def chat_json(system, user, model=None):
    text = chat(system, user, model=model, temperature=0.1, json_mode=True)
    return json.loads(text)
