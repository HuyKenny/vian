"""Public presentation of area offers. Do not mix the retained raw feed prices."""
from math import isfinite

VINYL = "vinylove-podlahy"

def area(p):
    return p.get("cat") == VINYL or bool(p.get("area_pricing"))

def unit(o):
    v = o.get("price_m2")
    return v if isinstance(v, (int,float)) and not isinstance(v,bool) and isfinite(v) and v > 0 else None

def groups(p):
    return [v["offers"] for v in p.get("variants") or []] or [p["offers"]]

def best(p):
    # This is an advertised starting price from known offers, not a model-level savings claim.
    if not area(p):
        return p["offers"][0]
    offers = [o for group in groups(p) for o in group]
    valid = [o for o in offers if unit(o) is not None]
    return min(valid, key=unit) if valid else min(offers, key=lambda o: (o["shop"], o.get("go") or ""))

def display_price(p):
    return unit(best(p)) if area(p) else p["price"]

def sort_price(p, mode):
    if (mode == "m2") != area(p):
        return None
    return display_price(p)

def mode_for(items):
    return "m2" if items and all(area(p) for p in items) else "mixed" if any(area(p) for p in items) else "czk"

def money(v):
    return f"{v:,.2f}".replace(",", " ").replace(".", ",").removesuffix(",00") + " Kč"

def per_m2(v):
    return money(v) + "/m²"

def label(o):
    val = unit(o)
    text = per_m2(val) if val is not None else "Jednotka ceny neověřena"
    if o.get("carton_price_czk") is not None and o.get("pack_m2") is not None:
        text += " · " + money(o["carton_price_czk"]) + "/balení"
    return text

def comparable(offers):
    # Call only for a single EAN group, not model-level shop minima.
    return len(offers) > 1 and len({o["shop"] for o in offers}) == len(offers) and all(unit(o) is not None for o in offers)
