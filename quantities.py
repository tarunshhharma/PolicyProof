"""Canonical quantities for comparison inside otherwise identical clauses."""

import re
from decimal import Decimal

SMALL = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
TENS = "twenty thirty forty fifty sixty seventy eighty ninety".split()
WORDS = {word: i for i, word in enumerate(SMALL)}
WORDS.update({word: i * 10 for i, word in enumerate(TENS, 2)})
WRITTEN = re.compile(
    rf"\b(?:{'|'.join(TENS)})[ -](?:{'|'.join(SMALL[1:10])})\b"
    rf"|\b(?:{'|'.join(WORDS)})\b"
)
NUM = r"\d+(?:\.\d+)?"
SPAN = rf"{NUM}(?:-{NUM})?"


VALUE = re.compile(
    rf"(?<=[$\u20ac\u00a3]){SPAN}|\b{SPAN}(?=%| (?:business )?"
    r"(?:days|hours?|minutes?|months?|years?|users?|seats?|items?)\b)"
)


def written_number(match):
    return str(sum(WORDS[w] for w in re.split("[ -]", match.group())))


def number(value):
    return format(Decimal(value).normalize(), "f")


def duration(match):
    span, unit = match.groups()
    scale = 7 if unit.startswith("week") else 1
    days = "-".join(number(Decimal(n) * scale) for n in span.split("-"))
    return days + (" business days" if "business" in unit else " days")


def normalize(text):
    text = " ".join(text.casefold().rstrip(".!?").replace("\u2019", "'").split())
    for short, full in {"isn't": "is not", "aren't": "are not", "can't": "cannot",
                        "can not": "cannot", "won't": "will not"}.items():
        text = re.sub(rf"\b{short}\b", full, text)
    text = re.sub(r"\bnon[ -]?(refundable|returnable|exchangeable)\b", r"not \1", text)
    text = WRITTEN.sub(written_number, text)
    text = re.sub(r"(?<=\d),(?=\d{3}\b)", "", text)
    text = re.sub(r"(?<=\d)\s*(?:[-\u2013\u2014]|\bto\b)\s*(?=\d)", "-", text)
    text = re.sub(r"\bworking days?\b", "business days", text)
    text = re.sub(rf"\b({SPAN})[ -](business days?|days?|weeks?)\b", duration, text)
    text = re.sub(rf"\b({NUM})\s*(?:percent\b|%)", r"\1%", text)
    text = re.sub(rf"\b({NUM}) (?:dollars?|usd)\b", r"$\1", text)
    text = re.sub(r"(?:\busd|[$\u20ac\u00a3])\s*(?=\d)",
                  lambda m: m[0].strip().replace("usd", "$"), text)
    text = re.sub(NUM, lambda m: number(m[0]), text)
    # Give a free service and a priced service the same predicate.
    text = re.sub(rf" has a ([$\u20ac\u00a3]{NUM}) fee$", r" costs \1", text)
    text = re.sub(r" (?:is free|is free of charge|costs nothing)$", " costs $0", text)
    return re.sub(r" (?:has a fee of|is) (?=[$\u20ac\u00a3]\d)", " costs ", text)


def numeric_conflict(a, b):
    """Only flag disjoint values in the same textual context."""
    # A free service conflicts with a positive fee in any recognized currency.
    if a.endswith(" costs $0") or b.endswith(" costs $0"):
        a, b = (re.sub(r"[\u20ac\u00a3]", "$", t) for t in (a, b))
    # Compare measured values only. Tier IDs and other context stay literal.
    # With several values, an earlier price may be an eligibility threshold.
    if VALUE.findall(a)[:-1] != VALUE.findall(b)[:-1]:
        return False
    if VALUE.sub("#", a) != VALUE.sub("#", b):
        return False
    for left, right in zip(VALUE.findall(a), VALUE.findall(b)):
        x = list(map(Decimal, left.split("-")))
        y = list(map(Decimal, right.split("-")))
        if x[-1] < y[0] or y[-1] < x[0]:
            return True
    return False
