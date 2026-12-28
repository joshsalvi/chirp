"""Bird names in other languages, from eBird's taxonomy (no key needed).

Each language is fetched once and cached in data/species_names/<locale>.json
as {English common name: local name}. Only languages checked to return
translated names (Dec 2026) are offered.
"""
import json
import logging
import os
import threading
from typing import Dict, Optional

import httpx

logger = logging.getLogger("chirp.species_names")
URL = "https://api.ebird.org/v2/ref/taxonomy/ebird"

LANGUAGES = {
    "ar": "العربية", "bg": "Български", "ca": "Català", "cs": "Čeština", "cy": "Cymraeg", "da": "Dansk",
    "de": "Deutsch", "el": "Ελληνικά", "es": "Español", "es_MX": "Español (México)", "et": "Eesti",
    "eu": "Euskara", "fa": "فارسی", "fi": "Suomi", "fr": "Français", "fr_CA": "Français (Canada)",
    "gl": "Galego", "he": "עברית", "hr": "Hrvatski", "hu": "Magyar", "hy": "Հայերեն", "is": "Íslenska",
    "it": "Italiano", "ja": "日本語", "ko": "한국어", "lt": "Lietuvių", "lv": "Latviešu", "mn": "Монгол",
    "nl": "Nederlands", "no": "Norsk", "pl": "Polski", "pt_BR": "Português (Brasil)", "pt_PT": "Português (Portugal)",
    "ro": "Română", "ru": "Русский", "sk": "Slovenčina", "sl": "Slovenščina", "sq": "Shqip", "sr": "Srpski",
    "sv": "Svenska", "tr": "Türkçe", "uk": "Українська", "zh_SIM": "中文（简体）",
}
# Species with a name in each language, measured against eBird's ~11,200
# (Dec 2026). Under FULL_AT the language mostly covers that region's birds.
COVERAGE = {
    "ar": 572, "bg": 11134, "ca": 11187, "cs": 11201, "cy": 656, "da": 11113, "de": 11146, "el": 1025,
    "es": 11185, "es_MX": 11179, "et": 8402, "eu": 1670, "fa": 581, "fi": 11096, "fr": 11201, "fr_CA": 11201,
    "gl": 712, "he": 1246, "hr": 10513, "hu": 1090, "hy": 376, "is": 2783, "it": 737, "ja": 10607, "ko": 629,
    "lt": 901, "lv": 2034, "mn": 541, "nl": 11171, "no": 11153, "pl": 11201, "pt_BR": 11201, "pt_PT": 11101,
    "ro": 927, "ru": 10340, "sk": 11201, "sl": 1377, "sq": 372, "sr": 11191, "sv": 11201, "tr": 11184,
    "uk": 10857, "zh_SIM": 11201,
}
FULL_AT = 10000
_lock = threading.Lock()
_mem: Dict[str, dict] = {}


def _dir() -> str:
    from ..config import settings
    d = os.path.join(settings.data_dir, "species_names")
    os.makedirs(d, exist_ok=True)
    return d


def _fetch(locale: str, key: Optional[str]) -> list:
    h = {"X-eBirdApiToken": key} if key else {}
    r = httpx.get(URL, params={"fmt": "json", "locale": locale, "cat": "species"}, headers=h, timeout=60)
    r.raise_for_status()
    return r.json()


def names(locale: str, ebird_key: Optional[str] = None) -> Dict[str, str]:
    """{English common name: name in locale}, only where they differ."""
    if locale not in LANGUAGES:
        raise ValueError("Unsupported language")
    if locale in _mem:
        return _mem[locale]
    path = os.path.join(_dir(), f"{locale}.json")
    with _lock:
        if locale in _mem:
            return _mem[locale]
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                _mem[locale] = json.load(f)
            return _mem[locale]
        en = {r["speciesCode"]: r["comName"] for r in _fetch("en", ebird_key)}
        out = {}
        for r in _fetch(locale, ebird_key):
            e = en.get(r["speciesCode"])
            if e and r.get("comName") and r["comName"] != e:
                out[e] = r["comName"]
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
        os.replace(tmp, path)
        _mem[locale] = out
        logger.info("Species names: %d in %s", len(out), locale)
        return out
