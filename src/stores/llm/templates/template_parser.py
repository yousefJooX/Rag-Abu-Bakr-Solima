"""Load and render prompt templates with a default language fallback."""

from collections.abc import Mapping
from importlib import import_module
from importlib.util import find_spec
from string import Template


class TemplateParser:
    """Render templates from locale modules such as `locales.en.rag`."""

    def __init__(self, language: str | None = None, default_language: str = "en"):
        """Select a language, defaulting to English if the fallback is unavailable."""
        self.default_language = self._available_language(default_language) or "en"
        self.language = self.default_language
        self.set_language(language)

    def set_language(self, language: str | None) -> None:
        """Use the requested locale if it exists, or use the default locale."""
        self.language = self._available_language(language) or self.default_language

    @staticmethod
    def _available_language(language: str | None) -> str | None:
        """Resolve a locale code such as ar-EG to a matching package."""
        locale = (language or "").strip().lower().replace("-", "_")
        if not locale.isascii() or not locale.isidentifier():
            return None

        for candidate in dict.fromkeys((locale, locale.split("_", 1)[0])):
            if candidate and find_spec(f"{__package__}.locales.{candidate}") is not None:
                return candidate
        return None

    def get(
        self,
        group: str,
        key: str,
        variables: Mapping[str, object] | None = None,
    ) -> str | None:
        """Render the named template, trying the default locale for missing groups or keys."""
        if not group or not key or not group.isidentifier() or not key.isidentifier():
            return None

        for language in dict.fromkeys((self.language, self.default_language)):
            module_path = f"{__package__}.locales.{language}.{group}"
            try:
                module = import_module(module_path)
            except ModuleNotFoundError as error:
                if error.name != module_path:
                    raise
                continue

            template = getattr(module, key, None)
            if isinstance(template, Template):
                return template.substitute(variables if variables is not None else {})
        return None