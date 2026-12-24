"""Splitting an answer into claims, and the checks that need no model.

A 3B model is a mediocre judge, but it is reliably bad at one specific thing:
noticing that a number changed. Numbers and dates are also where a wrong answer
hurts most. So those are compared exactly, in code, and a mismatch cannot be
overruled by the model.
"""

from __future__ import annotations

import re

_SENTENCE = re.compile(r"(?<=[.!?])\s+(?=[\"'(A-Z0-9₹$])|\n+")
_CITATION = re.compile(r"\s*\[(?:\d+(?:\s*,\s*\d+)*)\]")
_BULLET = re.compile(r"^\s*(?:[-*•]|\d+[.)])\s+")
_NUMBER = re.compile(r"\d+(?:[.,:/]\d+)*")
_WORDS = ("zero", "one", "two", "three", "four", "five", "six") + (
    "seven",
    "eight",
    "nine",
    "ten",
    "eleven",
    "twelve",
)
_WORD_NUMBERS = {word: str(i) for i, word in enumerate(_WORDS)}
# Sentences that assert nothing about the user's knowledge.
_NOT_A_CLAIM = re.compile(
    r"^(?:sure|of course|here(?:'s| is| are)|let me know|i hope|hope this|"
    r"feel free|would you like|do you want|is there anything|"
    r"i (?:don't|do not) know)\b",
    re.IGNORECASE,
)


def split_claims(answer: str) -> list[str]:
    """The answer's sentences, with bullets and [n] citations removed."""
    parts = (
        _BULLET.sub("", _CITATION.sub("", p)).strip() for p in _SENTENCE.split(answer)
    )
    return [p for p in parts if re.search(r"\w", p)]


def is_claim(sentence: str) -> bool:
    """Whether a sentence states something that evidence could support."""
    return not sentence.endswith("?") and not _NOT_A_CLAIM.match(sentence)


def numbers(text: str) -> set[str]:
    """Every number in the text, in one canonical spelling."""
    found = {m.replace(",", "") for m in _NUMBER.findall(text)}
    words = re.findall(r"[a-z]+", text.lower())
    return found | {_WORD_NUMBERS[w] for w in words if w in _WORD_NUMBERS}


def missing_numbers(claim: str, evidence: str) -> set[str]:
    """Numbers the claim states that the evidence never mentions."""
    # "one" is usually a pronoun or an article, not a quantity.
    return numbers(claim) - numbers(evidence) - {"1"}
