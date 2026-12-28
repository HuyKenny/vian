"""Regression fixtures for observed Baumax unit ambiguity; no live feed assertion."""
import gzip
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from xml.sax.saxutils import escape
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
os.environ.setdefault("GITHUB_ACTIONS", "1")
import build as B
import catalog as C
import fetch as F
import flooring as U
import floor_display as D
import landings as L
import render as R


# The exact observed public pairs. Google field shapes below are synthetic
# regressions for a possible feed ambiguity, NOT verified live feed contents.
CASES = (
    ("194558", "5907461806477", "Vinylová podlaha Ceres", 469, 2.44, 1144.36, 192.21),
    ("194560", "5907461808860", "Vinylová podlaha Uran", 499, 2.34, 1167.66, 213.25),
    ("193685", "5905167876510", "Vinylová podlaha Tucson", 849, 1.44, 1222.56, 589.58),
    ("193686", "9000000000002", "Vinylová podlaha Hartford", 849, 1.44, 1222.56, 589.58),
)
# Hartford uses a clearly synthetic fixture-only EAN; no identity claim.


class BaumaxEvidence(unittest.TestCase):
    def feed(self, case, raw, desc="", explicit="", measure=None, shop="baumax"):
        sku, ean, title, _, area, _, _ = case
        measure = area if measure is None else measure
        # The importer accepts both XML forms; this fixture exercises the
        # SHOPITEM path used by the Dognet network, including ambiguous
        # Google-named quantity fields if a supplier includes them.
        url = f"https://example.invalid/{sku}"
        xml = f"""<SHOP><SHOPITEM><ITEM_ID>{sku}</ITEM_ID><PRODUCTNAME>{title}</PRODUCTNAME><URL>{url}</URL>
          <EAN>{ean}</EAN><PRODUCTNO>{sku}</PRODUCTNO><PRICE_VAT>{raw}{explicit}</PRICE_VAT>
          <DESCRIPTION>{escape(desc)}</DESCRIPTION><CATEGORYTEXT>Podlahy &gt; Vinylové podlahy</CATEGORYTEXT>
          <unit_pricing_measure>{measure} sqm</unit_pricing_measure><unit_pricing_base_measure>1 sqm</unit_pricing_base_measure>
          </SHOPITEM></SHOP>"""
        return next(F.xml_offers({"id":shop},io.BytesIO(xml.encode()),lambda u:(u,u)))

    def write(self, root, sid, rows):
        with gzip.open(root / (sid+".jsonl.gz"), "wt") as f:
            for r in rows:
                f.write(json.dumps(r, ensure_ascii=False)+"\n")

    def test_import_ambiguous_measure_both_directions(self):
        for case in CASES:
            sku, ean, title, price, area, carton, wrong = case
            with self.subTest(sku=sku):
                ambiguous = self.feed(case, price, f"Obsah balení {area} m².")
                self.assertEqual(ambiguous["p"], price)
                self.assertEqual(ambiguous["ean"], ean)
                self.assertEqual(ambiguous["mpn"], sku)
                self.assertTrue(ambiguous["url"].endswith(sku))
                self.assertEqual(ambiguous["price_basis"], "unknown")
                self.assertIsNone(ambiguous["price_m2"])
                self.assertIsNone(ambiguous["carton_price_czk"])
                current = self.feed(case, price, f"{price} Kč/m², {carton} Kč/balení. Obsah balení {area} m².")
                self.assertEqual(current["price_m2"], price)
                self.assertEqual(current["carton_price_czk"], carton)
                self.assertEqual(current["pack_m2"], area)
                package = self.feed(case, carton, f"{carton} Kč/balení, {price} Kč/m². Obsah balení {area} m².")
                self.assertEqual(package["p"], carton)
                self.assertEqual(package["price_m2"], price)
                self.assertEqual(package["carton_price_czk"], carton)

    def test_underlay_explicit_piece_evidence(self):
        case = ("53369", "5905167816943", "Podložka pro vinylové podlahy Arbiton Secura", 799, 6.25, 799, 799)
        self.assertIsNone(self.feed(case,799,measure=1)["price_m2"])
        self.assertIsNone(self.feed(case,799,"799 Kč/ks, obsah balení 6,25 m²",measure=1)["price_m2"])
        self.assertIsNone(self.feed(case,799,"799 Kč/ks, 127,84 Kč/m²; šířka 5 m",measure=1)["price_m2"])
        verified=self.feed(case,799,"799 Kč/ks, 127,84 Kč/m²; obsah balení 6,25 m²",measure=1)
        self.assertEqual(verified["p"],799)
        self.assertEqual(verified["price_m2"],127.84)
        self.assertEqual(verified["carton_price_czk"],799)
        per_area=self.feed(case,127.84,"799 Kč/ks, 127,84 Kč/m²; obsah balení 6,25 m²",measure=1)
        self.assertEqual(per_area["price_m2"],127.84)
        self.assertEqual(per_area["carton_price_czk"],799)
        self.assertIsNone(self.feed(case,799,"799 Kč/ks, 799 Kč/m²; obsah balení 6,25 m²",measure=1)["price_m2"])
        self.assertIsNone(self.feed(case,799,"799 Kč/ks, 127,84 Kč/m²; 999 Kč/balení; obsah balení 6,25 m²",measure=1)["price_m2"])

    def test_authoritative_amount_only_and_non_baumax(self):
        case=CASES[0]
        self.assertEqual(self.feed(case,469,explicit=" CZK/m2")["price_m2"],469)
        self.assertIsNone(self.feed(case,469,"459 Kč/m²; obsah balení 2,44 m²")["price_m2"])
        self.assertIsNone(U.extract_offer_basis(469,fields={"price_unit":"m2"},shop="baumax")["price_m2"])
        self.assertIsNone(U.extract_offer_basis(469,description="469 Kč/m²",fields={"price_unit":"balení"},shop="baumax")["price_m2"])
        # An independently normal Google quantity remains unchanged for other shops.
        self.assertEqual(self.feed(case,1144.36,shop="other")["price_m2"],469)
        self.assertEqual(F.flooring_meta(499,"Pohovka","", "Obývák",shop="baumax"),{})

    def test_competing_and_inconsistent_prices_fail_closed(self):
        case=CASES[0]
        for raw, desc in ((469,"469 Kč/m²; 459 Kč/m²; obsah balení 2,44 m²"),
                          (469,"469 Kč/m²; 1144,36 Kč/balení; 1120 Kč/balení; obsah balení 2,44 m²"),
                          (469,"469 Kč/m²; 999 Kč/balení; obsah balení 2,44 m²"),
                          (999,"999 Kč/balení; 469 Kč/m²; obsah balení 2,44 m²"),
                          (469,"469 Kč/m²; 1144,36 Kč/balení; neověřená plocha")):
            with self.subTest(raw=raw,desc=desc):
                row=self.feed(case,raw,desc)
                self.assertEqual(row["p"],raw)
                self.assertIsNone(row["price_m2"])
                self.assertIsNone(row["carton_price_czk"])

    def test_cache_frozen_daily_and_item_identity(self):
        case=CASES[0]
        old=self.feed(case,469)
        old.pop("price_basis_guard")
        old.update(price_basis="quantity",price_m2=192.21,pack_m2=2.44,carton_price_czk=469)
        with tempfile.TemporaryDirectory() as td:
            root=Path(td); raw=root/"raw"; weekly=root/"weekly"; raw.mkdir(); weekly.mkdir()
            self.write(weekly,"baumax",[old])
            with patch.object(C,"RAW",raw),patch.object(C,"WEEKLY",weekly):
                cached=C.read_shop({"id":"baumax"},False)[0]
                self.assertEqual(cached["p"],469)
                self.assertIsNone(U.normalized_offer(cached,"baumax")["price_m2"])
                new=self.feed(case,499,"499 Kč/m²; 1 217,56 Kč/balení; obsah balení 2,44 m²")
                self.write(raw,"baumax",[new])
                r=C.read_shop({"id":"baumax"},False)[0]
                self.assertEqual(r["p"],499)
                self.assertEqual(r["price_m2"],499)
                self.assertEqual(U.normalized_offer(r,"baumax")["price_m2"],499)
                # Same ID, different EAN: do not inherit price metadata.
                new.update(ean="5907461808860")
                self.write(raw,"baumax",[new])
                r=C.read_shop({"id":"baumax"},False)[0]
                self.assertIsNone(U.normalized_offer(r,"baumax")["price_m2"])
                # New explicitly unknown overrides weekly's old matching prose.
                known=self.feed(case,469,"469 Kč/m²; obsah balení 2,44 m²")
                self.write(weekly,"baumax",[known])
                self.write(raw,"baumax",[self.feed(case,469)])
                r=C.read_shop({"id":"baumax"},False)[0]
                self.assertIn("469 Kč/m²",r["d"])
                self.assertIsNone(U.normalized_offer(r,"baumax")["price_m2"])

    def test_build_price_filter_delta_schema_and_carton(self):
        case=CASES[0]
        a=self.feed(case,469)
        b=self.feed(case,489, "489 Kč/m²; 1193,16 Kč/balení; obsah balení 2,44 m²",shop="other",measure=1)
        # No need for merchant-specific grouping beyond this exact item.
        with tempfile.TemporaryDirectory() as td:
            root=Path(td); raw=root/"raw"; raw.mkdir()
            self.write(raw,"baumax",[a]);self.write(raw,"other",[b])
            with patch.object(C,"RAW",raw),patch.object(C,"WEEKLY",root/"weekly"),patch.object(C,"STATE",root/"state"):
                offers,_=C.load_offers([{"id":"baumax"},{"id":"other"}])
            products=C.cluster(offers,{"baumax":0,"other":1})
            self.assertEqual(len(products),1)
            p=products[0];C.assign_slugs(products,{});C.price_history(products,{})
            p["index"]=True;p["page"]=True
            s=R.Site("https://vian.cz","production","","site.css","app.js",
                     {"baumax":{"name":"Baumax","color":"#000"},"other":{"name":"Other","color":"#000"}},{"products":1,"shops":2})
            s.cat_ok={D.VINYL};s.landings=set();s.ctx={"brands":{},"by_cat":{}}
            self.assertEqual(p["price"],469)
            self.assertEqual(D.display_price(p),489)
            self.assertFalse(L.compile_rules({"cat":[D.VINYL],"price":[None,480]})(p))
            rows=B.area_offer_rows(s,p["offers"],True)
            self.assertIn("Jednotka ceny neověřena",rows)
            self.assertNotIn("192,21",rows)
            self.assertNotIn("nejnižší doložená",rows)
            with patch.object(s,"layout",side_effect=lambda *args,**kw:(args,kw)):
                args,kw=B.product_page(s,p)
                self.assertEqual(kw["jsonld"],[])
                self.assertNotIn("data-carton-price=\"469\"",args[3])
            # Now the exact same row's price basis and carton price are verified.
            a=self.feed(case,469,"469 Kč/m²; 1144,36 Kč/balení; obsah balení 2,44 m²")
            self.write(raw,"baumax",[a])
            with patch.object(C,"RAW",raw),patch.object(C,"WEEKLY",root/"weekly"),patch.object(C,"STATE",root/"state"):
                offers,_=C.load_offers([{"id":"baumax"},{"id":"other"}])
            products=C.cluster(offers,{"baumax":0,"other":1});p=products[0]
            C.assign_slugs(products,{});C.price_history(products,{})
            p["index"]=True;p["page"]=True
            self.assertEqual(D.display_price(p),469)
            self.assertTrue(L.compile_rules({"cat":[D.VINYL],"price":[None,480]})(p))
            self.assertIn("nejnižší doložená",B.area_offer_rows(s,p["offers"],True))
            with patch.object(s,"layout",side_effect=lambda *args,**kw:(args,kw)):
                args,kw=B.product_page(s,p)
                self.assertEqual(kw["jsonld"][0]["offers"]["lowPrice"],1144.36)
                self.assertEqual(kw["jsonld"][0]["offers"]["highPrice"],1193.16)
                self.assertIn('data-carton-price="1144.36"',args[3])


if __name__=="__main__":
    unittest.main()
