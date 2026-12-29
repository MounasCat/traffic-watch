// A public launch check. Only read our own published pages and fixed snapshots.
// Do not follow redirects to a login page or send a query to a live provider.
import assert from "node:assert/strict";

function deploymentOrigin(input) {
  const message =
    "Pass an HTTPS origin, or use HTTP on localhost for development.";
  assert.ok(URL.canParse(input), message);
  const url = new URL(input);
  const local = ["localhost", "127.0.0.1", "[::1]"].includes(url.hostname);
  assert.ok(
    url.href === url.origin + "/" &&
      (url.protocol === "https:" || (local && url.protocol === "http:")),
    message,
  );
  return url.origin;
}

export async function checkDeployment(input, request = fetch) {
  const origin = deploymentOrigin(input);
  async function read(path, type, options = {}) {
    const response = await request(origin + path, {
      ...options,
      redirect: "manual",
      signal: AbortSignal.timeout(15000),
    });
    assert.equal(
      response.status,
      200,
      path + " returned HTTP " + response.status,
    );
    assert.equal(
      response.headers.get("content-type")?.split(";")[0],
      type,
      path + " expected " + type,
    );
    return response;
  }

  function verifyDashboard(html, path) {
    const lang = path === "/" ? "zh-CN" : "en";
    for (const fragment of [
      '<html lang="' + lang + '"',
      'src="/traffic.js"',
      'href="/traffic.css"',
      'id="traffic-form"',
      'id="preview-hour"',
      'id="traffic-chart"',
      'id="month-history"',
      'id="history-download"',
      lang === "en" ? "Monthly pageviews" : "月度浏览量",
      ...[
        "overview",
        "annual",
        "compare",
        "watch",
        "models",
        "catalog",
        "how",
      ].map((name) => 'data-view="' + name + '"'),
      lang === "en" ? 'href="/en/compare"' : 'href="/en"',
    ])
      assert.ok(html.includes(fragment), path + " missing " + fragment);
  }

  const api = "/api/v1";
  const spec = await (
    await read(api + "/openapi.json", "application/json")
  ).json();
  assert.match(spec.openapi, /^3\.1\./);
  for (const name of ["traffic", "estimates", "history", "structure"])
    assert.ok(spec.paths?.[api + "/" + name]?.get, "Missing GET " + name);

  const batch = api + "/estimates/batch";
  assert.equal(spec.paths?.[batch]?.post?.operationId, "comparePageviews");

  const map = await (await read("/sitemap.xml", "application/xml")).text();
  for (const path of [
    "/",
    "/en",
    "/en/check",
    "/en/compare",
    "/blind",
    "/en/blind",
    "/stability",
    "/en/stability",
    "/lab",
    "/en/lab",
    "/challenge",
    "/guide",
    "/en/challenge",
    "/en/guide",
  ]) {
    const page = origin + path;
    const image =
      origin +
      (path.endsWith("/stability")
        ? "/stability"
        : path.endsWith("/blind")
          ? "/blind"
          : "/social") +
      (path.startsWith("/en") ? "-en.jpg" : ".jpg");
    assert.ok(
      map.includes("<loc>" + page + "</loc>"),
      "Missing sitemap entry " + path,
    );
    const html = await (await read(path, "text/html")).text();
    assert.ok(
      html.includes(`rel="canonical" href="${page}"`),
      "Wrong canonical URL on " + path,
    );
    assert.ok(
      html.includes(`property="og:image" content="${image}"`),
      "Wrong sharing image on " + path,
    );
    const saved = path === "/en/compare";
    if (path === "/" || path === "/en") {
      verifyDashboard(html, path);
    }
    if (path === "/en/check") {
      assert.ok(
        html.includes('id="lookup"') && html.includes('src="/english.js"'),
      );
    }
    if (path.endsWith("/blind")) {
      for (const id of [
        "lookup",
        "archive",
        "pv",
        "csv",
        "localFile",
        "shareCase",
        "cutoff",
        "nestedHits",
      ])
        assert.ok(html.includes('id="' + id + '"'));
      assert.ok(html.includes('src="/blind.js"'));
      assert.ok(html.includes('href="/blind.css"'));
    }
    if (path.endsWith("/stability")) {
      assert.ok(
        html.includes(
          'lang="' + (path.startsWith("/en") ? "en" : "zh-CN") + '"',
        ),
      );
      for (const id of [
        "sample",
        "point",
        "slider",
        "plot",
        "hits",
        "measurements",
        "download",
        "copy",
      ])
        assert.ok(html.includes('id="' + id + '"'));
      assert.equal(html.match(/data-month="/g)?.length, 13);
      assert.equal(html.match(/<option /g)?.length, 38);
      assert.ok(html.includes('src="/stability.js"'));
      assert.ok(html.includes('href="/stability.css"'));
      assert.ok(html.includes('id="hits">1</span>'));
    }
    if (path.endsWith("/lab")) {
      for (const id of ["audit-text", "forecast-text", "forecast-month"])
        assert.ok(html.includes('id="' + id + '"'));
      assert.ok(
        html.includes('src="/lab.js"') && html.includes('href="/lab.css"'),
      );
    }
    if (saved) {
      assert.ok(html.includes('src="/dashboard.js"'));
      assert.ok(html.includes('href="/dashboard.css"'));
      assert.ok(html.includes('id="sample"'));
      assert.ok(!html.includes("{{DashboardExample}}"));
    }
    for (const lang of saved || path === "/en/check"
      ? ["en", "x-default"]
      : ["en", "zh-CN", "x-default"]) {
      assert.ok(
        html.includes(`rel="alternate" hreflang="${lang}"`),
        "Missing language " + lang + " on " + path,
      );
    }
  }
  const alias = await (await read("/en/dashboard", "text/html")).text();
  verifyDashboard(alias, "/en/dashboard");
  assert.ok(alias.includes('rel="canonical" href="' + origin + '/en"'));
  assert.ok(alias.includes('name="robots" content="noindex,follow"'));
  const trafficJs = await (await read("/traffic.js", "text/javascript")).text();
  assert.ok(trafficJs.includes("/api/traffic"));
  assert.ok(trafficJs.includes("includeHistory"));
  const trafficCss = await (await read("/traffic.css", "text/css")).text();
  assert.ok(trafficCss.includes("#history-bars"));
  await (await read("/blind.css", "text/css")).text();
  await (await read("/blind.js", "text/javascript")).text();
  await (await read("/blind-metrics.js", "text/javascript")).text();
  await (await read("/stability.css", "text/css")).text();
  await (await read("/stability.js", "text/javascript")).text();
  const path = api + "/structure?url=ameow.xyz";
  const lookup = await read(path, "application/json");
  const saved = (await lookup.json()).data;
  assert.equal(saved.status, "estimated");
  assert.equal(saved.estimate.value, 2477);
  assert.equal(saved.provenance, "locked");
  assert.equal(saved.activity.value, 2437);
  const file = await read("/traffic-watch-check-url.html", "text/html");
  assert.match(file.headers.get("content-disposition"), /attachment/);
  const raw = await file.text();
  assert.match(raw, /connect-src 'none'/);
  assert.doesNotMatch(raw, /unsafe-inline|blind-metrics|id="shareCase"/);
  assert.match(raw, /script-src 'sha256-/);
  assert.match(raw, /style-src 'sha256-/);
  assert.match(raw, /id="localFile"/);
  assert.match(raw, /--save-json estimate\.json/);
  const labJs = await (await read("/lab.js", "text/javascript")).text();
  assert.ok(labJs.includes("/api/v1/estimates/batch"));
  await (await read("/lab.css", "text/css")).text();
  const dashboardJs = await (
    await read("/dashboard.js", "text/javascript")
  ).text();
  assert.ok(dashboardJs.includes("/api/v1/traffic"));
  await (await read("/dashboard.css", "text/css")).text();
  for (const path of [
    "/social.jpg",
    "/social-en.jpg",
    "/blind.jpg",
    "/blind-en.jpg",
    "/stability.jpg",
    "/stability-en.jpg",
  ]) {
    const cover = await (await read(path, "image/jpeg")).bytes();
    assert.ok(cover[0] === 0xff && cover[1] === 0xd8, "Invalid JPEG header");
  }

  async function example(domain) {
    const res = await read(
      api + "/estimates?url=" + domain,
      "application/json",
    );
    const { data } = await res.json();
    assert.equal(data.domain, domain);
    assert.equal(data.metric, "pageviews");
    return data;
  }
  const measured = await example("pengs.top");
  assert.equal(measured.status, "measured");
  assert.equal(measured.observation.value, 2301);
  assert.equal(measured.estimates.length, 0);
  const estimated = await example("blog.diqigan.cn");
  assert.equal(estimated.status, "estimated");
  assert.equal(estimated.observation, null);
  const { low, value, high } = estimated.estimates[0];
  assert.deepEqual([low, value, high], [524, 3269, 11862]);

  const history = await (
    await read(
      api + "/history?url=zh.wikipedia.org&month=2026-11",
      "application/json",
    )
  ).json();
  assert.equal(history.data.scope, "project");
  assert.equal(history.data.timeZone, "UTC");
  assert.equal(history.data.months.length, 1);
  assert.equal(history.data.months[0].value, 328023200);
  const counter = await (
    await read(api + "/history?url=gorpeln.top", "application/json")
  ).json();
  assert.deepEqual(counter.data.hosts, ["gorpeln.top"]);
  assert.equal(counter.data.timeZone, "Asia/Shanghai");
  assert.equal(counter.data.months.length, 13);
  assert.equal(counter.data.months[0].month, "2025-11");
  assert.equal(counter.data.months[0].value, 793);
  assert.equal(
    counter.data.months.find((r) => r.month === "2026-01").value,
    1591,
  );

  // Compare two known, single-host measurements. Repeating a host must not
  // change either the quota cost or the positions in the comparison.
  const reply = await read(batch, "application/json", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      urls: ["www.nasa.gov", "www.nih.gov", "www.nasa.gov"],
    }),
  });
  const { data } = await reply.json();
  assert.equal(data.uniqueHosts, 2);
  assert.equal(data.counts.measured, 2);
  assert.equal(data.items.length, 3);
  assert.deepEqual(data.items[0], data.items[2]);
  assert.equal(data.comparisons.length, 1);
  assert.equal(data.comparisons[0].basis, "DAP");
  assert.deepEqual(
    data.comparisons[0].entries.map((row) => row.index).sort(),
    [0, 1],
  );
}

if (import.meta.main) {
  try {
    await checkDeployment(process.argv[2]);
    console.log(
      "Verified OpenAPI, sitemap, fourteen pages, shared dashboards and owner tools, six social images and the offline checker, two monthly archives, two PV examples and a batch comparison.",
    );
  } catch (error) {
    console.error("Deployment check failed:", error.message);
    process.exitCode = 1;
  }
}
