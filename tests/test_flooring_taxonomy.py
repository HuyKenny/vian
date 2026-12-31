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

    def test_vinyl_adhesive_kit_is_not_flooring(self):
        for size in (50, 125):
            title = f"Set pro lepení vinylových dílců Schonox iFLOOR 50 / 125 m² {size} m²"
            path = "Vinylové podlahy > Lepený vinyl"
            self.assertTrue(X.flooring_adhesive_kit(title, path))
            self.assert_cat(title, path, "podlahove-listy", "vinylove-podlahy")
            # A merchant's generic accessory path can contain "podložky";
            # the explicit kit title must still be identifiable.
            self.assertTrue(X.flooring_adhesive_kit(title, "Podložky a lepidla"))

    def test_adhesive_kit_leaf_and_real_glued_floor(self):
        title = "SCHÖNOX iFLOOR 125 m²"
        path = "Vinylové podlahy > Lepidla pro vinylové podlahy"
        self.assertTrue(X.flooring_adhesive_kit(title, path))
        self.assert_cat(title, path, "podlahove-listy", "vinylove-podlahy")
        self.assertFalse(X.flooring_adhesive_kit(title, "Vinylové podlahy"))
        for title in (
            "Vinylová podlaha DBK 55, lepená 2,50/0,55mm, K9020-7",
            "Vinylová podlaha Naturel Project Oak Autumn s integrovanou podložkou",
            "Vinylová podlaha lepená s lepidlem Schonox iFLOOR",
        ):
            self.assertFalse(X.flooring_adhesive_kit(title, path), title)
            self.assert_cat(title, path, "vinylove-podlahy", "podlahove-listy")
        # No global acceptance of unrelated installation products.
        self.assertFalse(X.flooring_adhesive_kit("Set na lepení obkladů"))
        self.assertFalse(X.flooring_adhesive_kit("Sada vinylových dílců"))

    def test_catalogue_reclassifies_without_renaming_kits(self):
        import gzip
        import json
        import os
        import tempfile
        from unittest.mock import patch
        os.environ.setdefault("GITHUB_ACTIONS", "1")
        import catalog as C
        import floor_display as D
        import landings as L

        def row(title, oid, price, desc, brand):
            return dict(
                id=oid, t=title, p=price, was=0, d=desc, ean="",
                cat="Vinylové podlahy > Lepený vinyl", b=brand, g="", mpn="",
                img="", imgs=[], url="https://example.invalid/" + oid,
                go="https://example.invalid/" + oid, col="")
        # The two observed variants; synthetic feed with source IDs and
        # snapshot amounts retained unchanged. These are not live quotes.
        rows = [
            row(f"Set pro lepení vinylových dílců Schonox iFLOOR 50 / 125 m² {size} m²",
                oid, price, "Penetrace, lepidlo a váleček. Vydatnost pro aplikaci.", "Schonox")
            for size, oid, price in ((50, "26489", 4106), (125, "26490", 7657))
        ]
        rows.extend((
            row("Vinylová podlaha DBK 55, lepená 2,50/0,55mm, K9020-7", "floor", 639,
                "639 Kč/m², obsah balení 3,47 m²", "B-Line"),
            row("Vinylová podlaha Naturel Project Oak Autumn s integrovanou podložkou",
                "integrated", 299, "Skutečná vinylová podlaha s podložkou", "Naturel"),
        ))
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            raw = root / "raw"
            raw.mkdir()
            with gzip.open(raw / "ipodlahy.jsonl.gz", "wt", encoding="utf-8") as f:
                for r in rows:
                    f.write(json.dumps(r, ensure_ascii=False) + "\n")
            with patch.object(C, "RAW", raw), patch.object(C, "WEEKLY", root / "weekly"), \
                    patch.object(C, "STATE", root / "state"):
                with patch.object(X, "flooring_adhesive_kit", return_value=False):
                    old_offers, _ = C.load_offers([{"id":"ipodlahy"}])
                offers, _ = C.load_offers([{"id":"ipodlahy"}])
            old_products = C.cluster(old_offers, {"ipodlahy":0})
            C.assign_slugs(old_products, {})
            products = C.cluster(offers, {"ipodlahy":0})
            C.assign_slugs(products, {})
            old = {p["id"]: p for p in old_products}
            self.assertEqual(len(products), 4)
            self.assertEqual(set(old), {p["id"] for p in products})
            records = json.loads((Path(__file__).resolve().parents[1] /
                                  "content/landings/kw2.json").read_text())
            glued = L.compile_rules(next(r["rules"] for r in records
                                         if r["slug"] == "vinylova-podlaha-lepena"))
            for p in products:
                self.assertEqual(p["slug"], old[p["id"]]["slug"])
                self.assertEqual(p["price"], old[p["id"]]["price"])
                self.assertEqual(p["offers"][0]["go"], old[p["id"]]["offers"][0]["go"])
                if p["brand"] == "Schonox":
                    self.assertEqual(old[p["id"]]["cat"], "vinylove-podlahy")
                    self.assertEqual(p["cat"], "podlahove-listy")
                    self.assertFalse(D.area(p))
                    self.assertFalse(glued(p))
                else:
                    self.assertEqual(p["cat"], "vinylove-podlahy")
                    self.assertTrue(D.area(p))
            self.assertEqual([p["brand"] for p in products if glued(p)], ["B-Line"])

    def test_kit_in_underlay_leaf_is_not_unit_priced(self):
        import catalog as C
        title = "Set pro lepení vinylových dílců Schonox iFLOOR 50 / 125 m² 50 m²"
        path = "Vinylové podlahy > Podložky a lepidla"
        self.assertFalse(C.area_product("podlahove-listy", title, path))
        self.assertFalse(C.area_product("podlahove-listy", "SCHÖNOX iFLOOR 125 m²",
                                        "Podložky > Sady pro lepení vinylu"))
        self.assertTrue(C.area_product("podlahove-listy", "Podložka pro LVT", path))
        self.assertTrue(C.area_product("vinylove-podlahy",
                                       "Vinylová podlaha s integrovanou podložkou", path))

    def test_no_route_changes(self):
        for slug in ("vinylove-podlahy", "podlahove-listy", "laminatove-podlahy", "pvc-a-linoleum"):
            self.assertIn(slug, X.CATS)

if __name__ == "__main__":
    unittest.main()
