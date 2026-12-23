import publisherSeries from "../src/data/publisher-series.json" with { type: "json" };
import { disclosureReport } from "../src/disclosures.js";
import transfer from "../src/data/cn-transfer.json" with { type: "json" };
import followup from "../src/data/cn-followup.json" with { type: "json" };
import assert from "node:assert/strict";
import test from "node:test";
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import Ajv2020 from "ajv/dist/2020.js";
import { historyInput, monthlyHistory } from "../src/monthly-history.js";
import { historyRows } from "../src/history-export.js";
import { historyWindow } from "../src/history-view.js";
import { disclosures } from "../src/disclosures.js";
import history from "../src/data/monthly-history.json" with { type: "json" };
import publishers from "../src/data/sectors.json" with { type: "json" };
import spec from "../src/server/openapi.json" with { type: "json" };
import worker from "../dist/server/index.js";

const origin = "https://traffic.example.org";
const endpoint = origin + "/api/v1/history";
const schema = new Ajv2020({ keywords: ["components"] })
  .addSchema({ components: spec.components }, endpoint)
  .getSchema(endpoint + "#/components/schemas/HistoryResponse");
const lookup = (host, month) =>
  monthlyHistory(new URL("https://" + host + "/"), month);
const dispatch = (path, data, env) =>
  worker.fetch(
    new Request(
      path,
      data
        ? {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(data),
          }
        : {},
    ),
    env,
  );

test("every archived series has valid source links, ordered months and an explicit scope", () => {
  const hosts = new Set([
    ...Object.keys(history.projects),
    "www.gov.hk",
    "www.moi.gov.tw",
    "playlistout.lengxiqwq.com",
    "blog.zhheo.com",
    ...Object.keys(publisherSeries),
    ...publishers.published
      .filter((r) => r.domains.length === 1)
      .map((r) => r.domains[0]),
    ...disclosures.filter((r) => r.monthlyPv !== undefined).map((r) => r.host),
  ]);
  assert.equal(hosts.size, 1108);
  const counts = {};
  for (const host of hosts) {
    const data = lookup(host);
    assert.ok(
      schema({ apiVersion: "v1", data }),
      JSON.stringify(schema.errors),
    );
    assert.equal(data.status, "measured", host);
    assert.ok(data.hosts.includes(host));
    counts[data.source] = (counts[data.source] ?? 0) + data.months.length;
    const months = data.months.map(({ month }) => month);
    assert.deepEqual(months, [...new Set(months)].sort());
    for (const row of data.months) {
      // Independently check each chart window against UTC calendar arithmetic.
      const date = new Date(row.month + "-01T00:00Z");
      const previous = (lag) => {
        const d = new Date(date);
        d.setUTCMonth(d.getUTCMonth() - lag);
        const key = d.toISOString().slice(0, 7);
        return data.months.find((r) => r.month === key);
      };
      const frame = historyWindow(data.months, row.month);
      assert.equal(frame.lastMonth.row, previous(1));
      assert.equal(frame.lastYear.row, previous(12));
      assert.ok(
        frame.slots.length <= 12 &&
          frame.slots.some((slot) => slot.row === row),
      );
      const url = new URL(row.sourceUrl);
      assert.equal(url.protocol, "https:");
      assert.equal(url.username + url.password, "");
      if (data.scope === "counter-project") {
        assert.match(
          url.href,
          /^https:\/\/statcounter\.com\/p[0-9]+\/(?:summary\/)?\?guest=1$/,
        );
        assert.ok(
          row.positiveDays >= 1 &&
            row.positiveDays <= 31 &&
            row.positiveDays <= row.value,
        );
      } else assert.equal(url.search, "");
    }
  }
  assert.equal(
    Object.values(counts).reduce((sum, value) => sum + value, 0),
    28633,
  );
  assert.deepEqual(counts, {
    Wikimedia: 27351,
    ACPM: 352,
    SEC: 11,
    Umami: 209 + followup.rows.length + transfer.rows.length,
    GovHK: 129,
    MOI: 12,
    "Playlist Out": 2,
    Heo: 11,
    "PGSTY · GA4": 177,
    "CUGER · Baidu Tongji": 7,
    Plausible: 12,
    Fangtuo: 1,
    Statcounter: 225,
    "Cloudflare Web Analytics": 3,
    "Nextfield · Cloudflare": 2,
  });
});

test("keep publisher GA4 and edge scopes separate from exact-host counters", () => {
  const project = lookup("devexp.cn", "2026-11");
  assert.equal(project.scope, "counter-project");
  assert.equal(project.timeZone, null);
  assert.deepEqual(
    [project.months[0].positiveDays, project.months[0].value],
    [6, 8],
  );
  const [names, values] = historyRows(project);
  assert.equal(values[names.indexOf("positive_days")], 6);
  assert.equal(lookup("yaomarkmu.github.io", "2026-11").months[0].value, 821);
  const rum = lookup("fengyifan.site");
  assert.equal(rum.scope, "cloudflare-rum-site");
  assert.equal(rum.timeZone, "UTC");
  assert.deepEqual(
    rum.months.map((m) => m.value),
    [1373, 1035, 853],
  );
  assert.ok(rum.months.every((m) => m.approximate));
  assert.equal(lookup("fengyifan.site", "2026-08").reason, "month-missing");
  assert.equal(lookup("www.fengyifan.site").status, "unavailable");
  const school = lookup("fangtuo.top", "2026-11");
  assert.equal(school.scope, "publisher-property");
  assert.equal(school.timeZone, "Asia/Shanghai");
  assert.equal(school.months[0].value, 227);
  assert.equal(lookup("fangtuo.top", "2026-10").reason, "month-missing");
  const pigsty = lookup("pigsty.cc", "2026-09");
  assert.equal(pigsty.scope, "publisher-host");
  assert.equal(pigsty.timeZone, null);
  assert.equal(pigsty.months[0].value, 24185);
  assert.match(pigsty.attribution, /PGSTY.*CC BY 4\.0/);
  assert.equal(pigsty.termsUrl, "https://creativecommons.org/licenses/by/4.0/");
  assert.equal(lookup("pigsty.cc", "2026-11").reason, "month-missing");
  assert.equal(lookup("www.pigsty.cc").status, "unavailable");
  const baidu = lookup("blog.cuger.cn");
  assert.equal(baidu.scope, "publisher-property");
  assert.equal(baidu.timeZone, null);
  assert.equal(baidu.months.at(-1).month, "2023-11");
  assert.equal(baidu.months.at(-1).value, 1833);
  assert.equal(lookup("cuger.cn").status, "unavailable");
  const plausible = lookup("xuanwo.io");
  assert.equal(plausible.scope, "publisher-property");
  assert.equal(plausible.timeZone, "UTC+08:00");
  assert.equal(plausible.months.at(-1).value, 2227);
  assert.equal(lookup("www.xuanwo.io").status, "unavailable");
  const edge = lookup("nextfield.top");
  assert.equal(edge.scope, "edge-zone");
  assert.equal(edge.timeZone, "UTC");
  assert.deepEqual(
    edge.months.map((row) => row.value),
    [5513, 5358],
  );
  assert.equal(lookup("www.nextfield.top").status, "unavailable");
  for (const host of Object.keys(publisherSeries)) {
    const result = disclosureReport(new URL("https://" + host));
    assert.equal(result.source, lookup(host).source);
    assert.equal(result.measuredHost, host);
    assert.equal(result.sourceKind, "public-analytics");
    assert.ok(result.facts[0].label);
    assert.ok(result.note);
    assert.equal(disclosureReport(new URL("https://" + host + "/post")), null);
  }
});

test("history does not fill missing months, split groups, or extrapolate to a parent site", () => {
  assert.deepEqual(
    lookup("www.moecard.app").months.map((r) => r.month),
    ["2026-06", "2026-07", "2026-10"],
  );
  assert.equal(lookup("www.moecard.app", "2026-11").reason, "month-missing");
  assert.equal(lookup("vinci.sdut.edu.cn").months[0].value, 5831);
  assert.equal(lookup("sdut.edu.cn").status, "unavailable");
  assert.equal(lookup("www.nasa.gov").status, "unavailable");
  assert.equal(lookup("blog.diqigan.cn").status, "unavailable");
  assert.equal(lookup("ouest-france.fr").reason, "group-only");
  assert.equal(lookup("www.hoa.moe").reason, "outside-coverage");
  assert.deepEqual(lookup("pengs.top").months, lookup("www.pengs.top").months);
  assert.equal(lookup("www.pengs.top").scope, "host-set");
  assert.equal(lookup("zh.wikipedia.org", "2026-12").status, "unavailable");
  assert.match(
    lookup("zh.wikipedia.org", "2024-02").months[0].sourceUrl,
    /2024020100\/2024022900$/,
  );
  assert.equal(lookup("www.france24.com", "2026-07").months[0].value, 21175623);
  assert.equal(lookup("www.actu.fr", "2026-05").status, "unavailable");
  assert.equal(lookup("sogua.com", "2008-03").months[0].approximate, true);
  assert.equal(lookup("m18.com", "2007-12").scope, "historical-domain");
  for (const [host, month] of [
    ["example.org"],
    ["moecard.app"],
    ["www.moecard.app", "2026-11"],
    ["ouest-france.fr"],
  ]) {
    const data = lookup(host, month);
    assert.ok(schema({ apiVersion: "v1", data }));
    assert.deepEqual(data.months, []);
    assert.equal(historyRows(data)[1][5], undefined);
  }
});

test("history validates before quota and returns matching HTTP, MCP and offline data", async () => {
  for (const month of [
    "2026-01\n",
    "2026-00",
    "2026-13",
    "2026-1",
    "0000-01",
    "",
    false,
    null,
    ["2026-11"],
  ]) {
    assert.throws(() => historyInput({ url: "example.org", month }));
    assert.equal(
      (await dispatch(endpoint, { url: "example.org", month }, {})).status,
      400,
    );
  }
  for (const value of [
    { url: "example.org/path" },
    { url: "https://username:password@example.org" },
    { url: "127.0.0.1" },
    { url: "example.org", scope: "all" },
    { url: "example.org", urls: [] },
  ]) {
    const res = await dispatch(endpoint, value, {});
    assert.equal(res.status, 400);
    assert.doesNotMatch(await res.text(), /password|username/);
  }
  for (const params of [
    "url=abc.com&url=xyz.com",
    "url=abc.com&month=2026-10&month=2026-11",
  ]) {
    assert.equal(
      (await dispatch(endpoint + "?" + params, null, {})).status,
      400,
    );
  }
  let debits = 0;
  const env = {
    DB: {
      prepare() {
        return {
          bind(...params) {
            assert.deepEqual(params.slice(-2), [1, 1]);
            debits++;
            return {
              async all() {
                return { results: [{ bucket: params[0], count: 2 }] };
              },
            };
          },
        };
      },
    },
  };
  const args = {
    url: "https://WWW.MOECARD.APP./?private=secret",
    month: "2026-07",
  };
  const expected = lookup("www.moecard.app", args.month);
  const get = await dispatch(
    endpoint + "?" + new URLSearchParams(args),
    null,
    env,
  );
  const post = await dispatch(endpoint, args, env);
  for (const res of [get, post]) {
    assert.equal(res.status, 200);
    const reply = await res.json();
    assert.ok(schema(reply));
    assert.deepEqual(reply.data, expected);
  }
  const mcp = (input) =>
    dispatch(
      origin + "/mcp",
      {
        jsonrpc: "2.0",
        id: 7,
        method: "tools/call",
        params: { name: "monthly_pageviews", arguments: input },
      },
      env,
    );
  const { result } = await (await mcp(args)).json();
  assert.deepEqual(result.structuredContent, expected);
  assert.deepEqual(JSON.parse(result.content[0].text), expected);
  assert.equal(
    (await (await mcp({ ...args, month: 17 })).json()).error.code,
    -32602,
  );
  assert.ok(
    (await (await mcp({ ...args, month: "2026-13" })).json()).result.isError,
  );
  assert.equal(debits, 3);
  const cli = (...args) =>
    spawnSync(
      process.execPath,
      [
        fileURLToPath(new URL("../scripts/history.mjs", import.meta.url)),
        ...args,
      ],
      { encoding: "utf8" },
    );
  assert.deepEqual(JSON.parse(cli(args.url, args.month).stdout), expected);
  assert.match(
    cli("www.moecard.app", "2026-07", "--csv").stdout,
    /"210","false","Asia\/Shanghai"/,
  );
  const invalid = cli("https://secret:password@example.org/");
  assert.equal(invalid.status, 1);
  assert.doesNotMatch(invalid.stderr, /secret|password/);
});
