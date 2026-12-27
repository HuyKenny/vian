"""Regression tests for the rendered estimator and CSP compatibility."""
import sys
import unittest
from pathlib import Path
from html.parser import HTMLParser

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import flooring_calculator as FC


class CalculatorRenderer(unittest.TestCase):
    def test_generic_is_area_only_and_has_no_js_fallback(self):
        markup = FC.render()
        self.assertNotIn("data-coverage=", markup)
        self.assertNotIn("data-carton-price=", markup)
        self.assertIn("<form hidden>", markup)
        self.assertIn("<noscript>", markup)
        self.assertIn("20 m²", markup)
        HTMLParser().feed(markup)

    def test_same_offer_metadata_opt_in(self):
        self.assertIn('data-coverage="4.77"', FC.render("4.77", "1426.23"))
        self.assertIn('data-carton-price="1426.23"', FC.render("4.77", "1426.23"))
        self.assertNotIn("data-carton-price=", FC.render("4.77"))
        self.assertNotIn("data-carton-price=", FC.render(None, "695"))
        self.assertNotIn("data-coverage=", FC.render("4.77123", "700"))
        self.assertNotIn("data-carton-price=", FC.render("NaN", "700"))
        self.assertNotIn("data-carton-price=", FC.render("4.77", "<script>"))

    def test_identical_inline_script_for_csp(self):
        self.assertTrue(FC.render().endswith("<script>" + FC.SCRIPT + "</script>"))
        self.assertTrue(FC.render("4.77").endswith("<script>" + FC.SCRIPT + "</script>"))


if __name__ == "__main__":
    unittest.main()
