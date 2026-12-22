import assert from "node:assert/strict";
import test from "node:test";
import { setImmediate } from "node:timers/promises";
import { parseHTML } from "linkedom";
import { labPage } from "../src/lab/page.js";
import { setupLab } from "../src/lab/client.js";
import { pageviewSnapshot } from "../src/server/estimates.js";
import { csvText } from "../src/export.js";

const snapshots = (hosts) =>
  hosts.map((host) => pageviewSnapshot(new URL("https://" + host)));
function ui(lang = "en", lookup = async (hosts) => snapshots(hosts)) {
  const { window, document } = parseHTML(labPage(lang));
  const id = (k) => document.getElementById(k);
  const downloads = [];
  setupLab(document, {
    lookup,
    save: (rows, name) => downloads.push({ rows, name }),
    now: () => new Date(2024, 2, 15),
  });
  const fire = (field, type) => {
    const event = new window.Event(type, { cancelable: true });
    id(field).dispatchEvent(event);
    return event;
  };
  const submit = (key) => {
    const event = fire(key + "-form", "submit");
    assert.equal(event.defaultPrevented, true);
  };
  return { id, fire, submit, downloads, document };
}

test("both languages keep illustrative inputs local until a deliberate check, then allow CSV download", async () => {
  for (const lang of ["en", "zh-CN"]) {
    const requests = [];
    const { id, submit, downloads, document, fire } = ui(
      lang,
      async (...args) => {
        requests.push(args);
        return snapshots(args[0]);
      },
    );
    assert.equal(document.querySelectorAll("form [name]").length, 0);
    assert.equal(
      new Set([...document.querySelectorAll("[id]")].map((e) => e.id)).size,
      document.querySelectorAll("[id]").length,
    );
    id("audit-sample").click();
    assert.equal(id("audit-example").hidden, false);
    assert.equal(requests.length, 0);
    submit("audit");
    assert.equal(id("audit-cancel").hidden, false);
    await setImmediate();
    assert.equal(requests.length, 1);
    assert.equal(requests[0].length, 2);
    assert.deepEqual(requests[0][0], [
      "blog.diqigan.cn",
      "www.nasa.gov",
      "www.nih.gov",
      "example.org",
    ]);
    assert.equal(
      id("audit-results").hidden,
      false,
      id("audit-message").textContent,
    );
    assert.equal(id("audit-content").querySelectorAll("tbody tr").length, 4);
    assert.equal(id("audit-content").querySelectorAll("meter").length, 2);
    assert.match(id("audit-content").textContent, /1\.09×/);
    assert.match(
      id("audit-content").textContent,
      lang === "en" ? /Reported separately/ : /实测单列/,
    );
    for (const a of document.querySelectorAll("a"))
      assert.doesNotMatch(a.href, /3000|220000|4000/);
    id("audit-export").click();
    assert.equal(downloads[0].name, "traffic-watch-audit");
    assert.equal(downloads[0].rows.length, 5);
    assert.equal(downloads[0].rows[1][15], 3000);
    fire("audit-text", "input");
    assert.equal(id("audit-results").hidden, true);
    assert.equal(id("audit-content").textContent, "");
    id("audit-export").click();
    assert.equal(downloads.length, 1);
    id("audit-clear").click();
    assert.equal(id("audit-text").value, "");
    assert.equal(id("audit-example").hidden, true);
  }
});

test("forecast runs without hostname lookup and retains exact daily rows with leap dates", () => {
  let calls = 0;
  for (const lang of ["en", "zh-CN"]) {
    const { id, submit, downloads, fire } = ui(lang, () => calls++);
    id("forecast-tab").click();
    assert.equal(id("forecast").hidden, false);
    assert.equal(id("audit").hidden, true);
    assert.equal(
      id("other-language").href,
      (lang === "en" ? "/lab" : "/en/lab") + "#forecast",
    );
    assert.equal(id("forecast-tab").getAttribute("aria-pressed"), "true");
    id("forecast-sample").click();
    assert.equal(id("forecast-month").value, "2024-02");
    assert.equal(id("forecast-text").value.split("\n").length, 30);
    submit("forecast");
    assert.equal(
      id("forecast-results").hidden,
      false,
      id("forecast-message").textContent,
    );
    assert.equal(id("forecast-content").querySelectorAll("rect").length, 31);
    id("forecast-month").value = "2024-01";
    fire("forecast-month", "input");
    assert.equal(id("forecast-results").hidden, true);
    id("forecast-text").value = Array.from(
      { length: 31 },
      (_, i) => i + 1,
    ).join("\n");
    submit("forecast");
    assert.match(id("forecast-content").textContent, /18\.875/);
    id("forecast-export").click();
    assert.equal(downloads[0].name, "traffic-watch-forecast");
    assert.equal(downloads[0].rows.length, 30);
    assert.deepEqual(downloads[0].rows[1], [
      "2024-02-01",
      18.875,
      "2024-01",
      496,
      "2024-02",
      631,
    ]);
    assert.equal(downloads[0].rows.at(-1)[0], "2024-02-29");
    id("forecast-text").value = "22";
    submit("forecast");
    assert.equal(id("forecast-results").hidden, true);
    assert.match(id("forecast-message").textContent, /31/);
    id("forecast-clear").click();
    assert.equal(id("forecast-text").value, "");
    id("audit-tab").click();
    assert.doesNotMatch(id("other-language").href, /#/);
  }
  assert.equal(calls, 0);
});

test("cancel, clear and edits abort stale lookups and preserve a newer result", async () => {
  const calls = [];
  const { id, submit, fire, downloads } = ui(
    "en",
    (hosts, signal) =>
      new Promise((resolve) => calls.push({ resolve, signal, hosts })),
  );
  id("audit-text").value = "www.nasa.gov";
  submit("audit");
  submit("audit");
  assert.equal(calls.length, 1);
  id("audit-cancel").click();
  assert.equal(calls[0].signal.aborted, true);
  assert.match(id("audit-message").textContent, /canceled/);
  submit("audit");
  fire("audit-text", "input");
  assert.equal(calls[1].signal.aborted, true);
  submit("audit");
  id("audit-clear").click();
  assert.equal(calls[2].signal.aborted, true);
  id("audit-text").value = "example.org";
  submit("audit");
  for (const c of calls.reverse()) {
    c.resolve(snapshots(c.hosts));
    await setImmediate();
  }
  assert.equal(id("audit-run").disabled, false);
  assert.equal(id("audit-cancel").hidden, true);
  id("audit-export").click();
  assert.equal(downloads[0].rows[1][0], "example.org");
  assert.doesNotMatch(id("audit-content").textContent, /nasa/);
});

test("local UTF-8 file reads reject oversize, malformed and superseded inputs without transmitting", async () => {
  let calls = 0;
  const { id, fire } = ui("en", () => calls++);
  const choose = (selected) => {
    Object.defineProperty(id("audit-file"), "files", {
      value: [selected],
      configurable: true,
    });
    fire("audit-file", "change");
  };
  choose({ size: 65537, arrayBuffer: assert.fail });
  assert.match(id("audit-message").textContent, /64 KiB/);
  choose(new Blob([new Uint8Array([0xff, 0xfe, 0xaa])]));
  await setImmediate();
  assert.match(id("audit-message").textContent, /UTF-8/);
  const delayed = Promise.withResolvers();
  choose({ size: 10, arrayBuffer: () => delayed.promise });
  assert.equal(id("audit-run").disabled, true);
  choose(new Blob(["example.org"]));
  await setImmediate();
  delayed.resolve(new TextEncoder().encode("late.org"));
  await setImmediate();
  assert.equal(id("audit-text").value, "example.org");
  assert.equal(id("audit-run").disabled, false);
  assert.equal(calls, 0);
});

test("untrusted response strings stay text, unsafe source links are discarded and CSV formulas are escaped", async () => {
  const { id, submit, downloads } = ui("en", async (hosts) => {
    const items = snapshots(hosts);
    items[0].estimates[0].sourceUrl = "javascript:alert(1)";
    items[0].estimates[0].basis = '<img src="x">';
    items[0].estimates[0].model = " =1+2";
    return items;
  });
  id("audit-text").value = "blog.diqigan.cn";
  submit("audit");
  await setImmediate();
  assert.match(id("audit-content").textContent, /<img/);
  assert.equal(id("audit-content").querySelector("img,a"), null);
  id("audit-export").click();
  assert.match(csvText(downloads[0].rows), /' =1\+2/);
});

test("private input and network errors never leak their details into status text", async () => {
  let calls = 0;
  const { id, submit } = ui("zh-CN", async () => {
    calls++;
    throw Error("secret");
  });
  id("audit-text").value = "https://user:private@example.org";
  submit("audit");
  assert.equal(calls, 0);
  assert.match(id("audit-message").textContent, /第 1 行/);
  assert.doesNotMatch(id("audit-message").textContent, /private|example/);
  id("audit-text").value = "example.org";
  submit("audit");
  await setImmediate();
  assert.equal(calls, 1);
  assert.doesNotMatch(id("audit-message").textContent, /secret/);
  assert.match(id("audit-message").textContent, /查询失败/);
});

test("target PV can only score an already completed forecast and never changes the prediction", () => {
  let calls = 0;
  const { id, submit, downloads, fire } = ui("en", () => calls++);
  id("forecast-tab").click();
  id("forecast-sample").click();
  submit("forecast");
  assert.equal(id("backtest-pv"), null);
  id("forecast-month").value = "2024-01";
  id("forecast-text").value = Array(31).fill(100).join("\n");
  submit("forecast");
  id("forecast-export").click();
  const backtest = id("backtest-pv").closest("form");
  const score = (actual) => {
    id("backtest-pv").value = actual;
    fire("backtest-pv", "input");
    const event = new backtest.ownerDocument.defaultView.Event("submit", {
      cancelable: true,
    });
    backtest.dispatchEvent(event);
    assert.equal(event.defaultPrevented, true);
  };
  score("2,900");
  assert.match(backtest.textContent, /1\.000×/);
  const button = backtest.querySelector('button[type="button"]');
  button.click();
  assert.equal(downloads[1].name, "traffic-watch-backtest");
  assert.deepEqual(downloads[1].rows[1], [
    "2024-02",
    "weekday",
    2900,
    2900,
    1,
    "equal",
    true,
  ]);
  assert.deepEqual(downloads[1].rows[2], [
    "2024-02",
    "previous",
    3100,
    2900,
    3100 / 2900,
    "high",
    true,
  ]);
  score("0");
  assert.match(backtest.textContent, /No ratio for zero/);
  score("100.01");
  assert.equal(button.hidden, true);
  assert.match(backtest.textContent, /whole pageview/);
  id("forecast-export").click();
  assert.deepEqual(downloads[2], downloads[0]);
  fire("forecast-text", "input");
  assert.equal(id("backtest-pv"), null);
  assert.equal(calls, 0);
});
