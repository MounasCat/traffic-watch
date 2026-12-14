import assert from "node:assert/strict";
import test from "node:test";
import { domainReferences } from "../src/domain-references.js";
import { requestJson } from "../src/public-analytics.js";

const absent = () => new Response(null, { status: 404 });
const read = async (host, fetcher) =>
  Object.fromEntries(
    (await domainReferences(new URL(host), fetcher)).map((r) => [r.source, r]),
  );

test("ordinary domains expose archive dates, domain ranks and sampled external links with independent scope", async () => {
  const address = "https://www.suda.edu.cn/news";
  const rows = await read(address, async (address) => {
    const url = new URL(address);
    if (url.hostname === "tranco-list.eu")
      return Response.json({
        domain: "suda.edu.cn",
        ranks: [
          { date: "2026-12-10", rank: 39005 },
          { date: "2026-12-12", rank: 39111 },
        ],
      });
    if (url.hostname === "archive.org") {
      assert.equal(url.searchParams.get("url"), "https://www.suda.edu.cn/news");
      const stamp = url.searchParams.has("timestamp")
        ? "19970201093000"
        : "20261201093000";
      return Response.json({
        archived_snapshots: {
          closest: {
            status: "200",
            available: true,
            url:
              "http://web.archive.org/web/" +
              stamp +
              "/https://www.suda.edu.cn/news",
            timestamp: stamp,
          },
        },
      });
    }
    if (url.hostname === "zh.wikipedia.org") {
      assert.equal(url.searchParams.get("euprotocol"), "https");
      return Response.json({
        continue: { eucontinue: "more" },
        query: {
          exturlusage: [
            { pageid: 5, url: "https://dept.suda.edu.cn/a" },
            { pageid: 5, url: "https://suda.edu.cn/b" },
            { pageid: 9, url: "https://unrelated.example.org" },
          ],
        },
      });
    }
    return absent();
  });
  assert.equal(rows.Tranco.report.listing.rank, 39111);
  assert.equal(rows.Tranco.report.listing.history.length, 2);
  assert.equal(rows["Majestic Million"].report.measuredHost, "suda.edu.cn");
  assert.equal(
    rows["Internet Archive"].report.sourceUrl.startsWith(
      "https://web.archive.org/",
    ),
    true,
  );
  assert.deepEqual(
    rows["Internet Archive"].report.facts.map((f) => f.value),
    ["2026-12-01", "1997-02-01"],
  );
  assert.equal(rows["Wikipedia 外链索引"].report.facts[0].value, 1);
  assert.match(rows["Wikipedia 外链索引"].report.note, /另一语言/);
});

test("CrUX matches the exact origin, keeping independent tenants and protocols separate", async () => {
  const included = await read("https://www.google.com/maps", absent);
  assert.equal(
    included["CrUX 月度榜单"].report.measuredHost,
    "https://www.google.com",
  );
  assert.equal(included["CrUX 月度榜单"].report.metric, "origin-rank");
  const absentOrigin = await read(
    "https://unknown-fqdn-8723.google.com/",
    absent,
  );
  assert.equal(absentOrigin["CrUX 月度榜单"].status, "out-of-coverage");
  assert.equal(
    absentOrigin["Majestic Million"].report.measuredHost,
    "google.com",
  );
});

test("RDAP discovers the correct registry and exports only registration event dates", async () => {
  const fetcher = async (address) => {
    if (address === "https://data.iana.org/rdap/dns.json")
      return Response.json({
        services: [[["com"], ["https://registry.example.com/rdap/"]]],
      });
    if (address === "https://registry.example.com/rdap/domain/example.com")
      return Response.json({
        ldhName: "EXAMPLE.COM",
        entities: [{ name: "private" }],
        events: [
          { eventAction: "registration", eventDate: "1995-08-14T04:00:00Z" },
        ],
      });
    return absent();
  };
  const rows = await read("https://dept.example.com/", fetcher);
  const report = rows["注册局 RDAP"].report;
  assert.deepEqual(report.facts, [
    { label: "注册日期", unit: "", value: "1995-08-14" },
  ]);
  assert.equal(report.measuredHost, "example.com");
  assert.doesNotMatch(JSON.stringify(report), /private/);
  const tenant = await read("https://my-example.github.io/", fetcher);
  assert.equal(tenant["注册局 RDAP"].status, "missing");
});

test("network failures preserve independent reports and do not turn into zero visits", async () => {
  const fail = () => {
    throw new TypeError("network unavailable");
  };
  const rows = await read("https://www.suda.edu.cn/", fail);
  assert.equal(rows["Internet Archive"].status, "unavailable");
  assert.equal(rows["Wikipedia 外链索引"].status, "unavailable");
  assert.equal(rows.Tranco.report.sourceKind, "ranking");
  assert.equal(rows["Majestic Million"].report.summary, undefined);
  assert.equal(
    (await requestJson(fail, new URL("https://example.com"))).status,
    "unavailable",
  );
});
