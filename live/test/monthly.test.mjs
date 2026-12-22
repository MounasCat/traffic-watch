import assert from "node:assert/strict";
import test from "node:test";
import { parseHTML } from "linkedom";
import { setupMonths } from "../src/month-view.js";
import { domainReach } from "../src/reach.js";
import { showReach } from "../src/reach-view.js";
import { disclosureReport, evidenceFor } from "../src/disclosures.js";
const url = (h) => new URL("https://" + h);
test("monthly figures belong to the exact tracked site, without mirrors or school parents", () => {
  const row = disclosureReport(url("hoa.moe"));
  assert.equal(row.facts[0].value, "78,147");
  assert.match(row.note, /学生运营/);
  assert.equal(disclosureReport(url("www.pengs.top")).facts[0].value, "2,301");
  assert.equal(disclosureReport(url("www.laneljc.cn")).facts[0].value, "267");
  for (const h of [
    "laneljc.cn",
    "www.hoa.moe",
    "blog.pengs.top",
    "hoa.moe?a=1",
    "hoa.moe/course",
    "preview.lailai.one",
  ])
    assert.equal(disclosureReport(url(h)), null);
  assert.equal(evidenceFor(url("www.m18.com")).length, 8);
  assert.match(disclosureReport(url("sogua.com")).facts[0].value, /^约/);
});
test("China-only references are explicitly descriptive and suppressed on measured sites", () => {
  const { document } = parseHTML('<div id="reach"></div>');
  const box = document.querySelector("#reach");
  const school = domainReach(url("www.chzu.edu.cn"));
  assert.equal(school.sample.length, 9);
  showReach(document, school, false);
  assert.match(box.textContent, /参考网站的实测/);
  assert.equal(domainReach(url("chzu.edu.cn")), null);
  showReach(document, domainReach(url("hoa.moe")), true);
  assert.equal(box.querySelectorAll(".reach-case").length, 0);
  const r = domainReach(url("gxust.edu.cn"));
  assert.equal(r.scenarios[0].cnMonths, 6);
  assert.equal(r.scenarios[0].estimate, undefined);
});
test("blind, assisted and time-based evaluations remain distinct", () => {
  const { document, window } = parseHTML(
    '<section id="cn-months-study"></section>',
  );
  setupMonths(document);
  const select = document.querySelector("#month-group");
  const root = document.querySelector("#cn-months-study");
  assert.match(root.textContent, /事后检验/);
  assert.match(root.textContent, /10 \/ 12/);
  assert.match(root.textContent, /4\.755 倍/);
  assert.match(root.textContent, /从 9 条变为 10 条/);
  assert.match(root.textContent, /仅 1 站的估值改变/);
  assert.match(root.textContent, /公开值 560 PV，估算 988 PV/);
  assert.match(root.textContent, /旧版 1,221 PV/);
  assert.match(root.textContent, /48 个内容页、3 个父目录/);
  assert.match(root.textContent, /几何平均/);
  const example = document.querySelector("#month-example");
  example.querySelector('option[value="0"]').selected = true;
  example.dispatchEvent(new window.Event("change"));
  assert.doesNotMatch(root.textContent, /48 个内容页/);
  for (const [key, re] of [
    ["eligible", /8 \/ 8/],
    ["earlier", /17 \/ 21/],
    ["dwell", /62 \/ 62/],
    ["blind", /11 站/],
    ["cold", /78,147 PV/],
    ["assisted", /平均会话时长/],
    ["previous", /上月合计/],
    ["commercial", /麦考林|m18.com/],
  ]) {
    select.querySelector(`option[value="${key}"]`).selected = true;
    select.dispatchEvent(new window.Event("change"));
    assert.match(root.textContent, re);
    assert.doesNotMatch(root.textContent, /undefined|NaN/);
  }
});
test("independent content site estimates require the exact host and yield to measurements", () => {
  const { document } = parseHTML('<div id="reach"></div>');
  const el = document.querySelector("#reach");
  const hit = domainReach(url("blog.diqigan.cn"));
  assert.equal(hit.sitemap.pages, 143);
  assert.equal(hit.sitemap.estimate, 3269);
  assert.equal(domainReach(url("blog.diqigan.cn/help")), null);
  showReach(document, hit, false);
  assert.match(el.textContent, /524 – 11,862 PV/);
  showReach(document, hit, true);
  assert.doesNotMatch(el.textContent, /3,269/);
});
