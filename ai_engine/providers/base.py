"""AI provider adapters for optional LLM-assisted extraction.

Every provider returns *candidate* skill strings; the backend maps them onto the
taxonomy and sends unknown terms to the review queue — LLM output never creates
canonical skills or statistics on its own.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass

from jmi_shared import netguard

EXTRACTION_PROMPT = (
    "Extract the technical skills, tools, programming languages, frameworks, cloud services and methodologies "
    "explicitly required or mentioned in this job posting. Only include items literally present in the text. "
    'Respond with JSON only, in the form {"skills": ["..."]}.\n\nJOB POSTING:\n'
)


class ProviderError(RuntimeError):
    pass


@dataclass
class ProviderConfig:
    provider: str
    endpoint: str = ""
    model: str = ""
    api_key: str = ""
    timeout_s: int = 60


def parse_skill_json(text: str) -> list[str]:
    m = re.search(r"\{.*\}", text or "", re.S)
    if not m:
        raise ProviderError("provider did not return JSON")
    try:
        data = json.loads(m.group(0))
    except ValueError as exc:
        raise ProviderError(f"invalid JSON from provider: {exc}") from exc
    skills = data.get("skills", [])
    if not isinstance(skills, list):
        raise ProviderError("'skills' is not a list")
    return [str(s).strip()[:120] for s in skills if str(s).strip()][:100]


class Provider:
    feature = "external_ai"

    def __init__(self, cfg: ProviderConfig):
        self.cfg = cfg

    def check_allowed(self):
        netguard.check_url(self.cfg.endpoint or self.default_endpoint, self.feature)

    default_endpoint = ""

    def list_models(self) -> list[str]:
        raise NotImplementedError

    def extract_skills(self, text: str) -> list[str]:
        raise NotImplementedError

    def validate(self) -> list[str]:
        """Return a list of problems ([] = OK). Performs a live 'list models' call."""
        problems = []
        ep = self.cfg.endpoint or self.default_endpoint
        if not ep:
            problems.append("endpoint is required")
        elif not netguard.is_loopback_host(_host(ep)) and not ep.startswith("https://"):
            problems.append("non-local endpoints must use HTTPS")
        if not self.cfg.model:
            problems.append("model is required")
        if problems:
            return problems
        try:
            models = self.list_models()
        except Exception as exc:  # noqa: BLE001
            return [f"could not reach provider: {exc}"]
        if models and self.cfg.model not in models:
            problems.append(f"model '{self.cfg.model}' not available (found: {', '.join(models[:8])})")
        return problems


def _host(url: str) -> str:
    from urllib.parse import urlparse
    return urlparse(url).hostname or ""


def get_provider(cfg: ProviderConfig) -> Provider:
    from .anthropic_provider import AnthropicProvider
    from .ollama import OllamaProvider
    from .openai_compatible import OpenAICompatibleProvider
    mapping = {"ollama": OllamaProvider, "openai_compatible": OpenAICompatibleProvider,
               "anthropic": AnthropicProvider}
    if cfg.provider not in mapping:
        raise ProviderError(f"unsupported provider '{cfg.provider}'")
    return mapping[cfg.provider](cfg)
