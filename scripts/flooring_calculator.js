/* Vian flooring quantity calculator. All rounding for whole cartons is exact. */
(function () {
  "use strict";
  // A decimal string to a scaled integer. Reject exponents, partial values,
  // malformed grouping, negative values and arbitrarily precise/large inputs.
  function scaled(value, digits, min, max) {
    const s = String(value).trim().replace(",", ".");
    if (!/^\d+(?:\.\d+)?$/.test(s) || s.length > 20) return null;
    const [int, fraction = ""] = s.split(".");
    if (fraction.length > digits) return null;
    const n = BigInt(int) * (10n ** BigInt(digits)) +
      BigInt(fraction.padEnd(digits, "0") || "0");
    return n >= min && n <= max ? n : null;
  }

  function ceildiv(a, b) { return (a + b - 1n) / b; }

  function calculate(area, reserve, coverage, cartonPrice) {
    const a = scaled(area, 4, 1n, 100000000n);
    const r = scaled(reserve, 2, 0n, 3000n);
    if (a === null || r === null) return { error: "Zadejte plochu od 0,0001 do 10 000 m² a rezervu od 0 do 30 %." };
    const exactNeed = a * (10000n + r);
    // Area is in 1/10000 m²; displayed requirement rounds upwards, not down.
    const result = { required: Number(ceildiv(exactNeed, 10000n)) / 10000 };
    const pack = scaled(coverage, 4, 1n, 10000000n);
    if (pack === null) return result;
    const cartons = ceildiv(exactNeed, pack * 10000n);
    result.cartons = Number(cartons);
    result.purchased = Number(cartons * pack) / 10000;
    const price = scaled(cartonPrice, 2, 1n, 10000000000n);
    if (price !== null) {
      const total = cartons * price;
      // Guard pathological values from converting to imprecise JS numbers.
      if (total <= BigInt(Number.MAX_SAFE_INTEGER)) result.total = Number(total) / 100;
    }
    return result;
  }

  const fmtArea = new Intl.NumberFormat("cs-CZ", { maximumFractionDigits: 4 });
  const fmtInt = new Intl.NumberFormat("cs-CZ");
  const fmtMoney = new Intl.NumberFormat("cs-CZ", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

  function describe(result) {
    if (result.error) return result.error;
    let message = "Potřebujete alespoň " + fmtArea.format(result.required) + " m² včetně rezervy.";
    if (result.cartons !== undefined) {
      message += " Počet celých balení: " + fmtInt.format(result.cartons) +
        ". Skutečně nakoupená plocha: " + fmtArea.format(result.purchased) + " m².";
      if (result.total !== undefined) {
        message += " Orientační cena balení celkem: " + fmtMoney.format(result.total) +
          " Kč (bez dopravy a dalších nákladů). Konečnou cenu ověřte v obchodě.";
      } else {
        message += " Cenu celkem nelze určit bez ověřené ceny balení.";
      }
    } else {
      message += " Pro počet balení je potřeba znát plochu jednoho balení u konkrétního výrobku.";
    }
    return message;
  }

  function init(root) {
    if (root.dataset.flooringReady) return;
    const form = root.querySelector("form");
    const result = root.querySelector("output");
    if (!form || !result) return;
    function update() {
      result.textContent = describe(calculate(form.elements.area.value,
        form.elements.reserve.value, root.dataset.coverage || "",
        root.dataset.cartonPrice || ""));
    }
    form.addEventListener("submit", (event) => {
      event.preventDefault();
      update();
    });
    // Reveal only once listeners are attached. No-JS readers see the formula.
    root.dataset.flooringReady = "1";
    form.hidden = false;
    update();
  }

  if (typeof module !== "undefined" && module.exports)
    module.exports = { calculate, describe, init };
  if (typeof document !== "undefined")
    document.querySelectorAll("[data-flooring-calculator]").forEach(init);
})();
