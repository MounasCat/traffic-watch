import assert from "node:assert/strict";
import { chromium } from "playwright";

const origin = process.env.TRAFFIC_WATCH_URL ?? "http://127.0.0.1:3000/";
const request = await fetch(new URL("data/index.json", origin));
assert.ok(request.ok, `Could not load manifest from ${origin}`);
const manifest = await request.json();
const browser = await chromium.launch({
  executablePath: process.env.CHROMIUM_PATH || undefined,
});
try {
  const errors = [];
  const page = await browser.newPage({
    viewport: { width: 1440, height: 1050 },
  });
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("response", (response) => {
    if (!response.ok() && !response.url().endsWith("/favicon.ico"))
      errors.push(response.url());
  });
  await page.goto(origin);
  await page.waitForFunction(() => !document.querySelector("#play").disabled);
  assert.equal(
    await page.locator("#dataset").inputValue(),
    manifest.default_series,
  );
  assert.equal(
    await page.locator("#dataset option").count(),
    manifest.series.length,
  );
  assert.equal(
    await page.locator("#method").inputValue(),
    manifest.benchmark.default_method,
  );
  assert.equal(
    await page.locator("#quantile").inputValue(),
    manifest.benchmark.operating_point,
  );
  assert.equal(
    await page.locator("#result-rows tr").count(),
    Object.keys(manifest.benchmark.methods).length,
  );

  await page.locator("#chart").hover({ position: { x: 300, y: 120 } });
  assert(await page.locator("#tooltip").isVisible());
  await page.locator("#first").click();
  assert.equal(await page.locator("#cursor").inputValue(), "0");
  await page.locator("#play").click();
  await page.waitForFunction(
    () => Number(document.querySelector("#cursor").value) >= 2,
  );
  await page.locator("#play").click();
  const pausedAt = await page.locator("#cursor").inputValue();
  await page.waitForTimeout(280);
  assert.equal(await page.locator("#cursor").inputValue(), pausedAt);

  const alternate =
    manifest.series.find((series) => series.source === "nab") ??
    manifest.series.at(-1);
  const loaded = page.waitForResponse((response) =>
    response.url().endsWith(`/data/${alternate.file}`),
  );
  await page.locator("#dataset").selectOption(alternate.id);
  assert((await loaded).ok());
  await page.waitForFunction(
    (title) =>
      document.querySelector("#chart-title").textContent.includes(title),
    alternate.title,
  );
  await page.locator("#range").selectOption("all");
  const method = Object.keys(manifest.benchmark.methods)[0];
  const q = manifest.benchmark.thresholds[0];
  await page.locator("#method").selectOption(method);
  await page.locator("#quantile").selectOption(q);

  if (manifest.benchmark.request_series_count) {
    await page.locator("#scope").selectOption("request_series");
    const metrics = manifest.benchmark.request_series[method][q];
    assert.match(
      await page.locator("#result-rows tr.active").textContent(),
      new RegExp(`${metrics.detected} / ${metrics.events}`),
    );
  }
  const first = page.locator("#alert-list button").first();
  if (await first.count()) {
    await first.click();
    assert.equal(
      await page.locator("#alert-list button[aria-current=true]").count(),
      1,
    );
  }
  await page.setViewportSize({ width: 390, height: 844 });
  await page.waitForFunction(
    () => document.documentElement.scrollWidth <= innerWidth,
  );
  assert.deepEqual(errors, []);
  console.log("Browser smoke passed on desktop and mobile.");
} finally {
  await browser.close();
}
