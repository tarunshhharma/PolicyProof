import json
import subprocess
import sys
import unittest

from evaluation import cases, challenges
from grounded import check


def verdict(policy, answer):
    return check(policy, answer)["claims"][0]["verdict"]


class CheckerTests(unittest.TestCase):
    def test_compound_subject_is_one_required_fact(self):
        for fact in ("Card and UPI refunds take 3-5 business days.",
                     "Innerwear, socks, and perfumes are non-returnable."):
            with self.subTest(fact=fact):
                result = check(fact, fact, required=[fact])
                self.assertEqual(result["claims"], [
                    {"claim": fact, "verdict": "supported", "evidence": [fact]}])
                self.assertEqual(result["missing"], [])
                self.assertEqual(check(fact, "", required=[fact])["missing"], [fact])

    def test_compound_subjects_inside_separate_clauses(self):
        first = "Card and UPI refunds take 3-5 business days"
        second = "socks and perfumes are non-returnable."
        rows = check(first + ". " + second, first + ", but " + second)["claims"]
        self.assertEqual([r["claim"] for r in rows], [first, second])
        self.assertEqual([r["verdict"] for r in rows], ["supported", "supported"])

    def test_negative_policy_adjectives(self):
        for adjective in ("refundable", "returnable", "exchangeable"):
            for prefix in ("non-", "non ", "non"):
                with self.subTest(adjective=adjective, prefix=prefix):
                    policy = f"Items are {prefix}{adjective}."
                    positive = f"Items are {adjective}."
                    self.assertEqual(verdict(policy, positive), "contradicted")
                    self.assertEqual(verdict(positive, policy), "contradicted")
                    self.assertEqual(verdict(policy, f"Items are not {adjective}."), "supported")

    def test_examples(self):
        for policy, case in cases():
            if case.get("adversarial"):
                continue  # Measured by --eval, not required to pass this smoke test.
            with self.subTest(case=case["name"]):
                rows = check(policy, case["answer"])["claims"]
                self.assertEqual([row["verdict"] for row in rows], case["expected"])

    def test_changed_number_or_dropped_condition(self):
        policy = "Returns are free within 14 days."
        self.assertEqual(verdict(policy, "Returns are free within 41 days."), "contradicted")
        self.assertEqual(verdict(policy, "Returns are free."), "unsupported")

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
        self.assertEqual(verdict("For members, exchanges are free and pickup is free.",
                                 "Pickup is free."), "unsupported")
        policy = "If approved, returns are free and shipping is free."
        self.assertEqual(verdict(policy, "Shipping is free."), "unsupported")

    def test_exact_units(self):
        for a, b in [("one week", "7 days"), ("two weeks", "14 days"),
                     ("thirty days", "30 days"), ("twenty-one days", "3 weeks"),
                     ("5\u20137 business days", "five to seven working days")]:
            with self.subTest(duration=a):
                self.assertEqual(verdict("Wait " + a, "Wait " + b), "supported")

    def test_avoid_overclaiming(self):
        policy = "Refunds take 5-7 business days."
        for answer in ["Refunds take 5-7 days.", "Refunds take 6-8 business days.",
                       "Refunds take 6 business days.", "Refunds cost $10."]:
            self.assertEqual(verdict(policy, answer), "unsupported")

    def test_money_and_percentages(self):
        for a, b in [("Shipping is free.", "Shipping costs $5."),
                     ("Shipping has a \u00a35 fee.", "Shipping is free."),
                     ("Shipping has a fee of $3.", "Shipping is free."),
                     ("Pro costs $19.99.", "Pro costs $19.09."),
                     ("Save ten percent.", "Save 11%.")]:
            with self.subTest(policy=a):
                self.assertEqual(verdict(a, b), "contradicted")
                self.assertEqual(verdict(b, a), "contradicted")
        self.assertEqual(verdict("Save 15%.", "Save fifteen percent."), "supported")
        self.assertEqual(verdict("Shipping costs $0.", "Shipping is free."), "supported")

    def test_pdf_wraps_and_bullets(self):
        policy = "- Refunds take\r\n5-7 business\r\ndays\r\n- Shipping is free"
        rows = check(policy, "Refunds take 5-7 business days. Shipping is free.")["claims"]
        self.assertEqual([r["verdict"] for r in rows], ["supported", "supported"])

    def test_required_equivalent_or_contradicted(self):
        policy = "Wait one week. Shipping is free."
        result = check(policy, "Wait 7 days. Shipping costs $8.",
                       ["Wait one week.", "Shipping is free."])
        self.assertEqual(result["missing"], ["Shipping is free."])

    def test_tiers_do_not_conflict_with_each_other(self):
        policy = "Tier 1 refunds take 3 days. Tier 2 refunds take 7 days."
        rows = check(policy, policy)["claims"]
        self.assertEqual([r["verdict"] for r in rows], ["supported", "supported"])
        rows = check(policy, "Tier 1 refunds take 7 days. Tier 2 refunds take 3 days.")["claims"]
        self.assertEqual([r["evidence"] for r in rows],
                         [["Tier 1 refunds take 3 days."], ["Tier 2 refunds take 7 days."]])
        self.assertEqual(verdict(policy, "Tier 3 refunds take 7 days."), "unsupported")

    def test_shipping_threshold_is_scope(self):
        self.assertEqual(verdict("Orders over $50 ship for $5.",
                                 "Orders over $100 ship for $2."), "unsupported")

    def test_shared_subject_keeps_evidence_separate(self):
        policy = "Shipping costs $5. Shipping takes 3 days."
        rows = check(policy, "Shipping costs $5 and takes 7 days.")["claims"]
        self.assertEqual([r["verdict"] for r in rows], ["supported", "contradicted"])
        self.assertEqual(rows[1]["evidence"], ["Shipping takes 3 days."])
        self.assertEqual(verdict("If approved, shipping costs $5 and takes 3 days.",
                                 "Shipping takes 3 days."), "unsupported")

    def test_structural_challenges(self):
        for policy, case in challenges():
            if case["name"] in {"swapped timeframes", "shared subject", "pasted bullets"}:
                with self.subTest(case=case["name"]):
                    rows = check(policy, case["answer"])["claims"]
                    self.assertEqual([r["verdict"] for r in rows], case["expected"])
                    self.assertTrue(all(len(r["evidence"]) == 1 for r in rows))

    def test_custom_cli_matches_function(self):
        ref = "Shipping costs $6. Keep your receipt."
        answer = "Shipping is free."
        required = "Keep your receipt."
        output = subprocess.check_output(
            [sys.executable, "-m", "grounded", "--ref", ref, "--answer", answer,
             "--require", required], text=True)
        self.assertEqual(json.loads(output), check(ref, answer, [required]))

    def test_incomplete_cli_input(self):
        run = subprocess.run([sys.executable, "-m", "grounded", "--ref", "Policy."],
                             capture_output=True, text=True)
        self.assertEqual(run.returncode, 2)
        self.assertIn("--answer", run.stderr)
