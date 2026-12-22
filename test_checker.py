import json
import unittest
from pathlib import Path

from checker import check


def verdict(policy, answer):
    return check(policy, answer)["claims"][0]["verdict"]


class CheckerTests(unittest.TestCase):
    def test_examples(self):
        data = json.loads(Path(__file__).with_name("examples.json").read_text(encoding="utf8"))
        for case in data["cases"]:
            with self.subTest(case=case["name"]):
                rows = check(data["reference"], case["answer"])["claims"]
                self.assertEqual([row["verdict"] for row in rows], case["expected"])

    def test_changed_number_or_dropped_condition(self):
        policy = "Returns are free within 14 days."
        for answer in ["Returns are free within 41 days.", "Returns are free."]:
            self.assertEqual(verdict(policy, answer), "unsupported")

    def test_negation_keeps_original_evidence(self):
        self.assertEqual(verdict("Shipping is free.", "Shipping isn\u2019t free."), "contradicted")
        result = check("Shipping isn't free.", "Shipping is free.")
        self.assertEqual(result["claims"][0], {
            "claim": "Shipping is free.", "verdict": "contradicted",
            "evidence": ["Shipping isn't free."]})

    def test_conflicting_sources(self):
        policy = "Shipping is free. Shipping is not free."
        self.assertEqual(verdict(policy, "Shipping is free."), "ambiguous")

    def test_required_facts_are_explicit(self):
        policy = "Keep your receipt. Returns are free."
        result = check(policy, "Returns are free.", ["Keep your receipt.", "Returns are free."])
        self.assertEqual(result["missing"], ["Keep your receipt."])
        with self.assertRaises(ValueError):
            check(policy, "", ["Call support."])

    def test_empty_inputs(self):
        self.assertEqual(check("Policy.", "")["claims"], [])
        self.assertEqual(verdict("", "Free delivery."), "unsupported")

    def test_shared_condition_stays_attached(self):
        policy = "If approved, returns are free and shipping is free."
        self.assertEqual(verdict(policy, "Shipping is free."), "unsupported")
