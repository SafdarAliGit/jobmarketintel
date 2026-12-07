from __future__ import annotations

from jmi_shared import netguard

from .base import EXTRACTION_PROMPT, Provider, ProviderError, parse_skill_json


class OllamaProvider(Provider):
    """Local Ollama server (loopback is permitted even in offline mode)."""
    default_endpoint = "http://127.0.0.1:11434"

    def _url(self, path):
        return (self.cfg.endpoint or self.default_endpoint).rstrip("/") + path

    def list_models(self) -> list[str]:
        with netguard.client(self.feature, timeout=10) as c:
            r = c.get(self._url("/api/tags"))
            r.raise_for_status()
            return [m["name"] for m in r.json().get("models", [])]

    def extract_skills(self, text: str) -> list[str]:
        with netguard.client(self.feature, timeout=self.cfg.timeout_s) as c:
            r = c.post(self._url("/api/generate"), json={
                "model": self.cfg.model, "prompt": EXTRACTION_PROMPT + text[:8000], "format": "json",
                "stream": False, "think": False, "options": {"temperature": 0}})
            if r.status_code >= 400:
                raise ProviderError(f"ollama error {r.status_code}: {r.text[:200]}")
            return parse_skill_json(r.json().get("response", ""))
