"""Integration regressions: exact feed row -> catalogue -> rendered Czech offer."""
import gzip
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
os.environ.setdefault("GITHUB_ACTIONS", "1")
import catalog as C
import fetch as F
import floor_display as D
import render as R
import build as B
import landings as L

class FlooringIntegration(unittest.TestCase):
    def row(self, title, raw, desc, ean="8592127196398", ref="one"):
        return dict(id=ref,t=title,p=raw,was=0,d=desc,ean=ean,cat="Podlahy > Vinylové podlahy",b="Fixture",
                    g="",mpn="",img="",imgs=[],url="https://example.invalid/"+ref,go="https://example.invalid/"+ref,col="")

    def write(self, root, sid, rows):
        with gzip.open(root / (sid+".jsonl.gz"), "wt") as f:
            for r in rows:
                f.write(json.dumps(r, ensure_ascii=False)+"\n")

    def test_import_metadata_and_raw_amount(self):
        xml = b'<SHOP><SHOPITEM><ITEM_ID>one</ITEM_ID><PRODUCTNAME>Vinylova podlaha</PRODUCTNAME><URL>https://example.invalid/one</URL><PRICE_VAT>299 CZK/m2</PRICE_VAT><DESCRIPTION>299 CZK/m2; obsah baleni</DESCRIPTION></SHOPITEM></SHOP>'
        row = next(F.xml_offers({},io.BytesIO(xml),lambda u:(u,u)))
        self.assertEqual(row["p"],299)
        self.assertEqual(row["price_m2"],299)
        self.assertEqual(row["price_basis"],"m2")

    def test_daily_override_both_price_and_unit_evidence(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);raw=root/"raw";weekly=root/"weekly";raw.mkdir();weekly.mkdir()
            old=self.row("Vinylová podlaha",695,"695 Kč/m², obsah balení 1,402 m²")
            old.update({"price_basis":"m2","price_m2":695,"pack_m2":1.402})
            current=self.row("Vinylová podlaha",1218,"1 218 Kč za balení; obsah balení 1,402 m²")
            self.write(weekly,"a",[old]);self.write(raw,"a",[current])
            with patch.object(C,"RAW",raw),patch.object(C,"WEEKLY",weekly):
                r=C.read_shop({"id":"a"},False)[0]
                self.assertEqual(r["p"],1218)
                self.assertEqual(r["price_m2"],868.76)
                current.update({"price_basis":"unknown","price_m2":None,"pack_m2":None})
                self.write(raw,"a",[current])
                r=C.read_shop({"id":"a"},False)[0]
                self.assertIsNone(r["price_m2"])
                self.assertIsNone(r["pack_m2"])
                # If a merchant reuses its item ID for a different variant,
                # never transplant its new carton/price metadata into the weekly identity.
                current=self.row("Vinylová podlaha",1218,"1 218 Kč za balení; obsah balení 3,47 m²","8592127196305")
                self.write(raw,"a",[current])
                self.assertIsNone(C.read_shop({"id":"a"},False)[0]["price_m2"])

    def test_taxonomy_and_comparable_only_unit_prices(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);raw=root/"raw";raw.mkdir()
            self.write(raw,"a",[
                self.row("Vinylová podlaha Arvada",695,"695 Kč/m², 974 Kč za balení; obsah balení 1,402 m²"),
                self.row("Podložka pro vinylové podlahy",744,"744 Kč/balení. Obsah balení 6,25 m²","8590000000005","underlay"),
                self.row("Vinylová podlaha bez jednotky",80,"Popis bez jednotky","8590000000006","unknown"),
            ])
            self.write(raw,"b",[self.row("Vinylová podlaha Arvada",1218,"1 218 Kč za balení; obsah balení 1,402 m²")])
            with patch.object(C,"RAW",raw),patch.object(C,"WEEKLY",root/"weekly"),patch.object(C,"STATE",root/"state"):
                offers,_=C.load_offers([{"id":"a"},{"id":"b"}])
            products=C.cluster(offers,{"a":0,"b":1})
            floor=next(p for p in products if p["ean"]=="8592127196398")
            underlay=next(p for p in products if p["ean"]=="8590000000005")
            unknown=next(p for p in products if p["ean"]=="8590000000006")
            self.assertEqual(floor["cat"],D.VINYL)
            self.assertEqual(underlay["cat"],"podlahove-listy")
            self.assertEqual(floor["price"],695)  # raw history field preserved
            self.assertEqual(D.display_price(floor),695)
            self.assertIsNone(D.display_price(unknown))
            self.assertIsNone(D.sort_price(floor,"mixed"))
            self.assertEqual(D.sort_price(floor,"m2"),695)
            self.assertFalse(L.compile_rules({"cat":[D.VINYL],"price":[None,500]})(unknown))
            # The exact EAN group uses comparable m² values, never a 523 Kč raw difference.
            site=R.Site("https://vian.cz","production","","site.css","app.js",
                        {"a":{"name":"A","color":"#000"},"b":{"name":"B","color":"#000"}},{"products":3,"shops":2})
            rows=B.area_offer_rows(site,floor["offers"],True)
            self.assertIn("868,76",rows)
            self.assertIn("173,76",rows)
            self.assertNotIn("523",rows)
            rows_unknown=B.area_offer_rows(site,[floor["offers"][0],{**floor["offers"][1],"price_m2":None}],True)
            self.assertNotIn("nejnižší doložená",rows_unknown)
            C.assign_slugs(products,{})
            for p in products:
                p["fx"]={}
            self.assertEqual(site.item_json(floor,{})[24],"m2")
            self.assertIsNone(site.item_json(unknown,{})[3])
            self.assertIn("Jednotka ceny neověřena",site.card(unknown))
            self.assertNotIn("80 Kč",site.card(unknown))

if __name__=="__main__":
    unittest.main()
