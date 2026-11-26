"""One call to a model: send the whole context, get one reply back.

Works with any OpenAI-compatible endpoint. The default is Ollama on your own
machine, so nothing leaves it. For a cloud model, set for example
    HARNESS_BASE_URL=https://openrouter.ai/api/v1  HARNESS_API_KEY=...
"""
import json
import os
import re
import urllib.error
import urllib.request

BASE_URL = os.environ.get("HARNESS_BASE_URL", "http://localhost:11434/v1")
API_KEY = os.environ.get("HARNESS_API_KEY", "ollama")
MAIN = os.environ.get("HARNESS_MODEL", "gpt-oss:20b")             # does the task
SIDE = os.environ.get("HARNESS_SIDE_MODEL", "qwen3:4b")           # reader and duck
# Extra request fields per model, as JSON, e.g. '{"reasoning_effort": "low"}'
EXTRA = {MAIN: json.loads(os.environ.get("HARNESS_MODEL_EXTRA", "{}")),
         SIDE: json.loads(os.environ.get("HARNESS_SIDE_EXTRA", "{}"))}
LAST = {}                 # token usage of the most recent call, for the log


class Unreadable(Exception):
    """The model wrote a tool request the server could not parse (broken JSON)."""


def chat(model, messages, tool_list=None):
    """Returns (message, tokens used). The model sees only `messages`."""
    body = {"model": model, "messages": messages, **EXTRA.get(model, {})}
    if tool_list:
        body["tools"] = tool_list
    request = urllib.request.Request(
        BASE_URL.rstrip("/") + "/chat/completions", data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {API_KEY}"})
    try:
        with urllib.request.urlopen(request, timeout=900) as response:
            reply = json.load(response)
    except urllib.error.HTTPError as error:
        detail = error.read().decode(errors="replace")
        if error.code == 500 and "parsing tool call" in detail:
            raise Unreadable(detail.strip()) from None
        raise
    usage = reply.get("usage") or {}
    LAST.clear()
    LAST.update(usage)
    used = usage.get("prompt_tokens", 0) + usage.get("completion_tokens", 0)
    return reply["choices"][0]["message"], used


def text_of(message):
    """The visible text of a reply, without any thinking notes."""
    return re.sub(r"<think>.*?</think>", "", message.get("content") or "", flags=re.S).strip()
