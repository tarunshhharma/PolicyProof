"""A conservative, sentence-level grounding checker for short English policies."""

import argparse
import json
import re
from pathlib import Path

# Only split conjunctions when the next clause looks like a full statement.
BOUNDARY = re.compile(r"(?<=[.!?])\s+|[;\n]+")
CONDITION = re.compile(r"\b(if|unless|when|provided|only|except|within)\b", re.I)
CONJUNCTION = re.compile(
    r",?\s+(?:and|but)\s+"
    r"(?=[\w' -]+?\b(?:is|are|can|must|will|may|takes?|costs?|ships?)\b)",
    re.I,
)


def claims(text):
    for sentence in BOUNDARY.split(text):
        parts = [sentence] if CONDITION.search(sentence) else CONJUNCTION.split(sentence)
        for part in parts:
            if part.strip().strip(" .!?"):
                yield part.strip()


def normalize(text):
    text = text.casefold().rstrip(".!?").replace("\u2019", "'")
    for short, full in {"isn't": "is not", "aren't": "are not",
                        "can't": "cannot", "can not": "cannot"}.items():
        text = re.sub(rf"\b{short}\b", full, text)
    text = re.sub(r"\b(business|working) days\b", "business days", text)
    return " ".join(text.split())


def opposite(text):
    # Flip one simple predicate only. Avoid interpreting multiple negatives.
    pairs = {"is": "is not", "are": "are not", "can": "cannot"}
    flips = {**pairs, **{v: k for k, v in pairs.items()}}
    matches = list(re.finditer(r"\b(is not|are not|cannot|is|are|can)\b", text))
    if len(matches) == 1:
        m = matches[0]
        return text[:m.start()] + flips[m.group()] + text[m.end():]


def check(reference, answer, required=()):
    """Return ordered claim verdicts and any requested policy facts missing."""
    policy = {normalize(line): line for line in claims(reference)}
    results = []
    covered = set()
    for claim in claims(answer):
        key = normalize(claim)
        match = policy.get(key)
        conflict = policy.get(opposite(key))
        if match and conflict:
            verdict = "ambiguous"
        elif match:
            verdict = "supported"
            covered.add(key)
        elif conflict:
            verdict = "contradicted"
        else:
            verdict = "unsupported"
        results.append({"claim": claim, "verdict": verdict,
                        "evidence": [s for s in (match, conflict) if s]})

    missing = []
    for fact in required:
        key = normalize(fact)
        if key not in policy:
            raise ValueError(f"Required fact absent from reference: {fact}")
        if key not in covered:
            missing.append(policy[key])
    return {"claims": results, "missing": missing}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", nargs="?", help="Policy text")
    parser.add_argument("answer", nargs="?", help="Customer-facing answer")
    parser.add_argument("--require", action="append", default=[], help="Required policy clause")
    args = parser.parse_args()
    if args.reference is None and args.answer is None and not args.require:
        demo = json.loads(Path(__file__).with_name("examples.json").read_text(encoding="utf8"))
        output = {case["name"]: check(demo["reference"], case["answer"])
                  for case in demo["cases"]}
    elif args.reference is None or args.answer is None:
        parser.error("Provide both reference and answer")
    else:
        try:
            output = check(args.reference, args.answer, args.require)
        except ValueError as error:
            parser.error(str(error))
    print(json.dumps(output, indent=2))
