import test from "node:test";
import assert from "node:assert/strict";
import { domainPageviews } from "../src/pv-estimate.js";
import { fromVisits, setupPageviews } from "../src/pv-panel.js";
import model from "../src/data/pv-model.json" with { type: "json" };
import cohort from "../src/data/pv-cohort.json" with { type: "json" };

test("estimates are root-scoped and cannot reuse a DAP training root", () => {
  for (const root of Object.keys(cohort.rows))
    assert.equal(domainPageviews("www." + root), null);
  const nju = domainPageviews("nju.edu.cn");
  assert.deepEqual(domainPageviews("www.nju.edu.cn"), nju);
  assert.equal(nju.kind, "model");
  assert.ok(nju.lower < nju.estimate && nju.estimate < nju.upper);
  assert.equal(domainPageviews("google.com"), null);
  assert.equal(domainPageviews("unlisted.invalid"), null);
  const peer = domainPageviews("www.suda.edu.cn");
  assert.equal(peer.kind, "peers");
  assert.equal(peer.estimate, undefined);
  assert.ok(peer.lower < peer.upper && peer.count >= 12);
});
test("visit calibration respects input support and measured depth overrides the model", () => {
  for (const v of [-1, 0, 1.5, NaN, Infinity, model.max[3] + 1])
    assert.equal(fromVisits(v), null);
  for (const d of [-1, 0, NaN, Infinity])
    assert.equal(fromVisits(1000, d), null);
  const result = fromVisits(100000);
  assert.ok(result.lower < result.estimate && result.estimate < result.upper);
  assert.deepEqual(fromVisits(100000, 2.3), { estimate: 230000 });
});
test("measurements take precedence, and changing sites clears all local inputs", (t) => {
  const nodes = new Map();
  const node = () => ({
    append() {},
    addEventListener(k, fn) {
      this[k] = fn;
    },
  });
  const get = (id) => {
    if (!nodes.has(id)) nodes.set(id, node());
    return nodes.get(id);
  };
  globalThis.document = { createElement: node, getElementById: get };
  t.after(() => {
    delete globalThis.document;
  });
  const pv = setupPageviews();
  const approx = { pvReference: domainPageviews("nju.edu.cn") };
  for (const actual of [{ metric: "pageviews" }, { source: "美国 DAP" }]) {
    pv.show([approx, actual]);
    assert.equal(get("pv-panel").hidden, true);
  }
  pv.show([approx]);
  assert.equal(get("pv-panel").hidden, false);
  assert.equal(get("pv-summary").hidden, false);
  get("pv-depth").value = "2";
  get("pv-visits").value = "30000";
  get("pv-form").submit({ preventDefault() {} });
  assert.match(get("pv-output").textContent, /60,000 PV/);
  pv.reset();
  pv.show([]);
  assert.equal(get("pv-summary").hidden, true);
  assert.equal(get("pv-output").hidden, true);
  assert.equal(get("pv-depth").value, "");
  assert.equal(get("pv-visits").value, "");
});
