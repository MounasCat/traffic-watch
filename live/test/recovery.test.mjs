import test from "node:test";
import assert from "node:assert/strict";
import { parseHTML } from "linkedom";
import { domainReach } from "../src/reach.js";
import { showReach } from "../src/reach-view.js";
import { setupRecovery } from "../src/recovery-view.js";
import { annualIndex, annualReportFor } from "../src/cn-reports.js";
import { profileFor, snapshot } from "../src/domestic.js";
import reports from "../src/data/cn-verification.json" with { type: "json" };

test("last observed source never imputes visits to the university", () => {
  const { document } = parseHTML('<aside id="reach"></aside>');
  const panel = document.getElementById("reach");
  const item = domainReach(new URL("https://www.suda.edu.cn"));
  assert.deepEqual(item.lastMatch, {
    month: 9,
    count: 1,
    tier: 1000000,
    host: "gsas.yjs.suda.edu.cn",
  });
  showReach(document, item, false);
  assert.match(panel.textContent, /这里列出的是子域名/);
  assert.equal(panel.querySelector(".reach-case"), null);
  showReach(document, domainReach(new URL("https://36kr.com")), false);
  assert.equal(panel.querySelector(".reach-history"), null);
});
test("the missing-data panel separates annual, monthly and absent groups", () => {
  const { document } = parseHTML('<section id="recovery-study"></section>');
  setupRecovery(document);
  const root = document.querySelector("section");
  assert.match(root.textContent, /216 个政府门户/);
  const selector = root.querySelector("select");
  for (const [index, pattern] of [
    [1, /13 个站/],
    [2, /21 个站/],
    [3, /6 个站/],
    [4, /163 个站/],
  ]) {
    selector.options[index].selected = true;
    selector.dispatchEvent(new document.defaultView.Event("change"));
    assert.match(root.textContent, pattern);
  }
  assert.match(root.textContent, /中位误差更大/);
});
test("an annual disclosure replaces both host variants even with stale D1 values", async () => {
  for (const r of reports) {
    const key = r.host.replace(/^www\./, "");
    assert.equal(snapshot.forecasts[key], undefined);
    assert.equal(
      annualIndex().filter((v) => v.site === r.site && v.year === r.year)
        .length,
      1,
    );
    for (const h of [key, "www." + key]) {
      const url = new URL("https://" + h);
      const db = {
        prepare: () => ({
          bind: () => ({ all: async () => ({ results: [{ ...r, pv: 1 }] }) }),
        }),
      };
      const reply = await annualReportFor(db, url);
      assert.equal(reply.facts[0].value, r.pv);
      assert.equal(reply.sourceUrl, r.url);
      assert.equal(profileFor(url, reply).forecast, undefined);
      assert.equal(profileFor(url, null).forecast, undefined);
    }
  }
});
