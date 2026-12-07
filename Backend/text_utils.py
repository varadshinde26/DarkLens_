"""Shared text helpers (framework-free)."""
from __future__ import annotations

import re
import unicodedata

_WS = re.compile(r"\s+")
_CTRL = re.compile(r"[\u0000-\u0008\u000b\u000c\u000e-\u001f\u007f]")


def clean_text(text) -> str:
    """Normalise whitespace / control chars; tolerate None and non-str input."""
    if text is None:
        return ""
    text = unicodedata.normalize("NFKC", str(text)).replace("\u2019", "'")
    text = _CTRL.sub(" ", text)
    return _WS.sub(" ", text).strip()


def normalize_key(text: str) -> str:
    """Lower-cased, punctuation-light key used for de-duplication."""
    t = clean_text(text).lower()
    return re.sub(r"[^a-z0-9: ]+", "", t)


def prep(text) -> str:
    """Module-level (picklable) preprocessor for the TF-IDF vectorisers."""
    return clean_text(text).lower()
