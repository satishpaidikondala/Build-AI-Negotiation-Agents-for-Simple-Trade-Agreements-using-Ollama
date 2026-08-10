import re
from typing import Dict, List

CONCESSION_KEYWORDS = [
    "agree",
    "accept",
    "concede",
    "lower",
    "reduce",
    "willing",
    "support",
    "offer",
    "flexible",
    "compromise",
    "adjust",
    "ease",
    "relax",
    "open to",
    "concession",
    "allow",
    "grant",
]

COMBATIVE_KEYWORDS = [
    "reject",
    "refuse",
    "demand",
    "insist",
    "must",
    "impossible",
    "never",
    "threat",
    "retaliate",
    "condemn",
    "unacceptable",
    "cannot accept",
    "firm",
    "no",
]


def _pattern(keyword: str) -> str:
    """Build a word-boundary regex for a keyword.

    Single words match stems (e.g. "agree" also matches "agrees", "agreed"),
    while multi-word phrases match only the full phrase.
    """
    if " " in keyword:
        return rf"\b{re.escape(keyword)}\b"
    return rf"\b{re.escape(keyword)}\w*"


def calculate_compromise(history: List[Dict], positions: dict) -> float:
    """Return a normalized compromise score in [0.0, 1.0].

    The score is the ratio of concession signals to total negotiation signals
    (concessions + combative statements) found across the full history.
    """
    if not history:
        return 0.5

    concessions = 0
    combative = 0

    for round_entry in history:
        text = " ".join(str(value) for value in round_entry.values()).lower()
        for keyword in CONCESSION_KEYWORDS:
            concessions += len(re.findall(_pattern(keyword), text))
        for keyword in COMBATIVE_KEYWORDS:
            combative += len(re.findall(_pattern(keyword), text))

    total = concessions + combative
    if total == 0:
        return 0.5

    score = concessions / total
    return max(0.0, min(1.0, round(score, 4)))
