// Exercise the actual distribution files without a server or external data.
// This is a DOM and content-policy check, not a visual browser test.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFile } from "node:fs/promises";
import { setImmediate } from "node:timers/promises";
import { createContext, runInContext } from "node:vm";
import { parseHTML } from "linkedom";

const pages = ["batch", "batch-en", "check", "check-en", "en", "check-url"];
const names = pages.map((s) => "traffic-watch-" + s + ".html");
const folder = new URL("../../dist/", import.meta.url);
for (const name of names) {
  const html = await readFile(new URL(name, folder), "utf8");
  const { document, window } = parseHTML(html);
  const byId = (id) => document.getElementById(id);
  const policy = document.querySelector(
    'meta[http-equiv="Content-Security-Policy"]',
  ).content;
  for (const directive of [
    "connect-src",
    "form-action",
    "default-src",
    "base-uri",
  ])
    assert.ok(policy.split(/;\s*/).includes(directive + " 'none'"));
  for (const a of document.querySelectorAll("a[href]")) {
    const href = a.getAttribute("href").split("#")[0];
    if (href && !href.startsWith("https://"))
      assert.ok(names.includes(href), name + " links to " + href);
  }
  const calls = [];
  const env = createContext({
    document,
    window,
    URL,
    URLSearchParams,
    TextEncoder,
    TextDecoder,
    AbortController,
    structuredClone,
    atob,
    btoa,
    navigator: { language: "en" },
    fetch: () => {
      calls.push("fetch");
      throw new Error("No network");
    },
  });
  for (const node of document.querySelectorAll("style, script")) {
    const script = node.localName === "script";
    if (script && node.getAttribute("type") === "application/json") continue;
    const directive = policy
      .split(/;\s*/)
      .find((s) => s.startsWith(script ? "script-src " : "style-src "));
    const digest = createHash("sha256")
      .update(node.textContent)
      .digest("base64");
    assert.ok(
      directive.split(" ").includes("'sha256-" + digest + "'"),
      name + " invalid inline hash",
    );
    if (script)
      runInContext(node.textContent, env, { filename: name, timeout: 10000 });
  }
  const submit = async (id) => {
    const event = new window.Event("submit", { cancelable: true });
    byId(id).dispatchEvent(event);
    assert.equal(event.defaultPrevented, true);
    await setImmediate();
  };
  if (name.endsWith("-check-url.html")) {
    assert.doesNotMatch(policy, /unsafe-inline/);
    assert.equal(byId("factor").textContent, "2,041.73×");
    assert.equal(byId("nestedHits").textContent, "24/45");
    byId("publisher").click();
    assert.equal(byId("factor").textContent, "1.15×");
    byId("language").click();
    assert.equal(document.documentElement.lang, "zh-CN");
  } else if (name.includes("-batch")) {
    byId("audit-sample").click();
    await submit("audit-form");
    assert.equal(
      byId("audit-results").hidden,
      false,
      byId("audit-message").textContent,
    );
    assert.match(byId("audit-content").textContent, /3,269/);
    assert.equal(byId("audit-content").querySelectorAll("meter").length, 2);
    byId("audit-text").value = "vinci.sdut.edu.cn";
    await submit("audit-form");
    assert.match(byId("audit-content").textContent, /5,831/);
    byId("forecast-tab").click();
    byId("forecast-month").value = "2024-02";
    byId("forecast-text").value = Array(29).fill("100").join("\n");
    await submit("forecast-form");
    assert.equal(
      byId("forecast-results").hidden,
      false,
      byId("forecast-message").textContent,
    );
    assert.match(byId("forecast-content").textContent, /3,100/);
    byId("backtest-pv").value = "3100";
    await submit("backtest-form");
    assert.match(byId("backtest-form").textContent, /1\.000×/);
    assert.equal(byId("forecast-content").querySelectorAll("rect").length, 31);
  } else {
    byId("domain").value = "blog.diqigan.cn";
    await submit("lookup");
    const report = name.includes("-check") ? byId("snapshot") : byId("reports");
    assert.match(report.textContent, /3,269/);
  }
  assert.deepEqual(calls, []);
  console.log("Verified", name);
}
