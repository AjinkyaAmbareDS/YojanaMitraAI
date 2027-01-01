"""Multilingual helper for EN / HI / MR translations."""
import json
from pathlib import Path
from config import Config

_I18N_DIR = Path(__file__).resolve().parent.parent / "public" / "i18n"
_CACHE = {}


def normalize_lang(lang: str | None) -> str:
    code = (lang or Config.DEFAULT_LANGUAGE).strip().lower()
    return code if code in Config.SUPPORTED_LANGUAGES else Config.DEFAULT_LANGUAGE


def load_ui_strings(lang: str) -> dict:
    code = normalize_lang(lang)
    if code not in _CACHE:
        path = _I18N_DIR / f"{code}.json"
        if path.exists():
            _CACHE[code] = json.loads(path.read_text(encoding="utf-8"))
        else:
            _CACHE[code] = {}
    return _CACHE[code]


def pick_localized(row: dict, prefix: str, lang: str) -> str:
    """Return e.g. row['title_mr'] falling back to row['title_en']."""
    code = normalize_lang(lang)
    val = row.get(f"{prefix}_{code}")
    if val:
        return val
    return row.get(f"{prefix}_en") or ""
