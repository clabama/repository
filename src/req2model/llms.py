"""Local LLM backend via Ollama HTTP API."""

import json
import urllib.request

from req2model.pipeline import LLMClient


class OllamaLLM(LLMClient):
    """Calls a local Ollama model over HTTP (uses only Python's standard library)."""

    def __init__(
        self,
        model: str = "qwen2.5:1.5b",
        temperature: float = 0.7,
        seed: int | None = None,
    ) -> None:
        self.model = model
        self.temperature = temperature
        self.seed = seed

    def generate(self, prompt: str) -> str:
        options: dict[str, float | int] = {"temperature": self.temperature}
        if self.seed is not None:
            options["seed"] = self.seed

        payload = json.dumps(
            {
                "model": self.model,
                "prompt": prompt,
                "stream": False,
                "options": options,
            }
        ).encode("utf-8")
        req = urllib.request.Request(
            "http://localhost:11434/api/generate",
            data=payload,
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=60) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        return str(body["response"])
