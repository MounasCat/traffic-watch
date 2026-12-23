import assert from "node:assert/strict";
import { test } from "node:test";
import { parseHTML } from "linkedom";
import { benchmarkPage, results } from "../src/benchmark/page.js";
import { setup } from "../src/benchmark/client.js";
import {
  csv,
  defaults,
  methods,
  options,
  query,
  score,
  thresholds,
} from "../src/benchmark/score.js";
import rows from "../src/data/small-benchmark.json" with { type: "json" };
import { monthlyHistory } from "../src/monthly-history.js";

test("every V36 public row matches the exact November host and dashboard source", () => {
  const hosts = new Set();
  for (const r of rows) {
    assert.match(r.host, /^[a-z0-9-]+(?:\.[a-z0-9-]+)+$/);
    assert.equal(typeof r.filing, "boolean");
    assert.ok(!hosts.has(r.host));
    hosts.add(r.host);
    const summary = monthlyHistory(
      new URL("https://" + r.host + "/"),
      "2026-11",
    );
    assert.deepEqual(summary.hosts, [r.host]);
    assert.equal(summary.timeZone, "Asia/Shanghai");
    assert.equal(summary.scope, "host");
    assert.equal(summary.source, "Umami");
    assert.equal(summary.months.length, 1);
    const [point] = summary.months;
    assert.equal(point.value, r.actual);
    assert.equal(point.approximate, false);
    assert.match(point.sourceUrl, /^https:\/\//);
    for (const m of methods)
      assert.ok(r[m] === null || (Number.isSafeInteger(r[m]) && r[m] > 0));
  }
  for (const h of [
    "www.imhaoliu.com",
    "www.alanwang.site",
    "azuma.mstzuomu.space",
    "www.imrising.cn",
    "zhutmost.com",
    "blog.temperaturetw.top",
  ])
    assert.ok(!hosts.has(h));
});

test("the 1.8-times boundary is a miss and repairs do not replace old forecasts", () => {
  const revised = score({ ...defaults, method: "revised" });
  const boundary = revised.points.find((p) => p.host === "blog.hn-space.cn");
  assert.deepEqual(
    [boundary.estimate, boundary.actual, boundary.hit],
    [280, 504, false],
  );
  const problem = rows.find((p) => p.host === "guangzhengli.com");
  assert.deepEqual(
    [problem.structure, problem.revised, problem.automatic, problem.replay],
    [811, 861, 861, 14004],
  );
  const cloud = rows.find((p) => p.host === "cxhello.top");
  assert.deepEqual(
    [cloud.automatic, cloud.latest, cloud.replay, cloud.actual],
    [496, 281, 281, 296],
  );
});

test("all filters, export rows and error factors stay consistent in either language", () => {
  for (const method of methods)
    for (const tenths of thresholds)
      for (const filing of [true, false])
        for (const paired of [true, false]) {
          const selection = { method, tenths, filing, paired };
          assert.deepEqual(options(query(selection)), selection);
          const result = score(selection);
          const selected = rows.filter(
            (r) =>
              (!filing || r.filing) &&
              r[method] != null &&
              (!paired || methods.every((m) => r[m] !== null)),
          );
          assert.equal(result.count, selected.length);
          assert.equal(
            result.hits,
            selected.filter(
              (r) =>
                10 * Math.max(r.actual, r[method]) <
                tenths * Math.min(r.actual, r[method]),
            ).length,
          );
          const errors = selected
            .map((r) => Math.max(r.actual / r[method], r[method] / r.actual))
            .sort((a, b) => a - b);
          const mid = Math.floor(errors.length / 2);
          if (errors.length) {
            const median =
              errors.length % 2
                ? errors[mid]
                : Math.sqrt(errors[mid] * errors[mid - 1]);
            assert.ok(Math.abs(result.median - median) < 1e-10);
            assert.equal(result.worst, errors.at(-1));
          } else assert.equal(result.median, null);
          const [, ...lines] = csv(selection).trim().split("\r\n");
          assert.equal(lines.length, result.count);
          for (const [i, line] of lines.entries()) {
            const p = result.points[i];
            const cols = line.split(",");
            assert.equal(cols.length, 10);
            assert.equal(cols[0], p.host);
            assert.equal(cols[1], "2026-11");
            assert.equal(cols[3], method);
            assert.equal(+cols[5], p.estimate);
            assert.equal(+cols[6], p.actual);
            assert.equal(cols[9], String(p.hit));
          }
          for (const en of [false, true]) {
            const markup = results(en, selection);
            assert.equal(
              markup.match(/<th scope="row">/g)?.length || 0,
              result.count,
            );
            assert.doesNotMatch(markup, /NaN|undefined|Infinity/);
          }
        }
  assert.throws(() => score({ ...defaults, method: "constructor" }));
  assert.deepEqual(
    options("?method=%3Csvg%3E&limit=999&scope=anything&paired=unknown"),
    defaults,
  );
});

test("the benchmark keeps the filters and removes arbitrary parameters from shared links", async () => {
  for (const en of [false, true]) {
    const { document } = parseHTML(benchmarkPage(en));
    const base = en ? "/en/benchmark" : "/benchmark";
    const qs = (id) => document.querySelector(id);
    let copied = "";
    let path = "";
    const win = {
      location: {
        search: "?via=directory&method=latest&scope=icp&paired=1&raw=ignore",
        origin: "https://test.example.org",
        pathname: base,
      },
      navigator: {
        clipboard: {
          writeText: async (url) => {
            copied = url;
          },
        },
      },
      history: {
        replaceState: (_a, _b, url) => {
          path = url;
        },
      },
    };
    setup(document, win);
    assert.equal(qs("#choices").hidden, false);
    assert.equal(qs("#filing").checked, true);
    assert.equal(qs("#paired").checked, true);
    assert.equal(qs('[aria-pressed="true"]').dataset.method, "latest");
    qs('[data-method="structure"]').click();
    assert.equal(path, base + "?scope=icp&paired=1");
    assert.equal(
      qs("#other-language").getAttribute("href"),
      (en ? "/benchmark" : "/en/benchmark") + "?scope=icp&paired=1",
    );
    qs("#share").click();
    await Promise.resolve();
    assert.equal(copied, win.location.origin + path + "&via=friend");
    if (en)
      assert.doesNotMatch(
        document.querySelector("main").textContent,
        /\p{Script=Han}/u,
      );
  }
});
