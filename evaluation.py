"""Offline examples and claim-level scoring. Labels never enter the checker."""

import json
from pathlib import Path


def cases():
    data = json.loads(Path(__file__).with_name("examples.json").read_text(encoding="utf8"))
    for case in data["cases"]:
        yield data["policies"][case["domain"]], case


def demo(check):
    for reference, case in list(cases())[:5]:
        print(f"\n{case['name'].upper()} ({case['domain']})")
        for row in check(reference, case["answer"])["claims"]:
            print(f"  {row['verdict']:13} {row['claim']}")
            for evidence in row["evidence"]:
                print(f"    Policy: {evidence}")


def ratio(n, d):
    return f"{n}/{d} ({n/d:.1%})" if d else "undefined"


def challenges():
    path = Path(__file__).with_name("adversarial.json")
    for case in json.loads(path.read_text(encoding="utf8")):
        yield case["reference"], case


def evaluate(check):
    print("Original evaluation (* adversarial)")
    score(check, cases())
    print("\nFive additional challenges")
    score(check, challenges())


def score(check, examples):
    correct = total = hits = claims = predicted = gold = tp = 0
    for reference, case in examples:
        expected = case["expected"]
        actual = [row["verdict"] for row in check(reference, case["answer"])["claims"]]
        total += 1
        claims += len(expected)
        correct += actual == expected
        tag = "*" if case.get("adversarial") else " "
        status = "PASS" if actual == expected else "MISS"
        print(f"{status} {tag}{case['name']:17} {', '.join(actual)}", end="")
        print("" if actual == expected else f" (expected {', '.join(expected)})")
        # Don't credit misaligned claims when the splitter changes the count.
        predicted += actual.count("supported")
        gold += expected.count("supported")
        if len(actual) == len(expected):
            for label, guess in zip(expected, actual):
                hits += label == guess
                tp += label == guess == "supported"
    print("Exact cases:       ", ratio(correct, total))
    print("Correct gold claims:", ratio(hits, claims))
    print("Support precision: ", ratio(tp, predicted))
    print("Support recall:    ", ratio(tp, gold))
