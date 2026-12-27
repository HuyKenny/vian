const test = require("node:test");
const assert = require("node:assert/strict");
const { calculate, describe, init } = require("../scripts/flooring_calculator.js");

test("category has no unverified quantity or quote", () => {
  assert.deepEqual(calculate("20", "10", "", "695"), { required: 22 });
  assert.match(describe(calculate("20", "10", "", "")), /potřeba znát plochu/);
});
test("confirmed SIKO example: 20 + 10%, 4.77 m² and 1426.23 Kč per carton", () => {
  assert.deepEqual(calculate("20", "10", "4.77", "1426.23"), {
    required: 22, cartons: 5, purchased: 23.85, total: 7131.15
  });
});
test("coverage without confirmed price does not fabricate a total", () => {
  assert.deepEqual(calculate("20", "10", "1.402", ""), {
    required: 22, cartons: 16, purchased: 22.432
  });
  assert.match(describe(calculate("20", "10", "1.402", "")), /nelze určit/);
});
test("exact boundary does not create an extra carton", () => {
  assert.deepEqual(calculate("4,2", "0", "1,4", "399,90"), {
    required: 4.2, cartons: 3, purchased: 4.2, total: 1199.7
  });
});
test("small surplus does require another carton", () => {
  assert.equal(calculate("4,2001", "0", "1.4", "").cartons, 4);
  assert.equal(calculate("9.9999", "0.01", "10", "").cartons, 2);
});
test("invalid area/reserve and nonphysical coverage", () => {
  for (const [area, reserve] of [["", "10"], ["-1", "10"], ["0", "10"], ["1e9", "10"], ["1", "31"], ["1", "NaN"], ["1.2.3", "5"]])
    assert.ok(calculate(area, reserve, "1", "1").error);
  assert.deepEqual(calculate("20", "10", "0", "100"), { required: 22 });
  assert.deepEqual(calculate("20", "10", "4.77", "-1"), {
    required: 22, cartons: 5, purchased: 23.85 });
});
test("form is activated once, recomputes on submit and updates accessible output", () => {
  let onSubmit, subscriptions = 0;
  const form = {
    hidden: true, elements: { area: { value: "20" }, reserve: { value: "10" } },
    addEventListener(name, callback) { assert.equal(name, "submit"); subscriptions++; onSubmit = callback; }
  };
  const output = {};
  const root = { dataset: { coverage: "4.77", cartonPrice: "1426.23" },
    querySelector(selector) { return selector === "form" ? form : output; }
  };
  init(root); init(root);
  assert.equal(subscriptions, 1);
  assert.equal(form.hidden, false);
  assert.match(output.textContent, /Počet celých balení: 5/);
  form.elements.area.value = "10";
  let prevented = false;
  onSubmit({ preventDefault() { prevented = true; } });
  assert.ok(prevented);
  assert.match(output.textContent, /Počet celých balení: 3/);
});
