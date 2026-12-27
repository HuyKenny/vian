from __future__ import annotations
import unittest
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1] / "scripts"))
import taxonomy as X

class FlooringTaxonomyTest(unittest.TestCase):
    def assert_cat(self, title, path, expected, clean=None):
        rec = {"t": title, "cat": path}
        self.assertEqual(X.classify(rec), expected, title)
        self.assertEqual(X.decide(rec, X.title_class(rec), clean)[0], expected, title)

    def test_live_standalone_underlay(self):
        self.assert_cat("Podložka pro vinylové podlahy Secura LVT 1,5 mm 6,25m2",
                        "Podlahy > Vinylové podlahy", "podlahove-listy", "vinylove-podlahy")

    def test_vendor_model_title_and_specific_leaf(self):
        self.assert_cat("Arbiton Secura Vinyl Click 3in1 1,5 mm",
                        "Soklové lišty a podložky > Podložky pod vinylové podlahy", "podlahove-listy")
        self.assert_cat("Arbiton Secura Vinyl Click 3in1",
                        "Vinylové podlahy > Podložky", "podlahove-listy", "vinylove-podlahy")
        self.assert_cat("Arbiton Secura 3in1",
                        "Vinylové podlahy > Podložky pro LVT", "podlahove-listy")

    def test_underlays_and_profiles(self):
        for title in ("Podložka pod vinylovou podlahu", "Podložka pro klikací vinyl",
                      "Lišta pro lepené vinylové podlahy", "Lišta z vinylu", "Přechodový profil pro LVT",
                      "Vinylová podlahová lišta", "Vinylové podlahové podložky"):
            self.assert_cat(title, "Vinylové podlahy", "podlahove-listy", "vinylove-podlahy")

    def test_actual_floor_model_and_types(self):
        self.assert_cat("Afirmax Legnar Herringbone Arvada 41535",
                        "Vinylové podlahy > Vinylové podlahy click", "vinylove-podlahy", "vinylove-podlahy")
        for title in ("Vinylová podlaha Naturel Project Oak Autumn 2 mm VIXPEG715",
                      "Vinylová podlaha Naturel Project Oak Autumn s integrovanou podložkou",
                      "Vinylová podlaha s podložkou 5,5 mm",
                      "Vinylová podlaha DBK 55, lepená 2,50/0,55mm",
                      "Experto Click SPC 50 Dub 88065L-008"):
            self.assert_cat(title, "Podlahy > Vinylové podlahy", "vinylove-podlahy",
                            "vinylove-podlahy")
        self.assert_cat("Vinylová podlaha s integrovanou podložkou",
                        "Vinylové podlahy > Podložky pod vinylové podlahy", "vinylove-podlahy",
                        "podlahove-listy")

    def test_no_route_changes(self):
        for slug in ("vinylove-podlahy", "podlahove-listy", "laminatove-podlahy", "pvc-a-linoleum"):
            self.assertIn(slug, X.CATS)

if __name__ == "__main__":
    unittest.main()
