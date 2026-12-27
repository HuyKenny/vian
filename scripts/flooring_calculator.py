"""Czech flooring quantity estimator for category and exact confirmed carton offers."""
from decimal import Decimal, InvalidOperation
from pathlib import Path

SCRIPT = Path(__file__).with_suffix(".js").read_text(encoding="utf-8")


def _number(value, places, max_value):
    # The renderer accepts only explicitly verified numbers from its caller.
    # No parsing of ambiguous offer text, rounding, or propagation of bad data.
    try:
        n = Decimal(str(value))
        if not n.is_finite() or not (0 < n <= Decimal(max_value)):
            return None
        if n != n.quantize(Decimal(1).scaleb(-places)):
            return None
        return format(n, "f").rstrip("0").rstrip(".") if "." in format(n, "f") else format(n, "f")
    except (InvalidOperation, ValueError, TypeError):
        return None


def render(coverage_m2=None, carton_price_czk=None):
    """Render the estimator. Coverage and price must be verified for the SAME
    exact merchant offer and variant. Omit either value whenever it is unknown.
    A generic category supplies neither. No conversion/derivation is done here.
    """
    coverage = _number(coverage_m2, 4, "1000")
    price = _number(carton_price_czk, 2, "100000000") if coverage else None
    attrs = ' data-coverage="' + coverage + '"' if coverage else ""
    if price:
        attrs += ' data-carton-price="' + price + '"'
    pack_info = (
        '<p>Ověřená plocha jednoho balení: <b>' + coverage.replace(".", ",") + ' m²</b>. '
        'Počítáme pouze celá balení.</p>' if coverage else
        '<p>Velikost balení zjistíte u konkrétního výrobku. Bez této informace '
        'neodhadujeme počet balení ani celkovou cenu.</p>'
    )
    return (
        '<section class="sec" data-flooring-calculator' + attrs + '>'
        '<div style="border:1px solid #d6d6d6;border-radius:12px;padding:clamp(12px,3vw,24px);max-width:48rem;">'
        '<h2>Kolik vinylové podlahy potřebujete?</h2>'
        '<p>Zadejte plochu místnosti v m² (délka × šířka). '
        'Nezapomeňte na rezervu pro prořezy; vhodná rezerva závisí na způsobu pokládky.</p>'
        '<p class="muted">Plocha s rezervou = plocha místnosti × (1 + rezerva / 100). '
        'Například 20 m² a rezerva 10 % znamenají nejméně 22 m². '
        'Počet balení pak zaokrouhlete nahoru a znovu spočítejte skutečně nakoupenou plochu.</p>'
        + pack_info +
        '<form hidden><div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,11rem),1fr));gap:12px;">'
        '<label>Plocha místnosti (m²)<input name="area" type="text" inputmode="decimal" '
        'value="20" maxlength="10" required style="width:100%;min-height:44px;box-sizing:border-box;"></label>'
        '<label>Rezerva (%)<input name="reserve" type="text" inputmode="decimal" '
        'value="10" maxlength="6" required style="width:100%;min-height:44px;box-sizing:border-box;"></label>'
        '</div><button style="margin-top:12px;min-height:44px;" class="btn" type="submit">Spočítat</button>'
        '<output role="status" aria-live="polite" aria-atomic="true" '
        'style="display:block;margin-top:12px;font-weight:600;overflow-wrap:anywhere;"></output></form>'
        '<noscript><p>Pro interaktivní výpočet zapněte JavaScript; výše uvedený vzorec funguje i ručně.</p></noscript>'
        '</div></section><script>' + SCRIPT + '</script>'
    )
