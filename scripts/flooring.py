"""Conservative flooring price-unit evidence. Raw offer price and history stay unchanged.

Call extract_price_basis() with the original monetary amount, not a rounded
catalogue price. Never assume a price basis from an item's category, EAN, size,
or seller. The returned estimate is only as current as the source offer.
"""
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import html
import re
import unicodedata

_NUM = r"(?:\d{1,3}(?:[ \u00a0\u202f]\d{3})+|\d+)(?:[.,]\d+)?"
_M2 = r"(?:m\s*(?:2|²)|sqm|m\^2|čtverečních metrů)"
_PACK = r"(?:bal(?:ení|íček|\.?)|karton(?:u)?|pack(?:age)?)"
_UNIT = rf"(?:{_M2}|{_PACK})"
_CURRENCY = r"(?:Kč|CZK)"
_MONEY = re.compile(rf"(?<![\d.,])({_NUM})\s*{_CURRENCY}\s*(?:/|za)\s*({_UNIT})(?!\w)", re.I)
_MONEY_BEFORE = re.compile(rf"\bcena\s*(?:/|za)\s*({_UNIT})\s*[:=]\s*({_NUM})\s*{_CURRENCY}", re.I)
_AREA_PATTERNS = [
    re.compile(rf"\b(?:obsah|plocha|výměra|velikost)\s+(?:jednoho\s+)?(?:balení|kartonu)\s*[:=]?\s*({_NUM})\s*{_M2}(?!\w)", re.I),
    re.compile(rf"\b(?:balení|karton)\s*(?:obsahuje|o ploše|pokryje|:|=)\s*({_NUM})\s*{_M2}(?!\w)", re.I),
    re.compile(rf"(?<![\d.,])({_NUM})\s*{_M2}\s*(?:/|v|na)\s*(?:1\s+)?(?:balení|karton(?:u)?)(?!\w)", re.I),
]
_FIELD_BASIS = {"priceunit", "pricingunit", "jednotkaceny", "cenovajednotka", "cenazajednotku"}
_FIELD_AREA = {"packm2", "packarea", "packagearea", "m2vbaleni", "m2baleni", "plochabaleni", "obsahbaleni", "vymerabaleni", "velikostbaleni", "m2vkartonu"}
_AREA_UNIT = re.compile(rf"^\s*({_NUM})\s*{_M2}\s*$", re.I)


def _decimal(value):
    try:
        n = Decimal(re.sub(r"\s+", "", str(value)).replace(",", "."))
        return n if n.is_finite() and n > 0 else None
    except (InvalidOperation, ValueError):
        return None


def _text(value):
    return re.sub(r"<[^>]+>", " ", html.unescape(str(value or "")))


def _key(value):
    normal = unicodedata.normalize("NFKD", str(value).lower())
    return "".join(c for c in normal if c.isascii() and c.isalnum())


def _basis(value):
    unit = str(value).strip().lower()
    if re.fullmatch(_M2, unit, re.I):
        return "m2"
    if re.fullmatch(_PACK, unit, re.I):
        return "pack"
    return None


def _area(value, bare=False):
    m = _AREA_UNIT.fullmatch(str(value or ""))
    amount = _decimal(m.group(1) if m else value if bare else "")
    return amount if amount is not None and Decimal("0.001") <= amount <= 1000 else None


def _same_price(a, b):
    # Currency text can round to cents. Never round the imported price to a crown.
    return a is not None and abs(a - b) <= Decimal("0.01")


def extract_price_basis(price, title="", description="", fields=None, params=None):
    """Return price_basis, pack_m2 and price_m2 (JSON-compatible values).

    Google Merchant unit_pricing_measure/base_measure explicitly describe
    quantity behind the feed's price. Explicit source price_unit and labelled
    coverage are also supported. Textual monetary pairs must match the imported
    price exactly to cents; both matching bases are contradictory (unknown).
    A package dimension alone never establishes the pricing unit.
    """
    raw = _decimal(price)
    result = {"price_basis": "unknown", "pack_m2": None, "price_m2": None, "carton_price_czk": None}
    if raw is None or raw > Decimal('10000000000'):
        return result
    fields = fields or {}
    pairs = list(fields.items()) + list((params or {}).items() if isinstance(params, dict) else params or ())
    named = [(_key(k), v) for k, v in pairs]
    explicit = set()
    invalid_basis = False
    areas = set()
    measures = []
    gm_base = []
    measured_area = None
    for key, value in named:
        if key in _FIELD_BASIS:
            b = _basis(value)
            if b:
                explicit.add(b)
            elif str(value).strip():
                invalid_basis = True
        if key in _FIELD_AREA:
            a = _area(value, bare=key in {"packm2", "m2vbaleni", "m2baleni", "m2vkartonu"})
            if a is not None:
                areas.add(a)
        if key == "unitpricingmeasure":
            measures.append(_area(value))
        if key == "unitpricingbasemeasure":
            gm_base.append(_area(value))
    if measures or gm_base:
        # A non-area or incomplete measure is not enough for this category.
        if len(set(measures)) != 1 or None in measures or (gm_base and
                (len(set(gm_base)) != 1 or None in gm_base)):
            invalid_basis = True
        else:
            amount = measures[0]
            if amount == 1:
                explicit.add("m2")
            else:
                measured_area = amount  # quantity behind price, not necessarily a carton

    matched = set()
    printed_carton_prices = set()
    annotated = False
    for value in (title, description):
        t = _text(value)
        for regex, amount_i, unit_i in ((_MONEY, 1, 2), (_MONEY_BEFORE, 2, 1)):
            for m in regex.finditer(t):
                annotated = True
                if _basis(m.group(unit_i)) == 'pack':
                    amount = _decimal(m.group(amount_i))
                    if amount is not None:
                        printed_carton_prices.add(amount)
                if _same_price(_decimal(m.group(amount_i)), raw):
                    matched.add(_basis(m.group(unit_i)))
        for regex in _AREA_PATTERNS:
            for m in regex.finditer(t):
                a = _area(m.group(1) + " m2")
                if a is not None:
                    areas.add(a)
    if measured_area is not None:
        if areas and areas != {measured_area}:
            return result  # conflicting coverage
        explicit.add("pack" if areas or "pack" in explicit or "pack" in matched else "quantity")
        if "pack" in explicit:
            areas.add(measured_area)
    if len(areas) == 1:
        result["pack_m2"] = float(next(iter(areas)))
    # Unit-bearing raw price fields can disambiguate a textual dual-price display.
    for key, value in named:
        if key in {"price", "pricevat", "saleprice"}:
            m = re.fullmatch(rf"\s*({_NUM})\s*(?:{_CURRENCY})?\s*(?:/|za)\s*({_UNIT})\s*", str(value), re.I)
            if m and _same_price(_decimal(m.group(1)), raw):
                explicit.add(_basis(m.group(2)))
    if invalid_basis or len(explicit) > 1 or len(matched) > 1:
        return result
    if explicit and matched and explicit != matched:
        return result
    # If prose gives only stale prices, don't use the prose as today's evidence.
    basis = next(iter(explicit or matched), None)
    if basis is None or (annotated and not explicit and not matched):
        return result
    result["price_basis"] = basis
    if basis == "pack" and result["pack_m2"] is None:
        return result
    unit_price = raw if basis == "m2" else raw / (measured_area if basis == "quantity" else next(iter(areas)))
    result["price_m2"] = float(unit_price.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
    if basis == "pack":
        result["carton_price_czk"] = float(raw)
    elif len(areas) == 1 and len(printed_carton_prices) == 1:
        carton = next(iter(printed_carton_prices))
        # Retail displays sometimes round carton totals to whole crowns. Require
        # explicit printed amount AND agreement with the exact unit/area, not
        # a calculated total masquerading as a merchant quote.
        if abs(carton - raw * next(iter(areas))) <= Decimal("1.00"):
            result["carton_price_czk"] = float(carton)
    return result


# The Baumax feed has demonstrated contradictory area pricing in both
# directions. Its quantity/base measure alone cannot establish what the
# monetary amount buys. Apply the stricter interpretation only to its
# area-priced rows, and version the metadata so frozen/feed-cache records
# created before the guard cannot silently retain an inferred price.
_GUARD = 1
_KEYS = ("price_basis", "pack_m2", "price_m2", "carton_price_czk")
_PIECE_MONEY = re.compile(rf"(?<![\d.,])({_NUM})\s*{_CURRENCY}\s*(?:/|za)\s*(?:ks|kus)(?!\w)", re.I)
_PIECE_RAW = re.compile(rf"^\s*({_NUM})\s*(?:{_CURRENCY})?\s*(?:/|za)\s*(?:ks|kus)\s*$", re.I)


def extract_offer_basis(price, title="", description="", fields=None, params=None, shop=None):
    """Price evidence for a candidate area-priced merchant row.

    For the ambiguous Baumax feed, accept only explicit unit-bearing amounts
    tied to THIS raw price. Disregard its structured measure as price/pack
    evidence. Keep explicitly labelled pack area, not item's dimensions.
    Dedicated price-unit fields may corroborate (or contradict) monetary
    evidence, but cannot establish it by themselves here.
    """
    if shop != "baumax":
        return extract_price_basis(price, title, description, fields, params)
    pairs = list((fields or {}).items()) + list((params or {}).items() if isinstance(params, dict) else params or ())
    named = [(_key(k), v) for k, v in pairs]
    raw = _decimal(price)
    unknown = {**extract_price_basis(price), "price_basis_guard": _GUARD}
    if raw is None:
        return unknown
    money_fields = {k: v for k, v in (fields or {}).items() if _key(k) in {"price", "pricevat", "saleprice"}}
    # Use original labels for the parser and preserve all competing coverage.
    area_params = [(k, v) for k, v in named if k in _FIELD_AREA]
    # Derive only explicit monetary basis, never unverified Google measure.
    evidence = extract_price_basis(price, title, description, money_fields, area_params)
    prose = [_text(title), _text(description)]
    prices = {"m2": set(), "pack": set(), "piece": set()}
    for value in prose:
        for regex, amount_i, unit_i in ((_MONEY, 1, 2), (_MONEY_BEFORE, 2, 1)):
            for m in regex.finditer(value):
                amount = _decimal(m.group(amount_i))
                if amount is not None:
                    prices[_basis(m.group(unit_i))].add(amount)
        for m in _PIECE_MONEY.finditer(value):
            amount = _decimal(m.group(1))
            if amount is not None:
                prices["piece"].add(amount)
    for value in money_fields.values():
        m = re.fullmatch(rf"\s*({_NUM})\s*(?:{_CURRENCY})?\s*(?:/|za)\s*({_UNIT})\s*", str(value), re.I)
        if m:
            amount = _decimal(m.group(1))
            if amount is not None:
                prices[_basis(m.group(2))].add(amount)
        m = _PIECE_RAW.fullmatch(str(value))
        if m and _same_price(_decimal(m.group(1)), raw):
            prices["piece"].add(_decimal(m.group(1)))
    # Do not silently choose an old, sale or competing price from prose.
    # This source-specific guard has no authoritative way to tell them apart.
    if any(len(values) > 1 for values in prices.values()):
        return unknown
    area = evidence.get("pack_m2")
    piece = next(iter(prices["piece"])) if len(prices["piece"]) == 1 else None
    metre = next(iter(prices["m2"])) if prices["m2"] else None
    package = next(iter(prices["pack"])) if prices["pack"] else None
    if package and piece and not _same_price(package, piece):
        return unknown
    if metre and (package or piece):
        # Both quoted amounts may have an explicit unit but be unrelated to
        # this carton size (or one of them stale). Require their consistency.
        if not area or abs(metre * Decimal(str(area)) - (package or piece)) > Decimal("1.00"):
            return unknown
    if evidence["price_basis"] == "unknown":
        # A piece can be a whole roll/box, or only one plank. Accept it as
        # a package only if an explicit same-offer /m² price independently
        # agrees with the labelled pack area and amount per piece. Never let
        # this fallback conceal competing prices attached to the raw amount.
        if (piece and _same_price(piece, raw) and area and len(prices["m2"]) == 1
                and not any(_same_price(v, raw) for v in prices["m2"])
                and (not prices["pack"] or prices["pack"] == {piece})
                and abs(raw - next(iter(prices["m2"])) * Decimal(str(area))) <= Decimal("1.00")):
            evidence = extract_price_basis(price, description=f"{raw} CZK/balení; obsah balení {area} m2")
    elif evidence.get("price_basis") == "m2" and piece and area:
        # When both per-area and piece prices are printed, only label the latter
        # as carton if it agrees with explicit coverage. If both claim the same
        # raw amount inconsistently, there is no trustworthy unit.
        if abs(piece - raw * Decimal(str(area))) <= Decimal("1.00") and (not prices["pack"] or prices["pack"] == {piece}):
            evidence["carton_price_czk"] = float(piece)
        elif _same_price(piece, raw):
            return unknown
    # Explicit competing price-unit labels cannot be ignored.
    for key, value in named:
        if key in _FIELD_BASIS and str(value).strip():
            b = _basis(value)
            if b is None and str(value).strip().lower() in {"ks", "kus"} and evidence.get("price_basis") == "pack":
                b = "pack"  # accepted only with independent monetary/area evidence above
            if b != evidence.get("price_basis"):
                return unknown
    if evidence.get("price_m2") is None:
        return unknown
    return {**evidence, "price_basis_guard": _GUARD}


def normalized_offer(record, shop=None):
    """Return fresh raw metadata if present or conservative legacy extraction."""
    if shop == "baumax":
        if record.get("price_basis_guard") == _GUARD:
            return {**{k: record.get(k) for k in _KEYS}, "price_basis_guard": _GUARD}
        # Cached old normalized fields lack provenance. Re-read only the
        # row's own explicit text, not the derived metadata or another row.
        return extract_offer_basis(record.get("p"), record.get("t"), record.get("d"), shop=shop)
    if "price_basis" in record:
        # Explicit unknown is not a request to reuse old title-price evidence.
        return {k: record.get(k) for k in _KEYS}
    return extract_price_basis(record.get("p"), record.get("t"), record.get("d"))
