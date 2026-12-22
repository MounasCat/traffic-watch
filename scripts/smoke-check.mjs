// Test the downloadable release itself, without a server or network.
import assert from "node:assert/strict";
import { chromium } from "playwright";
import { readFile } from "node:fs/promises";
import { resolve } from "node:path";

const html = await readFile(
  resolve(process.argv[2] ?? "dist/traffic-watch-check.html"),
  "utf8",
);
const english = await readFile(
  resolve(process.argv[3] ?? "dist/traffic-watch-en.html"),
  "utf8",
);
const browser = await chromium.launch({
  executablePath: process.env.CHROMIUM_PATH || undefined,
});
try {
  for (const width of [390, 820, 1366]) {
    const errors = [];
    async function newDocument(contents) {
      const page = await browser.newPage({
        viewport: { width, height: 920 },
        offline: true,
        colorScheme: width === 820 ? "dark" : "light",
      });
      page.on("request", (req) => {
        errors.push(req.url());
      });
      page.on("pageerror", (err) => errors.push(err.message));
      page.on("console", (msg) => {
        if (msg.type() === "error") errors.push(msg.text());
      });
      page.setDefaultTimeout(4000);
      await page.setContent(contents);
      return page;
    }
    let page = await newDocument(html);
    assert.deepEqual(errors, []);
    const fits = async () =>
      assert.ok(
        await page.evaluate(
          () => document.documentElement.scrollWidth <= innerWidth,
        ),
        "horizontal overflow at " + width,
      );
    await fits();
    await page.click('[data-site="blog.diqigan.cn"]');
    await page.waitForSelector("#actual");
    assert.match(await page.innerText("#point"), /3,269/);
    await page.check("#match");
    await page.fill("#actual", "4176");
    await page.click("#measure button");
    assert.match(await page.innerText("#outcome"), /低估/);
    assert.doesNotMatch(
      await page.inputValue("#summary"),
      /blog|4176|4,176|3,269|3269/,
    );
    await fits();
    await page.click('[data-site="pengs.top"]');
    assert.match(await page.innerText("#point"), /2,301/);
    assert.equal(await page.isVisible("#actual"), false);
    assert.equal(await page.inputValue("#actual"), "");
    await page.click('[data-site="v2ex.com"]');
    assert.equal(await page.locator("#scenarios button").count(), 2);
    await page.locator("#scenarios button").last().click();
    await fits();
    await page.fill("#domain", "not-in-snapshot.example.org");
    await page.click("#lookup button");
    assert.match(await page.innerText("#point"), /暂无/);
    assert.deepEqual(errors, []);
    await page.close();
    page = await newDocument(english);
    assert.deepEqual(errors, []);
    await page.click('[data-host="blog.diqigan.cn"]');
    assert.match(await page.innerText("#reports"), /3,269 PV/);
    await fits();
    await page.click('[data-host="pengs.top"]');
    assert.match(await page.innerText("#reports"), /2,301 PV/);
    assert.deepEqual(errors, []);
    await page.close();
    console.log(width, "offline OK");
  }
} finally {
  await browser.close();
}
