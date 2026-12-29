import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import test from "node:test";
import { setImmediate } from "node:timers/promises";
import { runInNewContext } from "node:vm";
import { parseHTML } from "linkedom";
import worker from "../dist/server/index.js";
import { actionCounter } from "../src/quiz/metrics.js";
import { installCaseSharing } from "../src/blind/sharing.js";

const origin = "https://watch.example.org";
const DB = { prepare: () => ({ bind: () => ({ run: async () => ({}) }) }) };
const get = (path) =>
  worker.fetch(new Request(origin + path), { DB }, { waitUntil() {} });

for (const lang of ["en", "zh-CN"]) {
  test(lang + " checker uses no network or browser storage", async () => {
    const path = lang === "en" ? "/en/blind" : "/blind";
    const page = await get(path);
    const csp = page.headers.get("content-security-policy");
    assert.match(csp, /form-action 'none'/);
    assert.doesNotMatch(csp, /unsafe-inline/);
    const { document } = parseHTML(await page.text());
    const code = await (await get("/blind.js")).text();
    const one = (id) => document.getElementById(id);
    const submit = { preventDefault() {} };
    const calls = [];
    // The hosted calculator runs the portable script, with no window storage
    // and with a different browser language to catch accidental redirects.
    const runtime = {
      document,
      navigator: { language: lang === "en" ? "zh" : "en" },
      fetch: (...args) => calls.push(args),
    };
    runInNewContext(code, runtime, { timeout: 3000 });
    assert.equal(document.documentElement.lang, lang);
    assert.equal(one("domain").textContent, "foldcraftlauncher.cn");
    assert.equal(one("estimate").textContent, "101");
    assert.equal(one("factor").textContent, "2,041.73×");
    one("publisher").onclick();
    assert.equal(one("factor").textContent, "1.15×");
    assert.equal(one("researchHits").textContent, "27/45");
    assert.equal(one("nestedHits").textContent, "24/45");
    one("homeOnly").onclick();
    assert.equal(one("baseHits").textContent, "15/45");
    assert.equal(one("cadenceHits").textContent, "17/45");
    assert.equal(one("researchHits").textContent, "19/45");
    assert.equal(one("nestedHits").textContent, "19/45");
    assert.equal(
      one("nestedLabel").textContent,
      lang === "en" ? "Both" : "组合",
    );
    one("holdSites").onclick();
    assert.equal(one("nested").hidden, false);
    assert.equal(one("baseHits").textContent, "14/45");
    assert.equal(one("nestedHits").textContent, "20/45");
    one("filedSites").onclick();
    assert.equal(one("researchHits").textContent, "7/9");
    assert.equal(one("nestedHits").textContent, "6/9");
    one("unmappedSites").onclick();
    assert.equal(one("nestedHits").textContent, "3/6");
    one("asCollected").onclick();
    assert.equal(one("allSites").getAttribute("aria-pressed"), "true");
    assert.equal(one("unmappedSites").hidden, true);
    assert.equal(one("researchHits").textContent, "30/45");
    assert.equal(one("factor").textContent, "1.15×");
    one("holdSites").onclick();
    assert.equal(one("nested").hidden, true);
    assert.equal(one("researchHits").textContent, "30/45");
    one("filedSites").onclick();
    assert.equal(one("baseHits").textContent, "5/9");
    assert.equal(one("researchHits").textContent, "6/9");
    one("smallSites").onclick();
    assert.equal(one("researchHits").textContent, "16/21");
    one("laterSites").onclick();
    one("cutoff").value = "179";
    one("cutoff").oninput();
    assert.equal(one("cutoffLabel").textContent, "1.79×");
    assert.equal(one("researchHits").textContent, "4/9");
    one("holdSources").onclick();
    assert.equal(one("nestedHits").textContent, "3/9");
    one("resetCutoff").onclick();
    assert.equal(one("researchHits").textContent, "6/9");
    assert.equal(one("factor").textContent, "1.15×");
    const publicSource = one("source").getAttribute("href");
    one("pv").oninput();
    assert.equal(one("score").hidden, true);
    assert.notEqual(one("source").getAttribute("href"), publicSource);
    assert.doesNotMatch(one("context").textContent, /公开案例|Public example/);
    one("abstain").onclick();
    assert.equal(one("compare").hidden, true);
    assert.equal(one("pv").value, "");
    one("host").value = "dorck.cn";
    one("lookup").onsubmit(submit);
    assert.match(one("source").getAttribute("href"), /\/small-snapshot\.json$/);
    one("host").value = "b.ncii.cn";
    one("lookup").onsubmit(submit);
    assert.equal(one("linkStudy").hidden, false);
    assert.match(one("homeLinks").textContent, /1,606/);
    one("host").value = "blog.aiheadn.cn";
    one("lookup").onsubmit(submit);
    assert.equal(one("inventoryStudy").hidden, false);
    assert.match(one("inventoryNote").textContent, /26/);
    assert.match(one("inventory").textContent, /1,199/);
    assert.match(one("inventory").href, /cold-inventory-owners[.]json$/);
    one("host").value = "b.ncii.cn";
    one("lookup").onsubmit(submit);
    assert.equal(one("inventoryStudy").hidden, true);
    assert.equal(one("inventory").hasAttribute("href"), false);
    assert.equal(one("inventoryNote").textContent, "");
    one("linkStudy").open = true;
    one("pv").value = "1474";
    one("check").onsubmit(submit);
    assert.equal(one("factor").textContent, "1.00×");
    one("host").value = "https://AMEOW.XYZ./";
    one("lookup").onsubmit(submit);
    assert.equal(one("estimate").textContent, "2,477");
    assert.match(one("activity").textContent, /2,437/);
    assert.equal(one("linkStudy").hidden, true);
    assert.equal(one("linkStudy").open, false);
    assert.equal(one("homeLinks").textContent, "");
    assert.equal(one("homeLinks").hasAttribute("href"), false);
    assert.equal(one("study").hidden, false);
    assert.equal(one("pv").value, "");
    one("pv").value = "2,477";
    one("check").onsubmit(submit);
    assert.equal(one("factor").textContent, "1.00×");
    one("pv").value = "0";
    one("check").onsubmit(submit);
    assert.equal(one("factor").textContent, "—");
    one("host").value = "https://secret@host.example.org/";
    one("lookup").onsubmit(submit);
    assert.equal(one("result").hidden, true);
    assert.equal(one("pv").value, "");
    assert.equal(one("command").textContent, "");
    assert.equal(one("activity").textContent, "");
    assert.equal(one("study").hidden, true);
    one("host").value = "unknown.example.org";
    one("lookup").onsubmit(submit);
    assert.equal(one("compare").hidden, true);
    assert.equal(one("source").hasAttribute("href"), false);
    assert.match(one("command").textContent, /unknown\.example\.org/);
    assert.equal(one("localImport").hidden, false);
    assert.match(one("command").textContent, /--save-json estimate\.json/);
    const receipt = {
      client: "40.0.0",
      version: "v37",
      model: "structure-only",
      host: "unknown.example.org",
      month: "2026-11",
      basis: "homepage",
      estimate: 500,
      low: 200,
      high: 1000,
      source: "https://untrusted.example.org/",
    };
    const readFile = (text, size = 240) =>
      one("localFile").onchange({ target: { files: [{ size, text }] } });
    const importPoint = (data) => readFile(async () => JSON.stringify(data));
    for (const invalid of [
      { host: "different.example.org" },
      { client: "untrusted" },
      { month: "2026-10" },
      { model: "unknown" },
      { high: 300 },
      { low: -1 },
      { estimate: 500.5 },
      { basis: "<script>" },
    ]) {
      await importPoint({ ...receipt, ...invalid });
      assert.ok(one("importStatus").textContent);
      assert.equal(one("compare").hidden, true);
    }
    await readFile(async () => JSON.stringify(receipt), 16385);
    assert.equal(one("compare").hidden, true);
    await importPoint({
      ...receipt,
      client: "41.0.0",
      canonicalHostMismatch: true,
      inventoryCheck: { estimate: 1 },
    });
    assert.match(one("note").textContent, /canonical URL|规范网址/);
    assert.equal(one("inventoryStudy").hidden, true);
    one("lookup").onsubmit(submit);
    await importPoint(receipt);
    assert.equal(one("estimate").textContent, "500");
    assert.match(one("status").textContent, /Local calculation|本机重算/);
    assert.equal(one("source").hasAttribute("href"), false);
    assert.equal(one("source").hidden, true);
    assert.equal(one("compare").hidden, false);
    one("pv").value = "900";
    one("check").onsubmit(submit);
    assert.equal(one("factor").textContent, "1.80×");
    assert.equal(one("score").dataset.hit, "no");
    one("lookup").onsubmit(submit);
    let resolveReceipt;
    const pending = readFile(
      () => new Promise((resolve) => (resolveReceipt = resolve)),
    );
    one("publisher").onclick();
    resolveReceipt(JSON.stringify(receipt));
    await pending;
    await importPoint({ ...receipt, host: "www.gcoulu.cn" });
    assert.equal(one("estimate").textContent, "2,316");
    assert.equal(one("source").hidden, false);
    one("abstain").onclick();
    await importPoint({ ...receipt, host: "catsmind.cn" });
    assert.equal(one("localImport").hidden, true);
    assert.equal(one("compare").hidden, true);
    assert.equal(runInNewContext("ratio(5,9).hit", runtime), false);
    assert.equal(runInNewContext("ratio(17999,10000).hit", runtime), true);
    assert.equal(runInNewContext("ratio(5,0).hit", runtime), null);

    one("publisher").onclick();
    const csv = decodeURIComponent(
      one("template").getAttribute("href").split(",").at(-1),
    )
      .replaceAll(/-11-\d\d,/g, (line) => line + "12")
      .replace("2026-11,", "2026-11,360");
    runtime.csv = csv;
    assert.equal(runInNewContext("daily(csv).total", runtime), 360);
    const upload = (text) =>
      one("csv").onchange({ target: { files: [{ size: 512, text }] } });
    await upload(async () => csv);
    await setImmediate();
    assert.equal(one("pv").value, "360", one("fileStatus").textContent);
    assert.notEqual(one("source").getAttribute("href"), publicSource);
    for (const invalid of [
      csv.replace("360", "361"),
      csv.replace("-11-10", "-11-09"),
      csv.replace(",12", ",=7"),
    ]) {
      await upload(async () => invalid);
      await setImmediate();
      assert.equal(one("pv").value, "");
      assert.equal(one("score").hidden, true);
    }
    let done;
    const delayed = upload(() => new Promise((r) => (done = r)));
    one("download").onclick();
    done(csv);
    await delayed;
    await setImmediate();
    assert.equal(one("pv").value, "206,215");
    one("host").oninput();
    assert.equal(one("domain").textContent, "");
    assert.equal(one("pv").value, "");
    assert.equal(one("factor").textContent, "");
    assert.deepEqual(calls, []);
  });
}

test("the checker is downloadable without hosted scripts or referrer tracking", async () => {
  const path = "/traffic-watch-check-v40.html";
  const asset = await get(path);
  assert.match(
    asset.headers.get("content-disposition"),
    /attachment; filename="traffic-watch-check-v40.html"/,
  );
  assert.equal(asset.headers.get("x-robots-tag"), "noindex");
  const raw = await asset.text();
  const current = await get("/traffic-watch-check-url.html");
  assert.equal(
    current.headers.get("content-disposition"),
    'attachment; filename="traffic-watch-check-url.html"',
  );
  assert.equal(await current.text(), raw);
  assert.match(raw, /connect-src 'none'/);
  assert.doesNotMatch(raw, /unsafe-inline|\{\{(?:style|script)Hash\}\}/);
  assert.doesNotMatch(raw, /<script[^>]+src=|blind-metrics|<link /);
  assert.equal(
    (await worker.fetch(new Request(origin + path, { method: "HEAD" }), { DB }))
      .body,
    null,
  );
  const { document } = parseHTML(raw);
  const policy = document.querySelector("meta[http-equiv]").content;
  for (const selector of ["style", "script:not([type])"]) {
    const source = document.querySelector(selector).textContent;
    const hash = createHash("sha256").update(source).digest("base64");
    const directive = selector === "style" ? "style-src" : "script-src";
    assert.ok(policy.includes(directive + " 'sha256-" + hash + "'"));
  }
  const one = (id) => document.getElementById(id);
  assert.match(one("license").textContent, /Copyright \(c\) 2026 MounasCat/);
  const calls = [];
  runInNewContext(
    document.querySelector("script:not([type])").textContent,
    {
      document,
      navigator: { language: "en" },
      fetch: () => calls.push("unexpected request"),
    },
    { timeout: 3000 },
  );
  assert.equal(one("factor").textContent, "2,041.73×");
  one("publisher").click();
  assert.equal(one("factor").textContent, "1.15×");
  one("language").click();
  assert.equal(document.documentElement.lang, "zh-CN");
  assert.deepEqual(calls, []);
  const catalog = JSON.parse(one("archive").textContent);
  assert.equal(catalog.sites["foldcraftlauncher.cn"].estimate, 101);
  for (const page of ["/blind", "/en/blind"]) {
    const doc = parseHTML(await (await get(page)).text()).document;
    assert.equal(
      doc.getElementById("offline").getAttribute("href"),
      "/traffic-watch-check-url.html",
    );
  }
});

test("tagged actions exclude identifiers, repeated clicks and GPC", () => {
  for (const [search, navigator, expected] of [
    ["?via=github", {}, 3],
    ["", {}, 0],
    ["?via=github", { globalPrivacyControl: true }, 0],
    ["?via=github", { doNotTrack: "1" }, 0],
  ]) {
    const calls = [];
    const win = {
      location: { search },
      navigator,
      fetch: async (url, options) => {
        assert.equal(url, "/events/quiz");
        calls.push(JSON.parse(options.body));
      },
    };
    const count = actionCounter(win, true);
    const actions = ["blind", "example", "repo"];
    for (const isTrusted of [false, true, true])
      for (const action of actions) count({ isTrusted }, action);
    assert.equal(calls.length, expected);
    if (expected)
      assert.deepEqual(
        calls,
        actions.map((action) => ({ via: "github", action, lang: "en" })),
      );
  }
});

test("share links use only a fixed language route and a public case", async () => {
  for (const en of [false, true]) {
    const path = en ? "/en/blind" : "/blind";
    const raw = await (await get(path)).text();
    const { document, window } = parseHTML(raw);
    const one = (id) => document.getElementById(id);
    const copied = [];
    const win = {
      location: { origin, hash: "#publisher", search: "?secret=hidden" },
      navigator: { clipboard: { writeText: async (url) => copied.push(url) } },
    };
    let clicked = 0;
    one("publisher").addEventListener("click", () => clicked++);
    installCaseSharing(document, win);
    assert.equal(clicked, 1);
    one("shareCase").click();
    await setImmediate();
    const base = origin + path + "?via=friend#";
    assert.deepEqual(copied, [base + "publisher"]);
    one("abstain").click();
    one("shareCase").click();
    await setImmediate();
    assert.equal(copied[1], base + "abstain");
    one("host").value = "private.example.org";
    one("pv").value = "943219";
    one("pv").dispatchEvent(new window.Event("input"));
    one("shareCase").click();
    await setImmediate();
    assert.equal(copied[2], base + "download");
    delete win.navigator.clipboard;
    one("shareCase").click();
    await setImmediate();
    assert.equal(one("shareFeedback").textContent, base + "download");
    one("replay").open = true;
    one("replay").dispatchEvent(new window.Event("toggle"));
    one("shareCase").click();
    await setImmediate();
    assert.equal(one("shareFeedback").textContent, base + "replay");
  }
});
