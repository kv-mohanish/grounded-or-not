import unittest
import json
from pathlib import Path
import subprocess
import sys

from grounded import check


EXAMPLES = Path(__file__).resolve().parent / "examples"


class GroundedExamplesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reference = (EXAMPLES / "policy.txt").read_text(encoding="utf-8")

    def assert_example(self, filename, expected_verdicts, expected_overall):
        answer = (EXAMPLES / filename).read_text(encoding="utf-8")
        claims, overall = check(self.reference, answer)
        self.assertEqual([claim["verdict"] for claim in claims], expected_verdicts)
        self.assertEqual(overall, expected_overall)

    def test_supported(self):
        self.assert_example("supported.txt", ["supported"] * 5, "supported")

    def test_unsupported(self):
        self.assert_example("unsupported.txt", ["unsupported"] * 2, "unsupported")

    def test_mixed(self):
        self.assert_example("mixed.txt", ["contradicted", "supported", "supported"], "mixed")

    def test_contradicts(self):
        self.assert_example("contradicts.txt", ["contradicted"], "contradicted")

    def test_offtopic(self):
        self.assert_example("offtopic.txt", ["unsupported"], "unsupported")

    def test_defective_item_shipping_charge(self):
        claims, overall = check(self.reference, "Customers pay for return shipping on defective items.")
        self.assertEqual((claims[0]["verdict"], overall), ("contradicted", "contradicted"))

    def test_omitted_shipping_restriction(self):
        claims, overall = check(self.reference, "Return shipping is free.")
        self.assertEqual((claims[0]["verdict"], overall), ("partial", "partial"))

    def test_non_returnable_paraphrase(self):
        claims, overall = check(self.reference, "Final sale items are non-returnable.")
        self.assertEqual((claims[0]["verdict"], overall), ("supported", "supported"))

    def test_claim_with_subset_of_reference_numbers(self):
        reference = "Orders over 50 dollars ship free within 3 days."
        claims, overall = check(reference, "Orders ship within 3 days.")
        self.assertEqual((claims[0]["verdict"], overall), ("supported", "supported"))

    def test_free_shipping_overgeneralization(self):
        claims, overall = check(self.reference, "Return shipping is free for all returns.")
        self.assertEqual(overall, "partial")
        self.assertEqual(len(claims), 1)
        claim = claims[0]
        self.assertEqual(claim["verdict"], "partial")
        self.assertGreaterEqual(claim["score"], 0.75)
        self.assertEqual(claim["evidence"], "Return shipping is free only for defective items.")
        self.assertIn("(all)", claim["reason"])

    def test_missing_flag(self):
        result = subprocess.run(
            [sys.executable, str(EXAMPLES.parent / "grounded.py"),
             str(EXAMPLES / "policy.txt"), str(EXAMPLES / "contradicts.txt"),
             "--missing", "--json"],
            check=True,
            capture_output=True,
            text=True,
        )
        self.assertEqual(json.loads(result.stdout)["possibly_missing"], [
            "You can return eligible items within 30 days of delivery.",
            "Refunds are issued within 5 business days after we receive the returned item.",
            "Return shipping is free only for defective items.",
        ])

    def test_number_without_evidence(self):
        claims, overall = check("Eligible orders receive free shipping.", "Eligible orders receive free shipping for 99 days.")
        self.assertNotEqual(overall, "supported")

    def test_repeated_words_do_not_inflate_support(self):
        claims, overall = check("The order ships free.", "Order order order order order ships free to Mars.")
        self.assertLess(claims[0]["score"], 0.8)

    def test_empty_reference(self):
        self.assertEqual(check("", "Orders ship free.")[1], "unsupported")
