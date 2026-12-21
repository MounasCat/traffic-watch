import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { runtime } from "../scripts/runtime.mjs";
import {
  decodeReport,
  directories,
  discover,
  parsePortal,
  reportYear,
  savePortal,
} from "../src/cn-ingest.js";
import {
  annualReportFor,
  annualIndexFor,
  annualIndex,
} from "../src/cn-reports.js";
import { dapUrl, dapReportsFor, parseDap, storeDap } from "../src/dap.js";
import snapshot from "../src/data/dap.json" with { type: "json" };
import { refreshSources, updateStatus } from "../src/updates.js";

const now = Date.parse("2027-01-06T02:00Z");
const portal = "https://www.suzhou.gov.cn/";
const report = portal + "sample.shtml";
const text = `政府网站工作年度报表（2026年度）网站名称苏州市人民政府门户网站
首页网址 https://www.suzhou.gov.cn/ 主办单位 市政府办公室
网站类型政府门户网站 政府网站标识码3205000002
独立用户访问总量（单位：个）7 网站总访问量（单位：次）1,234
信息发布（单位：条）总数99概况类信息更新量1`;

test("declared legacy encodings and HTML spaces preserve report fields", () => {
  const header = new TextEncoder().encode('<meta charset="gb2312">');
  const raw = Uint8Array.from([...header, 0xd6, 0xd0, 0xb9, 0xfa]);
  assert.ok(decodeReport(raw).endsWith("中国"));
  assert.equal(decodeReport(new TextEncoder().encode(text)), text);
  const html = text.replace(
    "政府门户网站",
    "&#9745;政府门户网站□部门网站□专项网站",
  );
  assert.equal(
    parsePortal("2022年2021年2020年依申请信息公开" + html, report, now).pv,
    1234,
  );
  assert.equal(
    parsePortal("政府网站工作年度报表（2025年度）" + html, report, now),
    null,
  );
  assert.equal(
    parsePortal(
      text.replace("网站名称", "&ensp;".repeat(80) + "网站名称"),
      report,
      now,
    ).pv,
    1234,
  );
});

test("annual rollover uses Beijing time and only trusted portal reports", () => {
  const rollover = Date.parse("2026-12-31T16:00Z");
  assert.equal(reportYear(rollover - 1), 2025);
  assert.equal(reportYear(rollover), 2026);
  assert.ok(directories(now).some((s) => s.includes("2026szfwzndbb")));
  assert.deepEqual(
    discover(
      `<a href="/sample.shtml">2026年政府网站工作年度报表</a>
 <a href="https://attacker.example.com/a.pdf">政府网站工作年度报表</a>
 <a href="https://www.yn.gov.cn/x/szbmwzgzbb2026/a.pdf">政府网站工作年度报表</a>
 <a href="https://www.yn.gov.cn/x/yns2026ndzfwzjgbb/x.pdf">政府网站工作年度报表</a>
 <a href="/b.pdf">2025年政府网站工作年度报表</a>
 <a href="/x.pdf">2026年政府网站监管年度报表</a>`,
      portal,
      0,
      now,
    ),
    [report],
  );
  assert.equal(parsePortal(text, report, now).pv, 1234);
  for (const bad of [
    text + text,
    text.replace("2026", "2027"),
    text.replace("2026", "2025"),
    text.replace("1,234", "5"),
    text.replace("门户网站 政府", "部门网站 政府"),
    text.replace("3205000002", "1200000000"),
    text.replace("www.suzhou", "other.suzhou"),
  ])
    assert.equal(parsePortal(bad, report, now), null);
});

function dap(date) {
  return {
    name: "top-100000-domains-30-days",
    taken_at: date + "T01:00:00Z",
    query: { dateRanges: [{ startDate: "30daysAgo", endDate: "yesterday" }] },
    data: Object.keys(snapshot.hosts).map((hostname) => ({
      hostname,
      visits: "17",
      pageviews: "24",
    })),
  };
}
test("leased refresh, additive annual records, partial failure and monotone exact-host dates", async () => {
  const mf = runtime("updates", { databaseOnly: true });
  try {
    const db = await mf.getD1Database("DB");
    const migration = await readFile(
      new URL("../drizzle/0004_updates.sql", import.meta.url),
      "utf8",
    );
    for (const sql of migration.split("--> statement-breakpoint"))
      await db.prepare(sql).run();
    const history = await readFile(
      new URL("../drizzle/0007_dap_history.sql", import.meta.url),
      "utf8",
    );
    for (const sql of history.split("--> statement-breakpoint"))
      await db.prepare(sql).run();
    const seen = new Set();
    const fetcher = async (url) => {
      assert.ok(!seen.has(url));
      seen.add(url);
      if (url === dapUrl) return Response.json(dap("2027-01-05"));
      if (url === report) return new Response(text);
      if (url === directories(now)[0])
        return new Response(null, { status: 429 });
      return new Response(
        '<a href="' + report + '">2026年政府网站工作年度报表</a>',
      );
    };
    // A blocked fetch holds the batch lease. A second caller must do no I/O.
    const started = Promise.withResolvers(),
      gate = Promise.withResolvers();
    const active = refreshSources(db, now, async (url) => {
      started.resolve();
      await gate.promise;
      return fetcher(url);
    });
    await started.promise;
    const second = await refreshSources(db, now, fetcher);
    gate.resolve();
    await active;
    assert.equal(second.checked, 0);
    assert.equal(second.inFlight, 6);
    await db
      .prepare(
        "INSERT INTO source_jobs(url,depth,season,outcome,due) VALUES (?,1,2026,'running',?)",
      )
      .bind(portal + "interrupted.pdf", now)
      .run();
    for (let i = 0; i < 15; i++)
      if (!(await refreshSources(db, now, fetcher)).pending) break;
    const state = await updateStatus(db, now);
    assert.equal(state.pending, 0);
    assert.equal(state.annual.failed, 2);
    assert.equal(
      (
        await db
          .prepare("SELECT outcome FROM source_jobs WHERE url=?")
          .bind(portal + "interrupted.pdf")
          .first()
      ).outcome,
      "failed:interrupted",
    );
    assert.equal(state.annual.added, 1);
    assert.equal(state.dap.period, "2027-01-04");
    assert.equal((await refreshSources(db, now, fetcher)).checked, 0);
    const row = parsePortal(text, report, now);
    assert.equal(await savePortal(db, row), "verified");
    assert.equal(await savePortal(db, { ...row, pv: 100 }), "conflict");
    assert.equal((await annualIndexFor(db)).length, annualIndex().length + 1);
    const gov = await annualReportFor(db, new URL(portal));
    assert.equal(gov.facts[0].value, 1234);
    assert.equal(gov.years[1][1], 19519093);
    assert.equal(
      await annualReportFor(db, new URL("https://data.suzhou.gov.cn/")),
      null,
    );
    const nasa = new URL("https://www.nasa.gov");
    const [live, study] = await dapReportsFor(db, nasa);
    assert.equal(live.periodStart, "2026-12-06");
    assert.equal(live.facts[1].value, 24);
    assert.equal(study.asOf, snapshot.end);
    const incoming = dap("2027-01-06");
    incoming.data = incoming.data.filter((r) => r.hostname !== nasa.hostname);
    await storeDap(db, incoming, now);
    assert.equal((await dapReportsFor(db, nasa))[0].asOf, "2027-01-04");
    assert.equal(
      (await dapReportsFor(db, new URL("https://nasa.gov")))[0].asOf,
      "2027-01-05",
    );
    const stale = (await dapReportsFor(db, nasa))[0];
    assert.equal(stale.datasetEnd, "2027-01-05");
    assert.deepEqual(
      stale.windows.map((x) => x.end),
      [snapshot.end, "2027-01-04"],
    );
    const exact = (await dapReportsFor(db, new URL("https://nasa.gov")))[0];
    assert.deepEqual(
      exact.windows.map((x) => x.end),
      [snapshot.end, "2027-01-04", "2027-01-05"],
    );
    assert.equal(await storeDap(db, incoming, now), "unchanged");
    assert.equal(
      (await db.prepare("SELECT COUNT(*) AS n FROM dap_history").first()).n,
      32,
    );
    await assert.rejects(storeDap(db, dap("2027-01-05"), now), /older/);
    assert.throws(() => parseDap({ ...incoming, data: [] }, now), /coverage/);
    assert.throws(() => parseDap(dap("2027-01-07"), now), /format/);
    const retry = await refreshSources(
      db,
      now + 86400000,
      async () => new Response(null, { status: 503 }),
    );
    assert.equal(retry.failed, retry.checked);
    assert.equal(retry.dap.period, "2027-01-05");
    assert.equal(retry.dap.outcome, "failed:http-503");
    await storeDap(db, dap("2027-04-06"), Date.parse("2027-04-06T02:00Z"));
    assert.deepEqual(
      (await dapReportsFor(db, nasa))[0].windows.map((x) => x.end),
      ["2027-04-05"],
    );
    assert.equal(
      (await db.prepare("SELECT COUNT(*) AS n FROM dap_history").first()).n,
      0,
    );
    assert.equal(
      (await annualReportFor(db, new URL(portal))).facts[0].value,
      1234,
    );
  } finally {
    await mf.dispose();
  }
});

test("municipal indexes roll over and embedded Benxi PDFs stay on the official host", () => {
  const index = "https://www.benxi.gov.cn/zw/zfwzjggz/ndbb";
  const article = index + "/content_999999";
  const file =
    "/Upload/main/ContentManage/Article/File/2027/01/16/report_tb_2105210003(1).pdf";
  assert.ok(directories(now).includes(index));
  assert.ok(
    directories(now).includes(
      "https://www.jz.gov.cn/zwgk/zfwzndbb1/n2026/xqwzndbb.htm",
    ),
  );
  assert.deepEqual(
    discover(
      `<a href="${article}">本溪满族自治县人民政府网站工作年度报表（2026年度）</a>`,
      index,
      0,
      now,
    ),
    [article],
  );
  const html = `<img data-powerurl="${file}"><img data-powerurl="https://example.org${file}"><img data-powerurl="/other.pdf">`;
  assert.deepEqual(discover(html, article, 1, now), [
    "https://www.benxi.gov.cn" + file,
  ]);
  assert.deepEqual(discover(html, index, 0, now), []);
  assert.deepEqual(discover(html, portal, 1, now), []);
});
