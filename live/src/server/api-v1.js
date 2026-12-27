// Public read-only adapter. Keep CORS, response shapes and error codes here so
// changes to the dashboard or its private management endpoints don't leak out.
import { Problem } from "../public-url.js";
import { trafficTarget } from "../traffic.js";
import { BudgetExceeded, takeBudget } from "./budget.js";
import { pageviewSnapshot } from "./estimates.js";
import { body, json, response } from "./http.js";
import { queryStructure } from "./structure.js";
import { queryHistory } from "./history.js";
import { queryBatch } from "./batch.js";
import { queryTraffic } from "./query.js";
import { trafficResponse } from "./reports.js";
import spec from "./openapi.json" with { type: "json" };

const specPath = "/api/v1/openapi.json";
const trafficPath = "/api/v1/traffic";
const estimatePath = "/api/v1/estimates";
const structurePath = "/api/v1/structure";
const historyPath = "/api/v1/history";
const batchPath = "/api/v1/estimates/batch";
const errorCodes = {
  400: "invalid_request",
  404: "not_found",
  405: "method_not_allowed",
  413: "payload_too_large",
  415: "unsupported_media_type",
  429: "rate_limited",
  500: "internal_error",
};

async function parameters(request, url) {
  let input;
  if (request.method === "POST") {
    if (url.search) throw new Problem("POST 请求的参数只能放在 JSON 对象中。");
    input = await body(request);
    if (!input || typeof input !== "object" || Array.isArray(input))
      throw new Problem("请发送一个 JSON 对象。");
  } else {
    // URLSearchParams.get() silently picks the first value. Reject ambiguous
    // inputs so proxies and API clients cannot disagree on the target.
    input = Object.fromEntries(url.searchParams);
    if (Object.keys(input).length !== url.searchParams.size)
      throw new Problem("查询参数不能重复。");
  }
  if (url.pathname === historyPath) return input;
  const traffic = url.pathname === trafficPath;
  const fields = traffic ? ["url", "scope"] : ["url"];
  if (Object.keys(input).some((key) => !fields.includes(key)))
    throw new Problem("不支持该查询参数。");
  if (typeof input.url !== "string" || input.url.length > 512)
    throw new Problem("请提供不超过 512 个字符的公网网址。");
  const { scope = "all" } = input;
  if (traffic && !spec.components.schemas.Scope.enum.includes(scope))
    throw new Problem("scope 只接受 all、traffic 或 references。");
  return { url: input.url, scope };
}

async function lookup(request, env, url) {
  if (url.pathname === batchPath) {
    if (url.search) throw new Problem("POST 请求的参数只能放在 JSON 对象中。");
    return queryBatch(env, request, await body(request));
  }
  const input = await parameters(request, url);
  if (url.pathname === structurePath)
    return queryStructure(env, request, input);
  if (url.pathname === historyPath) return queryHistory(env, request, input);
  if (url.pathname === trafficPath) {
    // queryTraffic already charges the shared HTTP/MCP budget exactly once.
    const result = await queryTraffic(env, request, input.url, input.scope);
    return trafficResponse(result, input.scope);
  }
  const target = trafficTarget(input.url);
  if (target.pathname !== "/")
    throw new Problem("浏览量估算只接受域名或网站首页。");
  await takeBudget(env.DB, request, "query");
  return pageviewSnapshot(target);
}

function failure(error, id) {
  const known =
    error instanceof Problem && Object.hasOwn(errorCodes, error.status);
  const status = known ? error.status : 500;
  // Correlate failures without logging user paths, provider responses or keys.
  if (!known) console.error("Traffic API error", id);
  const message = known ? error.message : "流量查询遇到服务错误，请稍后重试。";
  const res = json(
    {
      apiVersion: "v1",
      error: { code: errorCodes[status], message, requestId: id },
    },
    status,
  );
  if (error instanceof BudgetExceeded)
    res.headers.set("Retry-After", String(error.seconds));
  return res;
}

export async function publicApi(request, env, url) {
  const id = crypto.randomUUID();
  const specRequest = url.pathname === specPath;
  const methods = specRequest
    ? ["GET", "HEAD", "OPTIONS"]
    : url.pathname === batchPath
      ? ["POST", "OPTIONS"]
      : ["GET", "POST", "OPTIONS"];
  const allow = methods.join(", ");
  let res;
  try {
    if (
      ![
        trafficPath,
        estimatePath,
        batchPath,
        historyPath,
        structurePath,
        specPath,
      ].includes(url.pathname)
    )
      throw new Problem("没有这个公开接口。", 404);
    if (!methods.includes(request.method))
      throw new Problem("该接口不支持此 HTTP 方法。", 405);
    if (request.method === "OPTIONS") {
      res = response(null, "text/plain", 204);
      res.headers.set("Allow", allow);
      res.headers.set("Access-Control-Allow-Methods", allow);
      res.headers.set("Access-Control-Allow-Headers", "Content-Type");
      res.headers.set("Access-Control-Max-Age", "600");
    } else if (specRequest) {
      res = json(spec);
    } else {
      res = json({ apiVersion: "v1", data: await lookup(request, env, url) });
    }
  } catch (error) {
    res = failure(error, id);
    if (res.status === 405) res.headers.set("Allow", allow);
  }
  res.headers.set("Access-Control-Allow-Origin", "*");
  res.headers.set(
    "Access-Control-Expose-Headers",
    "X-Request-Id, Retry-After, Allow",
  );
  res.headers.set("X-Request-Id", id);
  return request.method === "HEAD"
    ? new Response(null, { status: res.status, headers: res.headers })
    : res;
}
