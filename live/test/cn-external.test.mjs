import assert from "node:assert/strict";
import test from "node:test";
import { parseHTML } from "linkedom";

import external from "../src/data/cn-external.json" with { type: "json" };
import { disclosureReport, evidenceFor } from "../src/disclosures.js";
import { setupMonths } from "../src/month-view.js";
import { pageviewSnapshot } from "../src/server/estimates.js";

const url = (host) => new URL("https://" + host);

test("new public monthly counts are observations, never original or candidate estimates", () => {
  for (const row of external.rows) {
    const site = url(row.host);
    assert.deepEqual(row.hosts, [row.host]);
    assert.ok(
      evidenceFor(site).some(
        (r) => r.period === row.period && r.monthlyPv === row.monthlyPv,
      ),
    );
    if (row.period !== "2026-11") continue;
    const result = pageviewSnapshot(site);
    assert.equal(result.status, "measured");
    assert.equal(result.observation.value, row.monthlyPv);
    assert.deepEqual(result.estimates, []);
    assert.equal(result.observation.sourceUrl, row.url);
    assert.deepEqual(result.observation.hosts, [row.host]);
  }

  assert.equal(
    pageviewSnapshot(url("lilith.xtower.site")).observation.value,
    34787,
  );
  for (const wrong of [
    "xtower.site",
    "www.lilith.xtower.site",
    "lilith.xtower.site/songs",
    "lilith.xtower.site?other=1",
    "wutongyu.site",
    "moecard.app",
  ])
    assert.equal(disclosureReport(url(wrong)), null);

  const product = url("www.moecard.app");
  assert.equal(disclosureReport(product).facts[0].unit, "2026-10");
  assert.match(disclosureReport(product).facts[0].label, /不含应用/);
  assert.equal(pageviewSnapshot(product).observation, null);
});

test("independent comparison reports losses, missing estimates and repeat months separately", () => {
  const { document, window } = parseHTML(
    '<section id="cn-months-study"></section>',
  );
  setupMonths(document);
  const select = document.querySelector("#month-group");
  const root = document.querySelector("#cn-months-study");
  function choose(key) {
    select.querySelector('option[value="' + key + '"]').selected = true;
    select.dispatchEvent(new window.Event("change"));
    assert.doesNotMatch(root.textContent, /undefined|NaN/);
  }
  choose("external");
  assert.match(root.textContent, /12 个新站中 9 站可试算/);
  assert.match(root.textContent, /2 \/ 9/);
  assert.match(root.textContent, /保留原版/);
  assert.match(root.textContent, /lilith.xtower.site/);
  assert.match(root.textContent, /原版误差 123\.358 倍/);
  assert.match(root.textContent, /公开值 34,787 PV，候选估算 279 PV/);
  choose("externalPrevious");
  assert.match(root.textContent, /相邻的完整月份/);
  assert.doesNotMatch(root.textContent, /候选误差/);
  choose("structure");
  assert.match(root.textContent, /10 \/ 12/);
});
