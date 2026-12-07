"""Anthropic Claude adapter using the official ``anthropic`` SDK (optional dependency).

NetGuard is enforced before every call (``check_allowed``) and at socket level, so the
SDK can never reach the network while external AI is disabled.
"""
from __future__ import annotations

from .base import EXTRACTION_PROMPT, Provider, ProviderError, parse_skill_json

DEFAULT_MODEL = "claude-opus-5-5"


class AnthropicProvider(Provider):
    default_endpoint = "https://api.anthropic.com"

    def _client(self):
        try:
            import anthropic
        except ImportError as exc:
            raise ProviderError("the 'anthropic' package is not installed (install the [online] extra)") from exc
        self.check_allowed()
        return anthropic.Anthropic(api_key=self.cfg.api_key or None,
                                   base_url=self.cfg.endpoint or self.default_endpoint,
                                   timeout=float(self.cfg.timeout_s), max_retries=2)

    def list_models(self) -> list[str]:
        return [m.id for m in self._client().models.list()]

    def extract_skills(self, text: str) -> list[str]:
        client = self._client()
        model = self.cfg.model or DEFAULT_MODEL
        kwargs = dict(model=model, max_tokens=2048, output_config={"effort": "low"},
                      messages=[{"role": "user", "content": EXTRACTION_PROMPT + text[:8000]}])
        if model in ("claude-opus-5-5", "claude-fable-5-2", "claude-sonnet-5-5"):
            # server-side fallback on policy refusals (routes by refusal category)
            response = client.beta.messages.create(betas=["server-side-fallback-2026-07-01"],
                                                   fallbacks="default", **kwargs)
        else:
            response = client.messages.create(**kwargs)
        if response.stop_reason == "refusal":
            raise ProviderError("the model declined this request")
        text_out = "".join(b.text for b in response.content if b.type == "text")
        return parse_skill_json(text_out)
