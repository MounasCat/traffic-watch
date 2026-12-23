import { BudgetExceeded, takeBudget } from "./server/budget.js";
import { recordQuiz, taggedArrival } from "./server/quiz.js";
import { scheduled } from "./scheduler.js";
import { servePage, serveAsset } from "./server/assets.js";
import { body, json, readText } from "./server/http.js";
import { publicApi } from "./server/api-v1.js";
import { mcp } from "./server/mcp.js";
import { queryTraffic } from "./server/query.js";
import { monthlyHistory } from "./monthly-history.js";
import { maintenance } from "./server/maintenance.js";
import { watch } from "./watch.js";
import { annualIndexFor } from "./cn-reports.js";
import { Problem } from "./public-url.js";
import { sharePath } from "./navigation.js";
import {
  collect,
  countPage,
  setupResponse,
  startSetup,
  trafficTarget,
  verifySite,
} from "./traffic.js";

async function route(request, env, ctx) {
  const url = new URL(request.url);
  const path = url.pathname;
  const method = request.method;
  if (path === "/events/quiz") return recordQuiz(request, env.DB);
  if (path === "/api/v1" || path.startsWith("/api/v1/"))
    return publicApi(request, env, url);
  if (method === "GET" || method === "HEAD") {
    const page = servePage(url, method);
    if (page && method === "GET") {
      const arrival = taggedArrival(request, url, env.DB);
      if (arrival)
        ctx.waitUntil(
          arrival.catch(() => console.error("Arrival write failed")),
        );
      ctx.waitUntil(
        countPage(env.DB, url.hostname).catch(() =>
          console.error("Pageview write failed"),
        ),
      );
    }
    if (page) return page;
    const asset = serveAsset(url, method);
    if (asset) return asset;
  }
  if (method === "GET" && path === "/api/annual")
    return json(await annualIndexFor(env.DB));
  if (path.startsWith("/api/updates/") || path === "/api/ranks/refresh") {
    const result = await maintenance(request, env, path);
    if (result) return result;
  }
  if (method === "POST" && path === "/api/watch") {
    const input = await body(request);
    await takeBudget(env.DB, request, "manage");
    return json(await watch(env.DB, input));
  }
  if (path === "/api/traffic" && ["GET", "POST"].includes(method)) {
    const input =
      method === "POST"
        ? await body(request)
        : { url: url.searchParams.get("url") };
    const data = await queryTraffic(env, request, input?.url, input?.scope);
    // Only the dashboard requests the archive, alongside the main result.
    // This adds no provider request and leaves the public reports unchanged.
    if (input?.includeHistory === true && input.scope !== "references") {
      const history = monthlyHistory(new URL(data.targetUrl));
      if (history.status === "measured") data.monthlyHistory = history;
    }
    return json(data);
  }
  if (
    method === "POST" &&
    ["/api/traffic/setup", "/api/traffic/verify"].includes(path)
  ) {
    const input = await body(request);
    const target = trafficTarget(input?.url);
    if (input?.public !== true)
      throw new Problem("请确认该站点的汇总量可以公开查询。");
    await takeBudget(env.DB, request, "manage");
    const site = path.endsWith("/setup")
      ? await startSetup(
          env.DB,
          target,
          request.headers.get("CF-Connecting-IP") || "anonymous",
          url.hostname,
        )
      : await verifySite(env.DB, target);
    return json(setupResponse(site, url.origin));
  }
  if (method === "POST" && path === "/api/traffic/collect") {
    const origin = request.headers.get("Origin");
    const okay = await collect(
      env.DB,
      (await readText(request, 64)).trim(),
      origin,
    );
    if (!okay) throw new Problem("采集来源与已验证站点不匹配。", 403);
    return new Response(null, {
      status: 204,
      headers: { "Access-Control-Allow-Origin": origin, Vary: "Origin" },
    });
  }
  if (path === "/mcp") return mcp(request, env);
  const legacy = /^\/site\/([a-f0-9]{32})$/.exec(path);
  if (method === "GET" && legacy) {
    const target = await env.DB.prepare("SELECT url FROM targets WHERE id = ?")
      .bind(legacy[1])
      .first();
    return Response.redirect(
      target ? new URL(sharePath(target.url), url) : new URL("/", url),
      302,
    );
  }
  throw new Problem("页面没有找到。", 404);
}

export default {
  scheduled,
  async fetch(request, env, ctx) {
    try {
      return await route(request, env, ctx);
    } catch (error) {
      if (error instanceof BudgetExceeded) return error.response();
      if (error instanceof Problem)
        return json({ error: error.message }, error.status);
      // Provider exceptions may include a URL with an API key.
      console.error("Unexpected worker error");
      return json({ error: "流量查询遇到服务错误，请稍后重试。" }, 500);
    }
  },
};
