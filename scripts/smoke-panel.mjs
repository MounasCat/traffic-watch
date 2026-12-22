// Exercise the built Worker and both responsive layouts, with all providers offline.
import assert from "node:assert/strict";
import { readdir, readFile } from "node:fs/promises";
import { chromium } from "playwright";
import { runtime, Response } from "../live/scripts/runtime.mjs";
import forecast from "../live/src/data/wiki-forecast.json" with { type: "json" };

const worker = runtime("panel-smoke", {
  outboundService: async () => new Response(null, { status: 404 }),
  host: "127.0.0.1",
  port: 0,
});
let browser;
try {
  const db = await worker.getD1Database("DB");
  for (const file of (await readdir("live/drizzle"))
    .filter((file) => file.endsWith(".sql"))
    .sort()) {
    const sql = await readFile("live/drizzle/" + file, "utf8");
    for (const statement of sql.split("--> statement-breakpoint"))
      await db.prepare(statement).run();
  }
  const origin = (await worker.ready).origin;
  browser = await chromium.launch({
    executablePath: process.env.CHROMIUM_PATH,
  });
  for (const [width, colorScheme] of [
    [390, "dark"],
    [820, "light"],
    [1366, "light"],
  ]) {
    // The layouts share a single ephemeral Miniflare IP. Give each suite a
    // fresh budget, keeping production caps and the rate-limit tests unchanged.
    await db.prepare("DELETE FROM request_budget").run();
    const page = await browser.newPage({
      viewport: { width, height: 880 },
      colorScheme,
      reducedMotion: "reduce",
    });
    const errors = [];
    page.on("pageerror", (error) => errors.push(error.message));
    page.on("response", (res) => {
      if (res.status() === 429 && new URL(res.url()).origin === origin)
        errors.push("Local test budget exhausted");
    });
    page.setDefaultTimeout(8500);
    await page.route("**/*", (route) =>
      new URL(route.request().url()).origin === origin
        ? route.continue()
        : route.abort(),
    );
    await page.goto(origin + "/#annual");
    await page.locator("#cn-list tr").first().waitFor();
    const checkWidth = async () =>
      assert.ok(
        await page.evaluate(
          () => document.documentElement.scrollWidth <= innerWidth,
        ),
      );
    await checkWidth();
    if (process.env.PANEL_SCREENSHOTS)
      await page.screenshot({
        path: process.env.PANEL_SCREENSHOTS + "/government-" + width + ".png",
      });
    await page.selectOption("#cn-sector", "教育科技");
    await page.fill("#cn-search", "edu.xa.gov.cn");
    await page.selectOption("#cn-year", "2025");
    assert.match(await page.locator("#cn-list").textContent(), /817,566/);
    await page.click("#cn-university");
    await page.selectOption("#cn-sector", "苏州大学");
    assert.equal(await page.locator("#cn-list tr").count(), 4);
    await checkWidth();
    if (process.env.PANEL_SCREENSHOTS)
      await page.screenshot({
        path: process.env.PANEL_SCREENSHOTS + "/campus-" + width + ".png",
      });
    await page.locator('#cn-list [href="/lookup/rsc.suda.edu.cn"]').click();
    await page.locator("#campus-series").waitFor();
    assert.match(await page.locator("#facts-grid").textContent(), /107.03万次/);
    await page.goto(origin + "/lookup/www.suda.edu.cn");
    await page.locator("#campus-related").waitFor();
    assert.equal(await page.locator("#campus-related a").count(), 2);
    assert.match(await page.locator("#industry").textContent(), /高等教育/);
    assert.equal(await page.locator("#domestic-estimate").isVisible(), false);
    assert.equal(await page.locator("#pv-summary").isVisible(), false);
    assert.equal(await page.locator("#campus-series").isVisible(), false);
    await page.locator("#reach").waitFor();
    assert.match(await page.locator("#reach").innerText(), /第 47/);
    assert.match(
      await page.locator("#reach").innerText(),
      /主站进入前 50,000 档/,
    );
    assert.match(
      await page.locator("#reach .reach-history").innerText(),
      /gsas\.yjs\.suda\.edu\.cn/,
    );
    assert.equal(await page.locator("#reach .reach-case").count(), 0);
    await page.goto(origin + "/lookup/zsb.jmu.edu.cn");
    await page.locator("#site-evidence summary").first().click();
    assert.match(await page.locator("#facts-grid").innerText(), /约9.24万/);
    assert.match(await page.locator("#site-evidence").innerText(), /7月21日/);
    await checkWidth();
    await page.goto(origin + "/lookup/forum.cocos.org");
    await page.locator("#cn-site-check").waitFor();
    assert.match(await page.locator("#facts-grid").textContent(), /148,610/);
    await checkWidth();
    await page.goto(origin + "/lookup/36kr.com");
    await page.locator("#reach summary").first().click();
    assert.match(await page.locator("#reach").innerText(), /2,184,848/);
    await checkWidth();
    await page.goto(origin + "/lookup/www.fudan.edu.cn");
    await page.locator("#campus-series").waitFor();
    await checkWidth();
    if (process.env.PANEL_SCREENSHOTS)
      await page.screenshot({
        path: process.env.PANEL_SCREENSHOTS + "/report-" + width + ".png",
      });
    assert.equal(await page.locator("#signal-evidence").isVisible(), false);
    await page.goto(origin + "/lookup/www.suzhou.gov.cn");
    await page.locator("#signal-evidence summary").click();
    assert.match(
      await page.locator("#domestic-estimate").textContent(),
      /2026 年 · 持平/,
    );
    assert.match(await page.locator("#facts-grid").textContent(), /19,519,093/);
    assert.match(
      await page.locator("#signal-evidence").textContent(),
      /128,968/,
    );
    await checkWidth();
    await page.goto(origin + "/lookup/www.wuhan.gov.cn");
    await page.locator("#domestic-estimate").waitFor();
    assert.match(
      await page.locator("#domestic-estimate").textContent(),
      /地市级门户/,
    );
    await checkWidth();
    if (process.env.PANEL_SCREENSHOTS)
      await page.screenshot({
        path: process.env.PANEL_SCREENSHOTS + "/portal-" + width + ".png",
      });
    await page.goto(origin + "/lookup/www.gddongyuan.gov.cn");
    await page.getByText(/4 个同地市县区年报/).waitFor();
    assert.equal(await page.locator("#domestic-estimate a").count(), 5);
    await checkWidth();
    await page.goto(origin + "/lookup/racingsportscars.com");
    await page
      .getByText(/捷克当地自然日/)
      .first()
      .waitFor();
    await checkWidth();
    await page.goto(origin + "/lookup/www.jingjiang.gov.cn");
    await page
      .locator("#facts-grid")
      .getByText(/4,236,219/)
      .first()
      .waitFor();
    assert.equal(await page.locator("#domestic-estimate").isVisible(), false);
    await page.goto(origin + "/lookup/www.qiaojia.gov.cn");
    await page.getByText(/同城增速估算/).waitFor();
    assert.equal(await page.locator("#domestic-estimate a").count(), 9);
    await checkWidth();
    await page.goto(origin + "/lookup/www.ahhs.gov.cn");
    await page.getByText(/不提供单点估算/).waitFor();
    await checkWidth();
    await page.goto(origin + "/lookup/www.lemonde.fr");
    await page.getByText("ACPM · 月度认证", { exact: true }).first().waitFor();
    assert.match(
      await page.locator("#facts-grid").textContent(),
      /323,007,866/,
    );
    await page.goto(origin + "/lookup/ouest-france.fr");
    await page.locator("#sector-related").waitFor();
    assert.match(
      await page.locator("#sector-related").textContent(),
      /3 个域名合计/,
    );
    await page.goto(origin + "/lookup/www.hdu.edu.cn");
    await page.locator("#campus-related").waitFor();
    assert.match(
      await page.locator("#campus-related").textContent(),
      /超过1984.1万次/,
    );
    assert.equal(await page.locator("#sector-related").isVisible(), false);
    await page.goto(origin + "/#models");
    await page.selectOption("#depth-study select", "1");
    assert.match(await page.locator("#depth-study").innerText(), /1.218 倍/);
    await checkWidth();
    await page.selectOption("#transfer-method", "transfer2");
    assert.match(
      await page.locator("#transfer-study").textContent(),
      /1.616 倍/,
    );
    await page.selectOption("#transfer-target", "bjtzh.gov.cn");
    assert.equal(await page.locator("#transfer-study a").count(), 3);
    await page.selectOption("#transfer-method", "blend");
    assert.match(
      await page.locator("#transfer-study").textContent(),
      /1.389 倍/,
    );
    await checkWidth();
    await page.selectOption("#cn-sites-group", "campus");
    assert.match(
      await page.locator("#cn-sites-study").textContent(),
      /1.132 倍/,
    );
    await page.selectOption("#cn-sites-group", "paired");
    assert.match(
      await page.locator("#cn-sites-study").textContent(),
      /1.208 倍/,
    );
    await checkWidth();
    await page.selectOption("#reach-group", "lean");
    await page.locator("#reach-cost summary").click();
    await page.locator("#reach-cost table").waitFor({ state: "visible" });
    assert.match(await page.locator("#reach-cost").innerText(), /144\.6/);
    await page.locator("#reach-vendor summary").click();
    await page.locator("#reach-vendor p").first().waitFor({ state: "visible" });
    assert.match(
      await page.locator("#reach-vendor").innerText(),
      /本项目 13 个，Semrush 推算 8 个/,
    );
    await checkWidth();
    await page.selectOption("#reach-group", "lean_all");
    assert.match(
      await page.locator("#reach-study").textContent(),
      /146 \/ 171/,
    );
    await page.selectOption("#reach-group", "lean_oct");
    assert.match(await page.locator("#reach-study").textContent(), /27 \/ 38/);
    assert.equal(await page.locator("#reach-vendor").isVisible(), false);
    await page.selectOption("#reach-group", "us");
    assert.match(await page.locator("#reach-study").textContent(), /1.630 倍/);
    await page.selectOption("#reach-group", "commerce");
    assert.match(await page.locator("#reach-study").textContent(), /1.731 倍/);
    await page.selectOption("#reach-group", "education");
    assert.match(
      await page.locator("#reach-study").textContent(),
      /不能代表中国高校/,
    );
    await checkWidth();
    await page.selectOption("#recovery-group", "us-absent");
    assert.match(
      await page.locator("#recovery-study").textContent(),
      /多源模型的中位误差更大/,
    );
    await checkWidth();
    await page.selectOption("#recovery-group", "cn");
    assert.match(
      await page.locator("#recovery-study").textContent(),
      /1.826 倍/,
    );
    await page.locator(".hz-tabs button").last().click();
    await page.selectOption("#hz-method", "bayes");
    assert.match(await page.locator("#hz-check").textContent(), /337,857,458/);
    await page.selectOption("#hz-source", "me");
    await page.fill("#hz-input", "1\n\n3");
    assert.equal(await page.locator("#hz-output").isVisible(), false);
    await page.fill("#hz-input", Array(150).fill(100).join("\n"));
    assert.match(await page.locator("#hz-estimate").textContent(), /3,000 PV/);
    await checkWidth();
    await page.selectOption("#pr-task", "fixed");
    assert.match(await page.locator("#pr-after").textContent(), /1.389/);
    await page.selectOption("#pr-task", "fr");
    assert.match(await page.locator("#pr-after").textContent(), /1.418/);
    await page.selectOption("#pr-task", "cz");
    await page.selectOption("#pr-method", "cat");
    assert.match(await page.locator("#pr-after").textContent(), /1.871/);
    await page.locator("#pr-calculator summary").click();
    await page.locator("#pr-form button").click();
    assert.match(await page.locator("#pr-out").textContent(), /第四天预测/);
    await checkWidth();
    await page.selectOption("#domestic-field-site", {
      label: "青阳县人民政府",
    });
    assert.match(
      await page.locator(".domestic-field").textContent(),
      /5,242,563/,
    );
    await page.selectOption("#domestic-field-site", {
      label: "连云港市人民政府",
    });
    assert.match(
      await page.locator(".domestic-field").textContent(),
      /16,719,360/,
    );
    await page.selectOption("#domestic-field-site", {
      label: "靖江市人民政府",
    });
    assert.match(
      await page.locator(".domestic-field").textContent(),
      /4,236,219/,
    );
    await page.selectOption("#domestic-scope", "growth");
    assert.match(await page.locator("#domestic-study").textContent(), /111 站/);
    await checkWidth();
    await page.selectOption("#domestic-scope", "county");
    assert.match(await page.locator("#domestic-study").textContent(), /184 站/);
    await page.selectOption("#domestic-scope", "department2025");
    assert.match(await page.locator("#domestic-study").textContent(), /129 站/);
    await checkWidth();
    await page.locator("#sector-scope").waitFor();
    assert.equal(await page.locator("#sector-site option").count(), 269);
    assert.match(await page.locator("#sector-pv").textContent(), /323,007,866/);
    await page.selectOption("#sector-scope", "education");
    assert.match(await page.locator("#sector-period").textContent(), /81 个/);
    await page.selectOption("#sector-scope", "public");
    assert.match(
      await page.locator("#sector-local-median").textContent(),
      /1\.569/,
    );
    await page.selectOption("#sector-site", "0");
    await checkWidth();
    if (process.env.PANEL_SCREENSHOTS)
      await page.locator("#sector-study").screenshot({
        path: process.env.PANEL_SCREENSHOTS + "/transfer-" + width + ".png",
      });

    await page.selectOption("#signal-site", "www.suzhou.gov.cn");
    assert.match(
      await page.locator("#signal-actual").textContent(),
      /19,519,093/,
    );
    await page.locator("#signals").scrollIntoViewIfNeeded();
    await checkWidth();
    if (process.env.PANEL_SCREENSHOTS) {
      await page.locator("#signals").screenshot({
        path: process.env.PANEL_SCREENSHOTS + "/signals-" + width + ".png",
      });
    }
    assert.equal(await page.locator("#signal-years tr").count(), 3);
    await page.locator("#signals details summary").click();
    await page.locator("#signal-years").waitFor();
    assert.ok(
      await page
        .locator("#signal-history .table-shell")
        .evaluate((el) => el.scrollWidth <= el.clientWidth + 1),
    );
    await checkWidth();
    await page.selectOption("#signal-scope", "cn/previous");
    assert.equal(await page.locator("#signal-site option").count(), 307);
    await page.selectOption("#signal-scope", "us/sparse");
    assert.equal(await page.locator("#signal-site option").count(), 211);
    await page.selectOption("#signal-scope", "us/withSearch");
    assert.equal(await page.locator("#signal-history").isVisible(), false);
    await page.selectOption("#signal-site", "nasa.gov");
    assert.match(await page.locator("#signal-values").textContent(), /25,223/);
    assert.equal(await page.locator("#signal-links a").count(), 5);
    await checkWidth();
    assert.ok(
      await page
        .locator("#signals > .table-shell")
        .evaluate((el) => el.scrollWidth <= el.clientWidth + 1),
    );
    await page.selectOption("#signal-scope", "matched/all");
    assert.match(
      await page.locator("#signal-rows tr").first().textContent(),
      /1\.771/,
    );
    for (const choice of ["cold2025", "forward2024"]) {
      await page.selectOption("#cn-split", choice);
      assert.equal(
        await page.locator("#cn-rows tr").count(),
        choice.startsWith("cold") ? 4 : 3,
      );
      assert.ok(
        (await page.locator("#cn-scope").textContent()).includes(
          choice.slice(-4),
        ),
      );
    }
    await page.locator("#wiki-split").selectOption("unseen");
    assert.ok(
      (await page.locator("#wiki-scope").textContent()).includes(
        forecast.unseen.projects + " 个站点",
      ),
    );
    assert.equal(await page.locator("#wiki-results tr").count(), 4);
    assert.equal(await page.locator("#pv-results tr").count(), 4);
    assert.ok(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    );
    await page
      .locator('#models [data-source="https://zh.wikipedia.org/"]')
      .first()
      .click();
    await page
      .getByText("Wikimedia · 30 天快照", { exact: true })
      .first()
      .waitFor();
    assert.match(await page.locator("#facts-grid").textContent(), /期初预测/);
    await page.locator("#hz-report summary").click();
    assert.match(await page.locator("#hz-report").innerText(), /30 天合计/);
    await page.goto(origin + "/lookup/nju.edu.cn");
    await page.locator("#pv-action").click();
    await page.selectOption("#pv-scope-select", "pro");
    await page.fill("#pv-visits", "10000");
    await page.click("#pv-form button");
    assert.match(await page.locator("#pv-output").textContent(), /校准样本少/);
    await page.locator("#pv-scope-select").selectOption("host");
    await page.locator("#pv-visits").fill("10000");
    await page.locator("#pv-form button").click();
    await page.locator("#pv-output").waitFor();
    assert.match(await page.locator("#pv-output").textContent(), /单主机/);
    assert.ok(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    );
    assert.deepEqual(errors, []);
    console.log(width, colorScheme, "OK");
    await page.close();
  }
} finally {
  await browser?.close();
  await worker.dispose();
}
