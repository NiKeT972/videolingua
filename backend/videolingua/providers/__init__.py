"""External services: speech-to-text, translation, text-to-speech and lip-sync."""


class ProviderError(RuntimeError):
    """A provider call failed or a provider is not configured."""
