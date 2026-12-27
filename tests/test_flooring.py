"""Regression tests for the conservative flooring unit-price parser."""
import unittest
from scripts.flooring import extract_price_basis, normalized_offer


class FlooringPriceTest(unittest.TestCase):
    def assert_price(self, price, expected_basis, expected_m2, expected_pack=None, **source):
        metadata = extract_price_basis(price, **source)
        self.assertEqual(metadata["price_basis"], expected_basis)
        self.assertEqual(metadata["price_m2"], expected_m2)
        self.assertEqual(metadata["pack_m2"], expected_pack)

    def test_exact_afirmax_offer_shapes(self):
        # Merchant-visible snapshots: 695/m2 (pack 1.402) vs 1,218/pack.
        desc = "Cena za m²: 695 Kč. Cena za balení: 974 Kč. Balení obsahuje 1,402 m²."
        self.assert_price(695, "m2", 695.0, 1.402, description=desc)
        self.assert_price(1218, "pack", 868.76, 1.402,
                          description="869 Kč/m², 1 218 Kč za balení (1,402 m² / balení)")
        # Rounding of a merchant's display per-area amount does not change arithmetic.
        self.assert_price(869, "m2", 869.0, 1.402,
                          description="869 Kč/m², 1 218 Kč za balení (1,402 m² / balení)")

    def test_carton_price_explicit_only(self):
        self.assertEqual(extract_price_basis(695, description="695 Kč/m², 974 Kč/balení. 1,402 m²/balení")["carton_price_czk"], 974.0)
        self.assertEqual(extract_price_basis(1218, description="1 218 Kč/balení; 1,402 m²/balení")["carton_price_czk"], 1218.0)
        self.assertIsNone(extract_price_basis(695, description="695 Kč/m²; 1,402 m²/balení")["carton_price_czk"])
        self.assertIsNone(extract_price_basis(695, description="695 Kč/m²; 1,218 Kč/balení; 1,402 m²/balení")["carton_price_czk"])

    def test_exact_siko_and_variant_pack(self):
        self.assert_price(1426.23, "pack", 299.0, 4.77,
                          description="1 426,23 Kč za balení; m2: 299 Kč/m². Obsah balení 4,77 m²")
        self.assert_price(1426.23, "pack", 411.02, 3.47,
                          fields={"price_unit": "balení"}, params={"m2 v balení": "3,47"})

    def test_unitless_or_size_only(self):
        self.assert_price(695, "unknown", None, title="Vinylová podlaha 4,5 x 180 x 1220 mm")
        self.assert_price(695, "unknown", None, 1.402, description="Balení obsahuje 1,402 m²")
        self.assert_price(695, "unknown", None, description="695 Kč; s integrovanou podložkou")

    def test_unknown_pack_size_and_conflicting_coverage(self):
        self.assert_price(1218, "pack", None, description="1 218 Kč/balení")
        self.assert_price(1218, "pack", None,
                          description="1 218 Kč/balení; 1,402 m²/balení; obsah balení 4,77 m²")

    def test_mixed_and_stale_price(self):
        self.assert_price(695, "unknown", None, description="695 Kč/m² a 695 Kč za balení")
        self.assert_price(699, "unknown", None, description="695 Kč/m²")
        self.assert_price(695.49, "unknown", None, description="695 Kč/m²")
        self.assert_price(695, "unknown", None, fields={"price_unit": "balení"}, description="695 Kč/m²")
        self.assert_price(695, "unknown", None, fields={"price_unit": "ks"}, description="695 Kč/m²")

    def test_google_structured_measure(self):
        self.assert_price(1426.23, "pack", 299.0, 4.77,
                          fields={"unit_pricing_measure": "4.77 sqm", "unit_pricing_base_measure": "1 sqm"})
        self.assert_price(299, "m2", 299.0,
                          fields={"unit_pricing_measure": "1 m2", "unit_pricing_base_measure": "1 m2"})
        self.assert_price(695, "unknown", None, fields={"unit_pricing_measure": "5 kg"})

    def test_price_field_and_params(self):
        self.assert_price(299, "m2", 299.0, fields={"PRICE_VAT": "299 Kč/m²"})
        self.assert_price(1200, "pack", 250.0, 4.8,
                          fields={"price_unit": "balení"}, params=[("m2 v balení", "4,8")])

    def test_metadata_refresh_unknown_does_not_fall_back(self):
        stale = {"p": 695, "d": "695 Kč/m²", "price_basis": "unknown", "pack_m2": None, "price_m2": None}
        self.assertEqual(normalized_offer(stale)["price_m2"], None)
        self.assertEqual(normalized_offer({"p": 695, "d": "695 Kč/m²"})["price_m2"], 695.0)

    def test_invalid_nonfinite(self):
        for price in (None, float("nan"), -1, "inf", "x", 0):
            with self.subTest(price=price):
                self.assert_price(price, "unknown", None)

if __name__ == "__main__":
    unittest.main()
