"""Check short English support answers against a policy, offline."""

import argparse
import json
import re

from quantities import normalize, numeric_conflict

BOUNDARY = re.compile(r"(?<=[.!?])\s+|;|\n\s*\n|\n(?=\s*[-*\u2022][ \t]+)")
CONDITION = re.compile(r"^for\b|\b(if|unless|when|provided|only|except|within)\b", re.I)
CONJUNCTION = re.compile(r",?\s+(?:and|but)\s+", re.I)
VERB = re.compile(r"\b(?:is|are|can|must|will|may|takes?|costs?|ships?|includes?)\b", re.I)
STOP = set("a an the it is are can cannot will may must and but not to for by with at of on in your you our also take takes costs includes days business".split())


# Expand a shared subject only for simple predicates, never across a condition.
SHARED = re.compile(
    r"(?P<subject>[\w -]+?) (?P<first>(?:costs|takes|includes|is) .+?),? "
    r"(?:and|but) (?P<second>(?:costs|takes|includes|is) .+)", re.I
)


def unwrap(text):
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    # Join words split at line ends without swallowing a following bullet.
    text = re.sub(r"(?<=[A-Za-z])[-\u00ad][ \t]*\n[ \t]*(?=[a-z])", "", text)
    return text.replace("\u00ad", "")


def split_clauses(sentence):
    # Keep noun lists intact. Check only the unsplit remainder on each pass.
    start = 0
    for join in CONJUNCTION.finditer(sentence):
        left = sentence[start:join.start()]
        right = sentence[join.end():]
        if VERB.search(left) and VERB.search(right):
            yield left
            start = join.end()
    yield sentence[start:]


def claims(text):
    # Single line breaks inside a paragraph are likely PDF wraps.
    for part in BOUNDARY.split(unwrap(text)):
        sentence = " ".join(part.split()).lstrip("-*\u2022 ")
        parts = [sentence]
        if not CONDITION.search(sentence):
            joins = CONJUNCTION.findall(sentence)
            shared = SHARED.fullmatch(sentence) if len(joins) == 1 else None
            if shared:
                subject, first, second = shared.groups()
                parts = [subject + " " + first, subject + " " + second]
            else:
                parts = split_clauses(sentence)
        for claim in parts:
            if claim.strip(" .!?"):
                yield claim.strip()


def terms(text):
    return set(re.findall(r"[a-z]+", text)) - STOP


def opposite(key):
    key = re.sub(r" costs \$0$", " is free", key)
    pairs = {"is": "is not", "are": "are not", "can": "cannot", "will": "will not"}
    flips = {**pairs, **{v: k for k, v in pairs.items()}}
    matches = list(re.finditer(r"\b(is not|are not|will not|cannot|is|are|can|will)\b", key))
    if len(matches) == 1:
        m = matches[0]
        return normalize(key[:m.start()] + flips[m.group()] + key[m.end():])


def classify(key, policy, vocabulary, followup):
    match = policy.get(key)
    flipped = opposite(key)
    conflicts = [line for fact, line in policy.items()
                 if fact == flipped or numeric_conflict(key, fact)]
    if match:
        return ("ambiguous" if conflicts else "supported"), [match] + conflicts
    if conflicts:
        return "contradicted", conflicts
    topic = terms(key)
    if vocabulary and not followup and topic and topic.isdisjoint(vocabulary):
        return "off_topic", []
    return "unsupported", []


def check(reference, answer, required=()):
    """Check each claim and report missing user-selected policy clauses."""
    policy = {normalize(line): line for line in claims(reference)}
    vocabulary = terms(" ".join(policy))
    results, covered = [], set()
    for claim in claims(answer):
        key = normalize(claim)
        followup = bool(re.match(r"(it|they|this|that|these|those)\b", key))
        verdict, evidence = classify(key, policy, vocabulary, followup)
        if verdict == "supported":
            covered.add(key)
        results.append({"claim": claim, "verdict": verdict, "evidence": evidence})

    missing = []
    for fact in required:
        key = normalize(fact)
        if key not in policy:
            raise ValueError(f"Required fact absent from reference: {fact}")
        if key not in covered:
            missing.append(policy[key])
    return {"claims": results, "missing": missing}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--demo", action="store_true", help="Show five worked examples")
    modes.add_argument("--eval", action="store_true", help="Score the labeled cases")
    parser.add_argument("--ref", help="Reference policy text")
    parser.add_argument("--answer", help="Customer-facing answer text")
    parser.add_argument("texts", nargs="*", help="Alternatively, supply policy and answer in order")
    parser.add_argument("--require", action="append", default=[], help="Required policy clause")
    args = parser.parse_args()
    if args.texts:
        if len(args.texts) != 2 or args.ref is not None or args.answer is not None:
            parser.error("Supply two positional texts or use --ref and --answer together")
        args.ref, args.answer = args.texts
    if args.ref is None and args.answer is None and not args.require:
        from evaluation import demo, evaluate
        (evaluate if args.eval else demo)(check)
    elif args.demo or args.eval or args.ref is None or args.answer is None:
        parser.error("Use --demo or --eval alone, or provide both --ref and --answer")
    else:
        try:
            print(json.dumps(check(args.ref, args.answer, args.require), indent=2))
        except ValueError as error:
            parser.error(str(error))


if __name__ == "__main__":
    main()
