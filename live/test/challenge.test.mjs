import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { parseHTML } from "linkedom";
import { setupChallenge } from "../src/challenge.js";
import { fetchSnapshot } from "../src/challenge-fetch.js";
import {
  compareViews,
  parseViews,
  publicHost,
} from "../src/challenge-score.js";
import { pageviewSnapshot } from "../src/server/estimates.js";

const html = readFileSync(
  new URL("../src/challenge.html", import.meta.url),
  "utf8",
);
const snapshotFor = (host) => pageviewSnapshot(new URL("https://" + host));

function fixture(load = snapshotFor) {
  const { document, window } = parseHTML(html);
  const requests = [],
    copies = [];
  setupChallenge(
    document,
    async (host) => {
      requests.push(host);
      return load(host);
    },
    { writeText: async (text) => copies.push(text) },
  );
  const get = (id) => document.getElementById(id);
  const trigger = (id, type = "submit") =>
    get(id).dispatchEvent(new window.Event(type, { cancelable: true }));
  const lookup = async (host) => {
    get("domain").value = host;
    trigger("lookup");
    await new Promise((resolve) => setImmediate(resolve));
  };
  return { get, trigger, requests, copies, lookup };
}

test("the request adapter only needs a public homepage hostname", async () => {
  const host = publicHost("https://BLOG.DIQIGAN.cn/");
  assert.equal(host, "blog.diqigan.cn");
  for (const input of [
    "localhost",
    "site.com/post",
    "https://user:secret@example.com",
    "a.org#fragment",
    "b.org/?token=private",
    "127.0.0.1",
  ]) {
    assert.throws(() => publicHost(input));
  }
  const response = await fetchSnapshot(host, async (...args) => {
    assert.deepEqual(args, ["/api/v1/estimates?url=blog.diqigan.cn"]);
    return Response.json({ apiVersion: "v1", data: snapshotFor(host) });
  });
  assert.deepEqual(response, snapshotFor(host));
  await assert.rejects(
    fetchSnapshot(host, async () =>
      Response.json({ error: { message: "请稍后重试" } }, { status: 429 }),
    ),
    /请稍后重试/,
  );
  await assert.rejects(
    fetchSnapshot(
      host,
      async () => new Response("upstream unavailable", { status: 502 }),
    ),
    /无法读取快照/,
  );
});

test("counts are safe integers, and missing data is never treated as zero", () => {
  for (const input of [
    "",
    " ",
    "-1",
    "1.2",
    "1e3",
    "12,34",
    "0x10",
    "9007199254740992",
  ]) {
    assert.throws(() => parseViews(input));
  }
  assert.equal(parseViews("0"), 0);
  assert.equal(parseViews(" 123,456,789 "), 123456789);
});

test("score uses a strict threshold before rounding, keeps bounds inclusive and skips zero divisors", () => {
  const row = { value: 90, low: 50, high: 140 };
  assert.deepEqual(compareViews(row, 50), {
    inside: true,
    direction: "高估",
    factor: 1.8,
    hit: false,
  });
  assert.equal(compareViews(row, 140).inside, true);
  assert.equal(compareViews(row, 141).inside, false);
  assert.equal(compareViews(row, 90).direction, "相符");
  assert.equal(compareViews(row, 160).direction, "低估");
  assert.equal(compareViews({ ...row, value: 17999 }, 10000).hit, true);
  assert.equal(compareViews({ ...row, value: 10000 }, 18000).hit, false);
  assert.equal(compareViews(row, 0).factor, null);
  assert.equal(compareViews({ ...row, value: 0 }, 20).hit, null);
  assert.deepEqual(compareViews({ ...row, value: null }, 75), {
    inside: true,
    direction: null,
    factor: null,
    hit: null,
  });
});

test("a count is compared only after scope confirmation and stays out of requests and feedback", async () => {
  const { get, lookup, trigger, requests, copies } = fixture();
  await lookup("https://blog.diqigan.cn/");
  assert.match(get("point").textContent, /3,269 PV/);
  assert.match(get("period").textContent, /2026-11-01 至 2026-11-30/);
  assert.equal(get("measure").hidden, false);
  get("actual").value = "4176";
  trigger("measure");
  assert.equal(get("comparison").hidden, true);
  get("match").checked = true;
  trigger("measure");
  assert.equal(get("comparison").hidden, false);
  assert.match(get("outcome").textContent, /低估.*区间内/);
  assert.match(get("explanation").textContent, /1\.277/);
  get("copy").click();
  assert.equal(copies[0], get("summary").value);
  assert.match(copies[0], /低估.*1\.8 倍/);
  assert.doesNotMatch(
    copies[0],
    /4176|4,176|3269|3,269|1\.277|diqigan|https|sitemap/,
  );
  assert.deepEqual(requests, ["blog.diqigan.cn"]);
  trigger("actual", "input");
  assert.equal(get("comparison").hidden, true);
  assert.equal(get("summary").value, "");
  get("reset").click();
  assert.equal(get("actual").value, "");
  assert.equal(get("snapshot").hidden, true);
});

test("changing periods erases the previous truth and cannot expose a hidden point", async () => {
  const { get, lookup, trigger } = fixture();
  await lookup("v2ex.com");
  assert.match(get("period").textContent, /自然月/);
  get("actual").value = "78888";
  get("match").checked = true;
  trigger("measure");
  get("scenarios").lastElementChild.click();
  assert.match(get("period").textContent, /滚动 30 天/);
  assert.match(get("point").textContent, /仅提供参考区间/);
  assert.equal(get("actual").value, "");
  assert.equal(get("match").checked, false);
  assert.equal(get("summary").value, "");
  get("match").checked = true;
  get("actual").value = "1000000";
  trigger("measure");
  assert.match(get("summary").value, /滚动 30 天.*仅有区间.*未计算倍数/s);
  assert.doesNotMatch(get("outcome").textContent, /高估|低估/);
});

test("public measurements, unpublished domains and invalid queries cannot score", async () => {
  const { get, lookup, requests } = fixture();
  await lookup("pengs.top");
  assert.match(get("point").textContent, /公开计数 2,301/);
  assert.match(get("bounds").textContent, /www\.pengs\.top/);
  assert.equal(get("measure").hidden, true);
  await lookup("unknown-traffic-blog-001.cn");
  assert.equal(get("measure").hidden, true);
  assert.match(get("context").textContent, /未收录/);
  assert.equal(get("source").hasAttribute("href"), false);
  await lookup("a.com/?token=private");
  assert.equal(get("snapshot").hidden, true);
  assert.deepEqual(requests, ["pengs.top", "unknown-traffic-blog-001.cn"]);
});

test("late responses cannot replace a newer snapshot", async () => {
  const delayed = Promise.withResolvers();
  const { get, lookup } = fixture((host) =>
    host === "pengs.top" ? delayed.promise : snapshotFor(host),
  );
  await lookup("pengs.top");
  await lookup("blog.diqigan.cn");
  delayed.resolve(snapshotFor("pengs.top"));
  await new Promise((resolve) => setImmediate(resolve));
  assert.equal(get("target").textContent, "blog.diqigan.cn");
  assert.equal(get("measure").hidden, false);
});
