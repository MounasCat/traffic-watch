import assert from "node:assert/strict";
import test from "node:test";
import { parseHTML } from "linkedom";
import { monthlyHistory } from "../src/monthly-history.js";
import { pageviewSnapshot } from "../src/server/estimates.js";
import { domainReach } from "../src/reach.js";
import { showReach } from "../src/reach-view.js";
import { challengeText } from "../src/challenge-text.js";
import prior from "../src/data/prior-month.json" with { type: "json" };
import counters from "../src/data/cn-verified.json" with { type: "json" };
import { historyRows } from "../src/history-export.js";
import { factText } from "../src/dashboard/labels.js";

const site = (host) => new URL("https://" + host);
test("verified counters displace older sitemap illustrations on the exact hostname only", () => {
  assert.equal(counters.rows.length, 37);
  for (const row of counters.rows) {
    const h = row.host;
    const archive = monthlyHistory(site(h), row.period);
    assert.equal(archive.months[0].value, row.monthlyPv);
    assert.deepEqual(archive.hosts, [h]);
    assert.equal(archive.source, "Umami");
    assert.equal(archive.timeZone, "Asia/Shanghai");
    assert.equal(archive.months[0].sourceUrl, row.url);
    if (row.period === "2026-11") {
      const value = pageviewSnapshot(site(h));
      assert.deepEqual(value.estimates, []);
      assert.equal(value.observation.value, row.monthlyPv);
      assert.equal(domainReach(site(h))?.sitemap, undefined);
    }
    assert.equal(monthlyHistory(site("www." + h)).status, "unavailable");
  }
  assert.equal(domainReach(site("imsuk.cn")), null);
});

test("an October forecast never becomes a new archive observation or an alias estimate", () => {
  assert.equal(Object.keys(prior).length, 6);
  for (const [h, expected] of Object.entries(prior)) {
    const data = pageviewSnapshot(site(h));
    assert.equal(data.status, "estimated");
    assert.equal(data.observation, null);
    const [row] = data.estimates;
    assert.equal(row.basis, "prior-month");
    assert.equal(row.model, "prior-weekday");
    assert.equal(row.sourceUrl, expected.source);
    assert.equal(row.value, expected.estimate);
    assert.ok(row.low <= row.value && row.value <= row.high);
    assert.equal(
      monthlyHistory(site(h), "2026-10").months[0].value,
      expected.priorPv,
    );
    assert.equal(monthlyHistory(site(h), "2026-11").reason, "month-missing");
    assert.equal(domainReach(site(h + "/post")), null);
    assert.equal(
      domainReach(site(h.startsWith("www.") ? h.slice(4) : "www." + h))?.prior,
      undefined,
    );
    const { document } = parseHTML('<div id="reach"></div>');
    showReach(document, domainReach(site(h)), true);
    assert.match(document.querySelector("#reach").textContent, /上月计数估算/);
    assert.equal(document.querySelector("#reach a").href, expected.source);
    for (const language of ["en", "zh-CN"]) {
      const copy = challengeText(language);
      assert.doesNotMatch(
        copy.estimateNote(row),
        /undefined|[Ss]itemap|站点地图/,
      );
    }
  }
  assert.equal(pageviewSnapshot(site("blog.z2m.store")).estimates.length, 0);
});
test("portals use the publisher's scope without projecting other hosts, years or gaps", () => {
  const hk = monthlyHistory(site("www.gov.hk"));
  assert.equal(hk.months.length, 129);
  assert.equal(hk.months.at(-1).month, "2026-09");
  assert.equal(hk.months[0].month, "2016-01");
  assert.match(hk.attribution, /Digital Policy Office/);
  const tw = monthlyHistory(site("www.moi.gov.tw"));
  assert.equal(tw.months.length, 12);
  assert.equal(tw.months[0].value, 653340);
  assert.equal(tw.months.at(-1).value, 679114);
  assert.match(tw.attribution, /Open Government Data License/);
  assert.equal(historyRows(tw)[0].length, historyRows(tw)[1].length);
  assert.equal(
    monthlyHistory(site("www.moi.gov.tw"), "2026-11").reason,
    "month-missing",
  );
  for (const h of [
    "gov.hk",
    "moi.gov.tw",
    "other.gov.hk",
    "www.moi.gov.tw/entry",
  ]) {
    assert.equal(monthlyHistory(site(h)).status, "unavailable");
  }
  assert.equal(
    factText(
      { label: "门户月度 PV", value: 123, unit: "2025-12" },
      "disclosure",
    )[0],
    "Monthly portal PV",
  );
});
