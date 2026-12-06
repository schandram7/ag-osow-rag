"""Minimal client for any OpenAI-compatible chat and embedding endpoint.

Works with a free local model through Ollama (the default), and with any other server
that speaks the same chat-completions format (vLLM, LM Studio, hosted APIs).

Settings come from environment variables:
    LLM_BASE_URL  default http://localhost:11434/v1   (Ollama on this machine)
    LLM_MODEL     default qwen2.5:7b
    LLM_API_KEY   optional; local servers do not need one
    EMBED_MODEL   default nomic-embed-text (only used for optional dense retrieval)
"""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request

DEFAULT_BASE_URL = "http://localhost:11434/v1"
DEFAULT_MODEL = "qwen2.5:7b"
DEFAULT_EMBED_MODEL = "nomic-embed-text"


def llm_configured() -> bool:
    """True when the user has pointed the project at a model."""
    return bool(os.environ.get("LLM_MODEL") or os.environ.get("LLM_BASE_URL"))


def as_tool(name: str, description: str, parameters: dict) -> dict:
    """Wrap a JSON schema in the chat-completions tool format."""
    return {"type": "function",
            "function": {"name": name, "description": description, "parameters": parameters}}


class ChatClient:
    def __init__(self, base_url: str | None = None, model: str | None = None,
                 api_key: str | None = None, timeout: float = 180):
        self.base_url = (base_url or os.environ.get("LLM_BASE_URL") or DEFAULT_BASE_URL).rstrip("/")
        self.model = model or os.environ.get("LLM_MODEL") or DEFAULT_MODEL
        self.api_key = api_key or os.environ.get("LLM_API_KEY", "")
        self.timeout = timeout

    def chat(self, messages: list[dict], tools: list[dict] | None = None,
             tool_choice: dict | str | None = None, max_tokens: int = 1500,
             temperature: float = 0.0) -> dict:
        """Send one chat request and return the assistant message as a dict."""
        body = {"model": self.model, "messages": messages,
                "max_tokens": max_tokens, "temperature": temperature}
        if tools:
            body["tools"] = tools
        if tool_choice:
            body["tool_choice"] = tool_choice
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        req = urllib.request.Request(f"{self.base_url}/chat/completions",
                                     data=json.dumps(body).encode(), headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                data = json.loads(resp.read())
        except urllib.error.URLError as e:
            raise RuntimeError(
                f"Could not reach the model at {self.base_url} ({e}). "
                "Is Ollama running? Try: ollama serve  and  ollama pull " + self.model) from e
        return data["choices"][0]["message"]

    def embed(self, texts: list[str], model: str | None = None) -> list[list[float]]:
        """Return one embedding vector per text."""
        body = {"model": model or os.environ.get("EMBED_MODEL") or DEFAULT_EMBED_MODEL, "input": texts}
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        req = urllib.request.Request(f"{self.base_url}/embeddings",
                                     data=json.dumps(body).encode(), headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                data = json.loads(resp.read())
        except urllib.error.URLError as e:
            raise RuntimeError(f"Could not reach the embedding model at {self.base_url} ({e}).") from e
        return [d["embedding"] for d in sorted(data["data"], key=lambda d: d["index"])]


def tool_calls(message: dict) -> list[tuple[str, str, dict]]:
    """Return (call_id, tool_name, arguments) for each tool call in a message."""
    out = []
    for i, c in enumerate(message.get("tool_calls") or []):
        fn = c.get("function", {})
        args = fn.get("arguments") or {}
        if isinstance(args, str):
            try:
                args = json.loads(args) if args.strip() else {}
            except json.JSONDecodeError:
                args = {"_unparsed": args}
        out.append((c.get("id") or f"call_{i}", fn.get("name", ""), args))
    return out
