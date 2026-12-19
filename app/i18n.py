"""Internacionalização (i18n) do Shark3.

- `LANGUAGES`: idiomas suportados (código, nome nativo).
- `detect_system_language()`: identifica o idioma do sistema na primeira execução.
- `set_language(code)` / `get_language()`: idioma atual (persistido em config.json).
- `tr(text)`: traduz uma string; o texto-fonte (português) é a própria chave.
"""
from __future__ import annotations

from . import i18n_de, i18n_en, i18n_es, i18n_fr, i18n_it

DEFAULT_LANGUAGE = "pt"

LANGUAGES: list[tuple[str, str]] = [
    ("pt", "Português (Brasil)"),
    ("en", "English"),
    ("es", "Español"),
    ("fr", "Français"),
    ("de", "Deutsch"),
    ("it", "Italiano"),
]

SUPPORTED = {code for code, _ in LANGUAGES}

CATALOG: dict[str, dict[str, str]] = {
    "en": i18n_en.TRANSLATIONS,
    "es": i18n_es.TRANSLATIONS,
    "fr": i18n_fr.TRANSLATIONS,
    "de": i18n_de.TRANSLATIONS,
    "it": i18n_it.TRANSLATIONS,
}

_language = DEFAULT_LANGUAGE


def normalize_language(code: str | None) -> str:
    code = (code or "").strip().lower().replace("_", "-")
    if code in SUPPORTED:
        return code
    base = code.split("-", 1)[0]
    return base if base in SUPPORTED else ""


def detect_system_language() -> str:
    """Idioma do sistema operacional (ex.: pt_BR -> pt; desconhecido -> en)."""
    name = ""
    try:
        from PySide6.QtCore import QLocale

        name = QLocale.system().name()
    except Exception:  # noqa: BLE001
        try:
            import locale

            name = locale.getlocale()[0] or ""
        except Exception:  # noqa: BLE001
            name = ""
    return normalize_language(name) or "en"


def get_language() -> str:
    return _language


def set_language(code: str | None) -> str:
    global _language
    _language = normalize_language(code) or DEFAULT_LANGUAGE
    return _language


def tr(text: str) -> str:
    """Traduz o texto-fonte (português) para o idioma atual."""
    if _language == DEFAULT_LANGUAGE or not text:
        return text
    table = CATALOG.get(_language, {})
    hit = table.get(text)
    if hit is not None:
        return hit
    # fallback para inglês quando faltar alguma entrada no idioma atual
    return CATALOG.get("en", {}).get(text, text)


def language_name(code: str | None = None) -> str:
    target = normalize_language(code) or _language
    for key, label in LANGUAGES:
        if key == target:
            return label
    return target
