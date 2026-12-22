import assert from "node:assert/strict";
import test from "node:test";
import { parseHTML } from "linkedom";
import { communityReport } from "../src/cn-sites.js";
import { setupSiteStudy, showSiteCheck } from "../src/cn-sites-view.js";
import { selectReports } from "../src/report-order.js";

const query = (h) => communityReport(new URL("https://" + h));
test("forum snapshots are not full-site PV or parent-domain measurements", () => {
  const r = query("forum.cocos.org");
  assert.equal(r.metric, "forum-counts");
  assert.deepEqual(
    r.facts.map((f) => f.value),
    [1846, 153, 148610],
  );
  assert.deepEqual(r.points, []);
  assert.match(r.note, /不能当作全站/);
  assert.equal(
    selectReports({}, [r, { source: "direct", metric: "pageviews" }]).source,
    "direct",
  );
  for (const h of [
    "cocos.org",
    "forum.cocos.org/next",
    "forum.cocos.org?x=1",
    "forum.cocos.org.evil.cn",
    "a@forum.cocos.org",
    "forum.cocos.org:8080",
    "pingkai.cn",
    "nju.edu.cn",
  ])
    assert.equal(query(h), null);
  assert.deepEqual(
    query("pingkai.cn/tidbcommunity/forum").facts,
    query("asktug.com").facts,
  );
  assert.match(query("forum.nju-aia.com").note, /仅限学生协会/);
});
test("study keeps school years, older topics and company PV distinct", () => {
  const { document } = parseHTML(
    '<section id="cn-sites-study"></section><aside id="cn-site-check"></aside>',
  );
  setupSiteStudy(document);
  const s = document.querySelector("#cn-sites-group"),
    el = document.querySelector("section");
  assert.match(el.textContent, /1.208 倍/);
  for (const [key, re] of [
    ["business", /1.766 倍/],
    ["prior", /有 4 站/],
    ["campus", /1.132 倍/],
    ["december", /1.114 倍/],
  ]) {
    Array.from(s.options).find((o) => o.value === key).selected = true;
    s.dispatchEvent(new document.defaultView.Event("change"));
    assert.match(el.textContent, re);
    assert.doesNotMatch(el.textContent, /NaN|undefined/);
  }
  const card = document.querySelector("aside");
  const show = (h) =>
    showSiteCheck(document, new URL("https://" + h), query(h));
  show("forum.cocos.org");
  assert.match(card.textContent, /148,610/);
  show("xxgk.usst.edu.cn");
  assert.match(card.textContent, /3,675人次/);
  show("www.gzhu.edu.cn");
  assert.match(card.textContent, /4,767,705次/);
  for (const h of [
    "gzhu.edu.cn/other",
    "other.gzhu.edu.cn",
    "forum.nju-aia.com",
    "example.org",
  ]) {
    show(h);
    assert.ok(card.hidden);
    assert.equal(card.textContent, "");
  }
});
