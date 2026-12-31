"""Originality checker: n-gram overlap & stopword-filtered content cosine similarity."""
from __future__ import annotations

import math
import re
import unicodedata
from collections import Counter
from typing import Any

STOPWORDS = {
    "a", "al", "algo", "asi", "como", "con", "cuando", "de", "del", "desde", "e",
    "el", "ella", "en", "entre", "era", "es", "esa", "ese", "eso", "esta", "este",
    "esto", "fue", "ha", "hay", "la", "las", "le", "les", "lo", "los", "mas", "me",
    "mi", "muy", "ni", "no", "nos", "o", "para", "pero", "por", "que", "se", "si",
    "sin", "sobre", "solo", "son", "su", "sus", "te", "ti", "tu", "un", "una", "unas",
    "uno", "unos", "y", "ya", "the", "and", "to", "of", "in", "is", "it", "for", "on",
}


def _normalize(text: str) -> list[str]:
    text = unicodedata.normalize("NFKD", text.lower())
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    return re.findall(r"[a-z0-9]+", text)


def _content_tokens(tokens: list[str]) -> list[str]:
    return [t for t in tokens if len(t) > 2 and t not in STOPWORDS]


def _ngrams(tokens: list[str], n: int) -> set[tuple[str, ...]]:
    if len(tokens) < n:
        return set()
    return {tuple(tokens[i : i + n]) for i in range(len(tokens) - n + 1)}


def _jaccard(a: set[Any], b: set[Any]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def _cosine(tokens_a: list[str], tokens_b: list[str]) -> float:
    if not tokens_a or not tokens_b:
        return 0.0
    ca, cb = Counter(tokens_a), Counter(tokens_b)
    common = set(ca) & set(cb)
    dot = sum(ca[t] * cb[t] for t in common)
    na = math.sqrt(sum(v * v for v in ca.values()))
    nb = math.sqrt(sum(v * v for v in cb.values()))
    if na == 0 or nb == 0:
        return 0.0
    return dot / (na * nb)


def check_originality(
    script_text: str,
    corpus: list[dict[str, str]],
    max_ngram3: float = 0.15,
    max_cosine: float = 0.35,
) -> dict[str, Any]:
    """Compare script_text against reference transcripts and previous scripts.

    Returns originality_score in [0, 1] (higher = more original) and passed flag."""
    s_tokens = _normalize(script_text)
    s_content = _content_tokens(s_tokens)
    s_3 = _ngrams(s_tokens, 3)
    s_4 = _ngrams(s_tokens, 4)

    comparisons: list[dict[str, Any]] = []
    worst_ngram3 = 0.0
    worst_cosine = 0.0

    for item in corpus:
        other_text = item.get("text") or ""
        if not other_text.strip():
            continue
        o_tokens = _normalize(other_text)
        o_content = _content_tokens(o_tokens)
        j3 = _jaccard(s_3, _ngrams(o_tokens, 3))
        j4 = _jaccard(s_4, _ngrams(o_tokens, 4))
        cos = _cosine(s_content, o_content)
        worst_ngram3 = max(worst_ngram3, j3)
        worst_cosine = max(worst_cosine, cos)
        comparisons.append(
            {
                "label": item.get("label", "unknown"),
                "kind": item.get("kind", "reference"),
                "jaccard_3gram": round(j3, 4),
                "jaccard_4gram": round(j4, 4),
                "cosine": round(cos, 4),
            }
        )

    max_sim = max(worst_ngram3, worst_cosine)
    originality_score = round(max(0.0, 1.0 - max_sim), 4)
    passed = (worst_ngram3 <= max_ngram3) and (worst_cosine <= max_cosine)

    return {
        "originality_score": originality_score,
        "passed": passed,
        "thresholds": {"max_ngram3": max_ngram3, "max_cosine": max_cosine},
        "worst_ngram3": round(worst_ngram3, 4),
        "worst_cosine": round(worst_cosine, 4),
        "comparisons": comparisons,
    }
