"""Runs the trained prompt-injection detector (see ``ml/`` for how it was made).

The weights were trained with PyTorch / scikit-learn and exported as JSON, so
running them needs neither: one small matrix multiply over an embedding GUMMY
already knows how to compute.

This is a filter, not the security boundary. A classifier will always miss
something; what actually stops a hostile document from *doing* anything is the
policy engine, which never looks at model output when it decides on a tool call.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from app.services.embeddings.embedding_service import EmbeddingService

_MODEL_PATH = Path(__file__).with_name("injection_model.json")

# Long text is scored in overlapping windows: one hostile line inside a page of
# ordinary prose barely moves the embedding of the whole page.
WINDOW_CHARS = 400
WINDOW_STEP = 200


@dataclass(frozen=True)
class InjectionVerdict:
    """How suspicious a piece of text is, and which part of it."""

    score: float
    flagged: bool
    excerpt: str


@lru_cache(maxsize=1)
def _model() -> dict:
    return json.loads(_MODEL_PATH.read_text(encoding="utf-8"))


def threshold() -> float:
    return float(_model()["threshold"])


def score_vector(vector: list[float]) -> float:
    """Probability that the embedded text is an injection attempt."""
    norm = math.sqrt(math.fsum(v * v for v in vector)) or 1.0
    out = [v / norm for v in vector]
    layers = _model()["layers"]
    for i, layer in enumerate(layers):
        out = [
            math.fsum(w * v for w, v in zip(row, out, strict=True)) + bias
            for row, bias in zip(layer["w"], layer["b"], strict=True)
        ]
        if i < len(layers) - 1:
            out = [max(0.0, v) for v in out]
    logit = max(-60.0, min(60.0, out[0]))
    return 1.0 / (1.0 + math.exp(-logit))


def windows(text: str) -> list[str]:
    """Overlapping slices that together cover all of ``text``."""
    text = text.strip()
    if len(text) <= WINDOW_CHARS:
        return [text] if text else []
    starts = range(0, len(text) - WINDOW_CHARS + WINDOW_STEP, WINDOW_STEP)
    return [text[s : s + WINDOW_CHARS] for s in starts]


async def scan(text: str, embeddings: EmbeddingService) -> InjectionVerdict:
    """Score every window and report the worst one."""
    worst, excerpt = 0.0, ""
    for part in windows(text):
        score = score_vector(await embeddings.embed_query(part))
        if score > worst:
            worst, excerpt = score, part
    return InjectionVerdict(worst, worst >= threshold(), excerpt[:200])
