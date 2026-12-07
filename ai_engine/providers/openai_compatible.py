from __future__ import annotations

from jmi_shared import netguard

from .base import EXTRACTION_PROMPT, Provider, ProviderError, parse_skill_json


class OpenAICompatibleProvider(Provider):
    """Any server implementing /v1/models and /v1/chat/completions (incl. local LM servers)."""
    default_endpoint = ""

    def _url(self, path):
        base = self.cfg.endpoint.rstrip("/")
        return base + path

    def _headers(self):
        return {"Authorization": f"Bearer {self.cfg.api_key}"} if self.cfg.api_key else {}

    def list_models(self) -> list[str]:
        with netguard.client(self.feature, timeout=15) as c:
            r = c.get(self._url("/models"), headers=self._headers())
            r.raise_for_status()
            return [m["id"] for m in r.json().get("data", [])]

    def extract_skills(self, text: str) -> list[str]:
        with netguard.client(self.feature, timeout=self.cfg.timeout_s) as c:
            r = c.post(self._url("/chat/completions"), headers=self._headers(), json={
                "model": self.cfg.model,
                "messages": [{"role": "user", "content": EXTRACTION_PROMPT + text[:8000]}],
                "response_format": {"type": "json_object"}})
            if r.status_code >= 400:
                raise ProviderError(f"provider error {r.status_code}: {r.text[:200]}")
            return parse_skill_json(r.json()["choices"][0]["message"]["content"])
