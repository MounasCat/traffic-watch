import assert from "node:assert/strict";
import { test } from "node:test";
import { parseHTML } from "linkedom";
import worker from "../dist/server/index.js";
import { monthlyHistory } from "../src/monthly-history.js";
import { setup } from "../src/stability/client.js";
import {
  bestPoint,
  csv,
  days,
  defaultHost,
  findSite,
  fragment,
  hit,
  limit,
  months,
  scale,
  score,
  selection,
  sites,
} from "../src/stability/model.js";
import { factor } from "../src/stability/view.js";

const origin = "https://example.org";
const initial = findSite(defaultHost);

test("all 231 observations are exact single-host months in the dashboard archive", () => {
  assert.deepEqual(days, [30, 31, 31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30]);
  assert.equal(new Set(sites.map((s) => s.host)).size, 38);
  assert.equal(sites.filter((s) => s.filing).length, 8);
  let n = 0;
  for (const site of sites) {
    assert.match(site.host, /^[a-z0-9-]+(?:\.[a-z0-9-]+)+$/);
    const url = new URL("https://" + site.host + "/");
    assert.equal(site.months.length, months.length);
    assert(site.months.filter((x) => x !== null).length > 1);
    for (const [i, value] of site.months.entries()) {
      if (value === null) continue;
      n++;
      assert(Number.isSafeInteger(value) && value > 0);
      const log = monthlyHistory(url, months[i]);
      assert.deepEqual(log.hosts, [site.host]);
      assert.equal(log.timeZone, "Asia/Shanghai");
      assert.equal(log.scope, "host");
      const [row] = log.months;
      assert.equal(row.month, months[i]);
      assert.equal(row.value, value);
      assert.equal(row.approximate, false);
      assert.match(row.sourceUrl, /^https:\/\//);
    }
  }
  assert.equal(n, 231);
});

test("integer month lengths, exact ties, missing values and strict 1.8× decisions", () => {
  assert.equal(scale(15, 31), 16);
  assert.equal(scale(45, 31), 46);
  assert.equal(scale(45, 28), 42);
  assert.equal(hit(5, 9), false);
  assert.equal(hit(9, 5), false);
  assert.equal(hit(10, 17), true);
  assert.equal(hit(10, 19), false);
  const custom = { ...initial, months: [50000, ...initial.months.slice(1)] };
  assert.equal(factor(score(custom, 89999).rows[0]), "1.799980×");
  assert.equal(factor(score(custom, 90000).rows[0]), "1.80×");
  assert.equal(factor(score(custom, 90001).rows[0]), "1.800020×");
  for (const x of [-1, 0, Infinity, NaN, 1.25, limit(initial) + 1, "1"])
    assert.throws(() => score(initial, x), RangeError);
  const lines = csv(initial, 1437).trim().split("\r\n");
  assert.equal(lines.length, 14);
  assert.equal(
    lines[1],
    defaultHost + ",2025-11,30,1437,1437,9554,6.648573,false",
  );
  assert.equal(lines[8], defaultHost + ",2026-06,30,1437,1437,,,");
  assert.equal(score(initial, 1437).rows[7].hit, null);
});

test("the smallest hindsight optimum matches an exhaustive search at every site", () => {
  let total = 0,
    feasible = 0,
    primary = 0,
    activity = 0;
  for (const site of sites) {
    let best = 0;
    let maximum = -1;
    const cap = limit(site);
    // Independent, deliberately exhaustive reference. Do not reuse the
    // binary search or render a full table for every trial value.
    for (let p = 1; p <= cap; p++) {
      let hits = 0;
      for (let i = 0; i < months.length; i++) {
        const actual = site.months[i];
        if (actual === null) continue;
        const raw = (p * days[i]) / 30;
        const rounded = raw % 2 === 0.5 ? Math.floor(raw) : Math.round(raw);
        if (rounded * 5 < actual * 9 && actual * 5 < rounded * 9) hits++;
      }
      if (hits > maximum) {
        best = p;
        maximum = hits;
      }
    }
    assert.equal(bestPoint(site), best);
    const report = score(site, best);
    assert.equal(report.hits, maximum);
    assert.ok(((cap + 1) * 28) / 30 - 0.5 > 1.8 * Math.max(...site.months));
    primary += score(site, site.primary).hits;
    activity += score(site, site.activity).hits;
    feasible += Number(report.count === maximum);
    total += maximum;
  }
  assert.deepEqual(
    [primary, activity, total, sites.length - feasible],
    [115, 122, 204, 13],
  );
  assert.equal(bestPoint(initial), 8373);
});

test("public fragments accept only exact hosts and presets", () => {
  assert.deepEqual(
    selection("#site=unlisted.invalid&model=__proto__&point=1387"),
    { site: initial, mode: "primary" },
  );
  assert.deepEqual(selection("#site=%3Cmarkup%3E&model=custom"), {
    site: initial,
    mode: "primary",
  });
  for (const s of sites)
    for (const mode of ["primary", "activity", "best"]) {
      assert.deepEqual(selection(fragment(s, mode)), { site: s, mode });
    }
  assert.equal(
    fragment(initial, "custom"),
    "#site=" + defaultHost + "&model=primary",
  );
});

for (const en of [false, true])
  test(
    "the " +
      (en ? "English" : "Chinese") +
      " calendar renders offline and shares no entered number",
    async () => {
      const path = en ? "/en/stability" : "/stability";
      const DB = {
        prepare: () => ({ bind: () => ({ run: async () => ({}) }) }),
      };
      const response = await worker.fetch(
        new Request(origin + path),
        { DB },
        { waitUntil() {} },
      );
      assert.equal(response.status, 200);
      assert.match(
        response.headers.get("Content-Security-Policy"),
        /form-action 'none'/,
      );
      const { document, Event } = parseHTML(await response.text());
      const el = (q) => document.querySelector(q);
      const all = (q) => document.querySelectorAll(q);
      assert.equal(el("#hits").textContent, "1");
      assert.equal(el("#total").textContent, "11");
      assert.equal(all("#sample option").length, 38);
      assert.equal(all("#monthButtons button").length, 13);
      assert.equal(all("#measurements tr").length, 13);
      assert.equal(all("#plot .made").length, 1);
      assert.equal(all("#plot .gap").length, 2);
      assert.equal(el("#point").getAttribute("name"), null);
      if (en) assert.doesNotMatch(el("main").textContent, /\p{Script=Han}/u);
      let copied, hashchange;
      const requests = [];
      const win = {
        location: new URL(
          origin +
            path +
            "?via=community&extra=ignored#site=" +
            defaultHost +
            "&model=activity",
        ),
        navigator: {
          clipboard: {
            writeText: async (url) => {
              copied = url;
            },
          },
        },
        addEventListener: (name, fn) => {
          if (name === "hashchange") hashchange = fn;
        },
        fetch: async (...args) => {
          requests.push(args);
        },
      };
      // linkedom does not implement the native HTMLSelectElement setter.
      Object.defineProperty(el("#sample"), "value", {
        writable: true,
        value: "",
      });
      setup(document, win);
      assert.equal(el("#point").value, "1538");
      el('[data-mode="best"]').click();
      assert.equal(el("#point").value, "8373");
      assert.equal(el("#hits").textContent, "8");
      el('[data-month="7"]').click();
      assert.match(el("#focus").textContent, en ? /Unscored/ : /不计分/);
      const input = el("#point");
      for (const bad of ["", "0", "-7", "34.4", "1e3", "567890"]) {
        input.value = bad;
        input.dispatchEvent(new Event("input"));
        assert.equal(el("#download").disabled, true);
        assert.equal(el("#hits").textContent, "8");
        assert.equal(input.getAttribute("aria-invalid"), "true");
      }
      input.value = "3698";
      input.dispatchEvent(new Event("input"));
      assert.equal(el("#download").disabled, false);
      assert.equal(el("#slider").value, "3698");
      assert.equal(all('#choices [aria-pressed="true"]').length, 0);
      assert.equal(
        el("#other").href,
        (en ? "/stability" : "/en/stability") +
          "?via=community" +
          fragment(initial, "primary"),
      );
      el("#copy").click();
      await Promise.resolve();
      assert.equal(
        copied,
        origin + path + "?via=friend" + fragment(initial, "primary"),
      );
      el("#slider").value = "6732";
      el("#slider").dispatchEvent(new Event("input"));
      assert.equal(input.value, "6732");
      el("#sample").value = sites[0].host;
      el("#sample").dispatchEvent(new Event("change"));
      assert.equal(input.value, String(sites[0].primary));
      assert.equal(
        el("#source").href,
        (en ? "/en" : "") + "/lookup/" + sites[0].host,
      );
      win.location.hash = fragment(initial, "best");
      hashchange();
      assert.equal(input.value, "8373");
      win.navigator.clipboard = undefined;
      el("#copy").click();
      await Promise.resolve();
      assert.equal(
        el("#copied").textContent,
        origin + path + "?via=friend" + fragment(initial, "best"),
      );
      assert.deepEqual(requests, []);
    },
  );
