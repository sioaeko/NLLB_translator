"""Registry of translation engines.

Add a new engine by implementing ``TranslationProvider`` and appending an
instance to ``_PROVIDERS`` below. The API automatically exposes whichever ones
report themselves available.
"""

from __future__ import annotations

from providers.base import ProviderInfo, TranslationProvider
from ollama_models import configured_models
from providers.gemini import GeminiProvider
from providers.groq import GroqGptOssProvider, GroqQwenProvider
from providers.hymt import HyMTProvider
from providers.nllb import NLLBProvider
from providers.ollama import OllamaProvider
from providers.openai_api import OpenAIProvider
from providers.openrouter import OpenRouterProvider

# Order = display order in the UI. Local engines first, then free cloud tiers,
# then paid ones.
_PROVIDERS: list[TranslationProvider] = [
    NLLBProvider(),
    HyMTProvider(),
    *(OllamaProvider(config) for config in configured_models()),
    GeminiProvider(),
    GroqQwenProvider(),
    GroqGptOssProvider(),
    OpenRouterProvider(),
    OpenAIProvider(),
]

_BY_ID = {p.id: p for p in _PROVIDERS}


def all_infos() -> list[ProviderInfo]:
    # All bundled tags share one daemon. Use one snapshot per picker refresh,
    # including when a development machine has no Ollama service running.
    models = None
    infos = []
    for provider in _PROVIDERS:
        if isinstance(provider, OllamaProvider):
            if models is None:
                models = provider.installed_models() or {}
            infos.append(provider.info(available=provider.is_available(models)))
        else:
            infos.append(provider.info())
    return infos


def available_infos() -> list[ProviderInfo]:
    return [info for info in all_infos() if info.available]


def get(provider_id: str) -> TranslationProvider | None:
    return _BY_ID.get(provider_id)


def default_id() -> str | None:
    """First available engine, preferring local/private ones."""
    for p in _PROVIDERS:
        if p.is_available():
            return p.id
    return None
