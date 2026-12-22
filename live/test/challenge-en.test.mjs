import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { parseHTML } from "linkedom";
import { setupChallenge } from "../src/challenge.js";
import { pageviewSnapshot } from "../src/server/estimates.js";

const html = readFileSync(
  new URL("../src/challenge.en.html", import.meta.url),
  "utf8",
);
const flush = () => new Promise((resolve) => setImmediate(resolve));
const snapshotFor = (host) => pageviewSnapshot(new URL("https://" + host));

function fixture(hash = "", load = snapshotFor) {
  const { document, window } = parseHTML(html);
  const requests = [];
  const copies = [];
  document.location = { hash };
  setupChallenge(
    document,
    async (host) => {
      requests.push(host);
      return load(host);
    },
    { writeText: async (text) => copies.push(text) },
  );
  const get = (id) => document.getElementById(id);
  const submit = (id) =>
    get(id).dispatchEvent(new window.Event("submit", { cancelable: true }));
  const lookup = async (host = get("domain").value) => {
    get("domain").value = host;
    submit("lookup");
    await flush();
  };
  const score = (value) => {
    get("actual").value = value;
    get("match").checked = true;
    submit("measure");
  };
  return { document, get, requests, copies, lookup, score };
}

test("a checker link can suggest a public hostname but never run a lookup", async () => {
  for (const host of [
    "localhost",
    "127.0.0.1",
    "site.com/post",
    "site.com/?token=private",
    "https://user:password@site.com/",
  ]) {
    const { get, requests } = fixture("#domain=" + encodeURIComponent(host));
    assert.equal(get("domain").value, "");
    assert.deepEqual(requests, []);
  }
  const { get, lookup, requests, document } = fixture(
    "#domain=BLOG.DIQIGAN.cn",
  );
  assert.equal(
    document.querySelector('[data-language="zh-CN"]').getAttribute("href"),
    "/challenge",
  );
  assert.equal(get("domain").value, "blog.diqigan.cn");
  assert.deepEqual(requests, []);
  await lookup();
  assert.deepEqual(requests, ["blog.diqigan.cn"]);
  assert.match(
    get("period").textContent,
    /Calendar month · 2026-11-01 – 2026-11-30/,
  );
  assert.match(get("point").textContent, /Estimate 3,269 PV/);
  assert.match(get("scope").textContent, /this host only/);
});

test("English feedback keeps the count, domain and exact ratio private", async () => {
  const { get, lookup, score, requests, copies } = fixture();
  await lookup("blog.diqigan.cn");
  score("4,176");
  assert.match(get("outcome").textContent, /Underestimate.*within the range/);
  assert.match(get("explanation").textContent, /1\.277×.*below 1\.8×/);
  get("copy").click();
  await flush();
  assert.equal(get("copied").textContent, "Redacted summary copied");
  assert.equal(copies[0], get("summary").value);
  assert.match(copies[0], /Underestimate.*Error < 1\.8×/);
  assert.doesNotMatch(
    copies[0],
    /4176|4,176|3269|3,269|1\.277|diqigan|https|\p{Script=Han}/u,
  );
  assert.deepEqual(requests, ["blog.diqigan.cn"]);
  score("0");
  assert.match(get("outcome").textContent, /Overestimate.*outside the range/);
  assert.match(get("explanation").textContent, /zero/);
  score("-1");
  assert.match(get("input-error").textContent, /whole number/);
  assert.equal(get("summary").value, "");
});

test("rolling periods, measured counts and unavailable domains are localized", async () => {
  const { get, lookup, score } = fixture();
  await lookup("v2ex.com");
  get("scenarios").lastElementChild.click();
  assert.match(get("period").textContent, /Rolling 30 days/);
  score("1000000");
  assert.match(get("summary").value, /Range only · No ratio/);
  await lookup("pengs.top");
  assert.equal(get("actual").value, "");
  assert.equal(get("measure").hidden, true);
  assert.match(get("point").textContent, /Public count 2,301/);
  assert.match(get("bounds").textContent, /Umami · pengs.top, www.pengs.top/);
  assert.doesNotMatch(get("snapshot").textContent, /\p{Script=Han}/u);
  await lookup("unknown-traffic-blog-001.cn");
  assert.match(get("context").textContent, /outside the historical snapshot/);
  assert.equal(get("measure").hidden, true);
});

test("URL validation and server errors stay in English", async () => {
  const { get, lookup, requests } = fixture("", () => {
    throw new Error("请稍后重试");
  });
  await lookup("site.com/?token=private");
  assert.match(get("message").textContent, /public domain/);
  assert.deepEqual(requests, []);
  await lookup("site.com");
  assert.match(get("message").textContent, /Could not load/);
  assert.equal(get("snapshot").hidden, true);
});
