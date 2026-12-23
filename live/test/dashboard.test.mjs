import assert from "node:assert/strict";
import test from "node:test";
import { setImmediate } from "node:timers/promises";
import { parseHTML } from "linkedom";
import worker from "../dist/server/index.js";
import { setupEnglish } from "../src/english.js";
import { setupDashboard } from "../src/dashboard/client.js";
import {
  loadSearch,
  loadTraffic,
  publicAddress,
  readSearches,
  setSearch,
} from "../src/dashboard/io.js";
import { trafficResponse } from "../src/server/reports.js";
import { annualReport } from "../src/cn-reports.js";
import { csvText } from "../src/export.js";

const origin = "https://traffic.example.org";
const db = { prepare: () => ({ bind: () => ({ run: async () => ({}) }) }) };
async function page(path) {
  const response = await worker.fetch(
    new Request(origin + path),
    { DB: db },
    { waitUntil() {} },
  );
  assert.equal(response.status, 200);
  const { document, window } = parseHTML(await response.text());
  document.location = new URL(path, origin);
  return { doc: document, window };
}

function memory() {
  const entries = new Map();
  return {
    getItem: (key) => entries.get(key) ?? null,
    setItem: (key, value) => entries.set(key, value),
    removeItem: (key) => entries.delete(key),
    entries,
  };
}
function reports({ url, scope }, items = [], sources = []) {
  const data = trafficResponse(
    { targetUrl: url, sources, reports: items },
    scope,
  );
  return Response.json({ apiVersion: "v1", data });
}
async function dashboard({
  reply = reports,
  storage = memory(),
  hash = "",
} = {}) {
  const { doc, window } = await page("/en/compare" + hash);
  const calls = [],
    exports = [];
  setupDashboard(doc, {
    win: {
      get localStorage() {
        if (!storage) throw Error("Denied");
        return storage;
      },
    },
    request: (path, init) => {
      const input = JSON.parse(init.body);
      calls.push({ path, init, input });
      return reply(input);
    },
    exportFile: (rows, name) => exports.push({ rows, name }),
  });
  const get = (id) => doc.getElementById(id);
  const find = (selector) => doc.querySelector(selector);
  const all = (selector) => [...doc.querySelectorAll(selector)];
  const event = (node, type) =>
    node.dispatchEvent(new window.Event(type, { cancelable: true }));
  const choose = (select, n) => {
    select.options[n].selected = true;
    event(select, "change");
  };
  const edit = (value, id = "site-1") => {
    get(id).value = value;
    event(get(id), "input");
  };
  async function submit() {
    event(get("search"), "submit");
    await setImmediate();
  }
  return {
    doc,
    window,
    calls,
    exports,
    storage,
    get,
    find,
    all,
    edit,
    event,
    choose,
    submit,
  };
}

test("the archived comparison is inspectable, accessible by keyboard, filterable and exportable before a lookup", async () => {
  const { doc, window, calls, exports, get, find, all, event, choose } =
    await dashboard();
  assert.equal(calls.length, 0);
  assert.equal(get("scope").value, "traffic");
  assert.equal(get("site-1").value, "");
  assert.equal(get("reset").hidden, true);
  assert.equal(get("save").hidden, true);
  assert.match(get("results").textContent, /Archived example/);
  assert.match(
    find(".result-header").textContent,
    /Wikimedia demo · 2026-11-11 to 2026-12-10 · No live request/,
  );
  assert.equal(all("svg .trace").length, 2);
  assert.deepEqual(
    all(".reading strong").map((n) => n.textContent),
    ["14,782,112", "17,890,615"],
  );
  assert.match(
    find(".reading .total").textContent,
    /30-day total · 463,525,091/,
  );
  assert.equal(all(".signals .normal").length, 2);
  assert.match(find(".signals").textContent, /across 4 comparable periods/);
  assert.equal(find(".chart table"), null);
  const cursor = find('.plot input[type="range"]');
  assert.match(
    cursor.getAttribute("aria-valuetext"),
    /Dec 10, 2026.*fr\.wikipedia\.org 14,782,112/,
  );
  cursor.value = "0";
  event(cursor, "input");
  assert.equal(find(".inspected").textContent, "Nov 11, 2026");
  assert.doesNotMatch(find(".reading .change").textContent, /%/);
  cursor.dispatchEvent(
    Object.assign(new window.Event("keydown"), { key: "Escape" }),
  );
  assert.equal(find(".inspected").textContent, "Dec 10, 2026");
  const plot = find(".plot svg");
  plot.getBoundingClientRect = () => ({ left: 10, width: 290 });
  plot.dispatchEvent(
    Object.assign(new window.Event("pointerdown"), { clientX: 20 }),
  );
  assert.equal(find(".inspected").textContent, "Nov 12, 2026");
  choose(find(".chart-tools select"), 1);
  const table = find(".table-data");
  table.open = true;
  event(table, "toggle");
  event(table, "toggle");
  assert.equal(all(".table-data tbody tr").length, 7);
  assert.match(find("tbody tr").textContent, /Dec 10, 2026.*14,782,112/);
  const mode = find(".chart-tools button[aria-pressed]");
  mode.click();
  assert.equal(mode.getAttribute("aria-pressed"), "true");
  assert.match(find(".reading .change").textContent, /since first date/);
  find('button[aria-label="Download chart data as CSV"]').click();
  assert.equal(exports.length, 1);
  assert.equal(exports[0].name, "traffic-watch-pageviews");
  assert.equal(exports[0].rows.length, 15);
  assert.deepEqual(exports[0].rows.at(-1).slice(5, 8), [
    "2026-12-10",
    "2026-12-10",
    17890615,
  ]);
  all(".tabs button")[1].click();
  assert.equal(all(".trace").length, 1);
  assert.match(find(".report").textContent, /Forecast at start/);
  assert.equal(find(".report a").rel, "noreferrer noopener");
  find(".sources button").click();
  assert.equal(exports[1].name, "traffic-watch-facts");
  assert.equal(exports[1].rows[1][7], 463525091);
  find('[data-theme-choice="dark"]').click();
  assert.equal(doc.documentElement.dataset.palette, "dark");
  assert.equal(
    doc.querySelector('meta[name="theme-color"]').content,
    "#000000",
  );
  assert.equal(calls.length, 0);
});

test("checker links and examples only prefill public addresses and never start a live request", async () => {
  for (const path of ["/", "/en/check", "/en/guide", "/en/challenge"]) {
    const { doc } = await page(path);
    assert.ok(doc.querySelector('a[href="/en/dashboard"]'), path);
  }
  const { doc } = await page("/en/check#domain=EXAMPLE.org");
  let checks = 0;
  setupEnglish(doc, () => {
    checks++;
  });
  assert.equal(doc.getElementById("domain").value, "example.org");
  assert.equal(checks, 0);
  const { get, find, calls } = await dashboard({ hash: "#domain=EXAMPLE.org" });
  assert.equal(get("site-1").value, "example.org");
  assert.equal(get("results").textContent, "");
  for (const preset of ["wiki", "publishers", "dap", "cities"]) {
    find('[data-preset="' + preset + '"]').click();
    assert.ok(get("site-2").value);
  }
  assert.equal(get("site-2").value, "www.xa.gov.cn");
  get("reset").click();
  assert.equal(get("site-2"), null);
  assert.match(get("results").textContent, /Archived example/);
  assert.equal(calls.length, 0);
  for (const hash of [
    "#domain=localhost",
    "#domain=private.org%2Fsecret",
    "#domain=me%40private.org",
    "?url=private.org",
  ]) {
    const direct = await dashboard({ hash });
    assert.equal(direct.get("site-1").value, "");
    assert.equal(direct.calls.length, 0);
    assert.doesNotMatch(direct.doc.head.innerHTML, /private\.org/);
  }
});

test("only validated public URLs are posted, with one explicit source selection per address", async () => {
  const { calls, get, find, all, edit, choose, submit } = await dashboard();
  for (const value of [
    "",
    "http://127.0.0.1",
    "localhost",
    "user:pass@x.org",
    "https://u:p@x.org",
    "a.org/secret?x=1",
    "a.org#private",
    "a.org/?",
    "a.org/" + "测".repeat(100),
  ]) {
    edit(value);
    await submit();
    assert.equal(get("site-1").getAttribute("aria-invalid"), "true", value);
  }
  assert.equal(calls.length, 0);
  edit("WWW.NASA.gov");
  get("add").click();
  edit("https://www.nasa.gov/", "site-2");
  await submit();
  assert.match(get("message").textContent, /already/);
  assert.equal(calls.length, 0);
  get("add").click();
  get("add").click();
  assert.equal(get("add").disabled, true);
  assert.equal(all("#targets input").length, 4);
  all("#targets button").at(-1).click();
  all("#targets button").at(-1).click();
  assert.equal(get("add").disabled, false);
  edit("en.wikipedia.org/wiki/Earth", "site-2");
  choose(get("scope"), 1);
  await submit();
  assert.deepEqual(
    calls.map((r) => r.input),
    [
      { url: "https://www.nasa.gov/", scope: "references" },
      { url: "https://en.wikipedia.org/wiki/Earth", scope: "references" },
    ],
  );
  for (const { path, init } of calls) {
    assert.equal(path, "/api/v1/traffic");
    assert.equal(init.method, "POST");
    assert.equal(init.redirect, "error");
    assert.equal(init.headers["Content-Type"], "application/json");
  }
  assert.equal(find(".sources a").href, "/en/check#domain=www.nasa.gov");
  assert.equal(all(".sources a").length, 1);
  assert.match(get("results").textContent, /No common series/);
  assert.match(
    get("results").textContent,
    /Traffic could still be substantial/,
  );
  assert.equal(get("results").getAttribute("aria-busy"), "false");
});

test("a partial report stays usable and saving stores only normalized inputs", async () => {
  const service = (query) =>
    reports(
      query,
      [annualReport(new URL(query.url))],
      [
        { source: "中国政府网站年报", status: "ready" },
        { source: "Simple Analytics", status: "unavailable" },
        { source: "Similarweb API", status: "disabled" },
      ],
    );
  const { get, find, all, calls, storage, choose, submit } = await dashboard({
    reply: service,
  });
  find('[data-preset="cities"]').click();
  choose(get("scope"), 2);
  await submit();
  assert.equal(all(".report").length, 2);
  assert.equal(find(".availability").textContent, "Some sources unavailable");
  assert.match(find(".coverage").textContent, /Temporarily unavailable/);
  assert.match(find(".coverage").textContent, /Not configured/);
  assert.match(find(".report").textContent, /Annual website totals/);
  assert.equal(find(".chart h3").textContent, "Annual pageviews");
  choose(find(".chart-tools select"), 1);
  assert.equal(find(".chart h3").textContent, "Annual reported visitors");
  assert.equal(find(".signals"), null);
  assert.equal(calls.length, 2);
  const key = "traffic-watch-dashboard-searches";
  assert.equal(storage.getItem(key), null);
  get("save").click();
  assert.deepEqual(JSON.parse(storage.getItem(key)), [
    {
      urls: ["https://www.suzhou.gov.cn/", "https://www.xa.gov.cn/"],
      scope: "all",
    },
  ]);
  assert.equal(get("save").disabled, true);
  const fresh = await dashboard({ storage });
  fresh.find("#saved-list .quiet-button").click();
  assert.equal(fresh.get("site-2").value, "https://www.xa.gov.cn/");
  assert.equal(fresh.get("scope").value, "all");
  assert.equal(fresh.calls.length, 0);
  fresh.find("#saved-list [aria-label]").click();
  assert.equal(storage.getItem(key), null);
  assert.equal(fresh.get("saved").hidden, true);
});

test("storage denial, corrupt saved records and retention limits do not compromise an active search", async () => {
  const { get, submit, edit } = await dashboard({ storage: null });
  edit("example.org");
  await submit();
  get("save").click();
  assert.match(get("saved-note").textContent, /only in this tab/);
  assert.equal(get("save").textContent, "Saved in this tab");
  const valid = { urls: ["https://sample.org/"], scope: "all" };
  const corrupt = [
    null,
    { scope: "all", urls: ["x.org?api=private"] },
    { scope: "all", urls: ["x.org", "x.org/"] },
    valid,
  ];
  assert.deepEqual(readSearches({ getItem: () => JSON.stringify(corrupt) }), [
    valid,
  ]);
  const store = memory();
  let entries = [];
  for (let i = 0; i < 15; i++) {
    entries = setSearch(
      store,
      entries,
      { urls: [publicAddress("x" + i + ".org")], scope: "traffic" },
      true,
    ).next;
  }
  assert.equal(readSearches(store).length, 12);
  assert.equal(readSearches(store)[0].urls[0], "https://x14.org/");
});

test("canceled and edited queries cannot overwrite a subsequent result", async () => {
  const pending = [];
  const reply = (input) =>
    new Promise((resolve) => pending.push(() => resolve(reports(input))));
  const { get, edit, submit, calls } = await dashboard({ reply });
  edit("a.org");
  await submit();
  await submit();
  assert.equal(calls.length, 1);
  assert.equal(get("cancel").hidden, false);
  get("cancel").click();
  assert.equal(calls[0].init.signal.aborted, true);
  assert.match(get("message").textContent, /canceled/);
  edit("b.org");
  await submit();
  edit("c.org");
  assert.equal(calls[1].init.signal.aborted, true);
  await submit();
  pending[2]();
  await setImmediate();
  pending[0]();
  pending[1]();
  await setImmediate();
  assert.match(get("results").textContent, /c\.org/);
  assert.doesNotMatch(get("results").textContent, /[ab]\.org/);
  assert.equal(get("run").hidden, false);
});

test("a queued comparison halts after a quota response and never echoes upstream errors", async () => {
  const signal = new AbortController().signal;
  const urls = ["a.org", "b.org", "c.org", "d.org"].map(publicAddress);
  const calls = [],
    progress = [];
  const results = await loadSearch(
    { urls, scope: "all" },
    signal,
    (n) => progress.push(n),
    async (_, init) => {
      calls.push(init);
      if (calls.length === 1)
        return new Response("private text", {
          status: 429,
          headers: { "Retry-After": "22" },
        });
      await setImmediate();
      return new Response("private text", { status: 503 });
    },
  );
  assert.equal(calls.length, 2);
  assert.match(results[0].error, /22 seconds/);
  assert.match(results[2].error, /Skipped/);
  assert.match(results[3].error, /Skipped/);
  assert.doesNotMatch(JSON.stringify(results), /private text/);
  assert.deepEqual(progress, [1, 2, 3, 4]);
  for (const fn of [
    () =>
      Response.json({
        apiVersion: "v1",
        data: { url: "https://wrong.org/", scope: "all" },
      }),
    () => new Response("<html>private text</html>"),
    () => {
      throw Error("private text");
    },
  ]) {
    const row = await loadTraffic(urls[0], "all", signal, fn);
    assert.ok(row.error);
    assert.doesNotMatch(row.error, /private text/);
  }
});

test("untrusted source text is inert and unsafe links never reach the page or exported CSV", async () => {
  const reply = (query) =>
    reports(query, [
      {
        metric: "disclosure",
        url: query.url,
        source: "<img src=x onerror=bad()>",
        sourceUrl: "javascript:alert(1)",
        sourceKind: "public-analytics",
        facts: [
          { label: "<script>bad()</script>", value: "=evil()", unit: "" },
        ],
        note: "<strong>from source</strong>",
      },
    ]);
  const { get, find, edit, submit, exports } = await dashboard({ reply });
  edit("example.org");
  await submit();
  assert.match(get("results").textContent, /<img src=x/);
  assert.equal(find(".report a"), null);
  assert.equal(find(".report img, .report script, .report strong"), null);
  find(".sources button").click();
  const csv = csvText(exports[0].rows);
  assert.doesNotMatch(csv, /javascript:/);
  assert.match(csv, /"'=evil\(\)"/);
});

test("a multi-site reader can require common dates, with no invented zero or empty CSV", async () => {
  const reply = (query) => {
    const host = new URL(query.url).hostname;
    const values = { "a.org": [1, 2], "b.org": [3, 4], "c.org": [5, 6] }[host];
    const points = values.map((views, i) => ({
      time: Date.UTC(2026, 11, 1 + i + (host === "c.org" ? 2 : 0)),
      views,
    }));
    if (host === "b.org")
      points.push({ time: Date.UTC(2026, 11, 3), views: 0 });
    return reports(query, [
      {
        metric: "pageviews",
        bucket: "day",
        url: query.url,
        source: "Simple Analytics",
        sourceKind: "public-analytics",
        points,
      },
    ]);
  };
  const { get, all, edit, submit, calls } = await dashboard({ reply });
  edit("a.org");
  get("add").click();
  edit("b.org", "site-2");
  get("add").click();
  edit("c.org", "site-3");
  await submit();
  assert.deepEqual(
    all(".reading strong").map((n) => n.textContent),
    ["—", "0", "5"],
  );
  const [allPresent, mode, csv] = all(".chart-tools button");
  assert.equal(mode.disabled, true);
  allPresent.click();
  assert.equal(csv.disabled, true);
  assert.match(get("results").textContent, /No dates cover every site/);
  allPresent.click();
  assert.equal(csv.disabled, false);
  assert.equal(calls.length, 3);
});
