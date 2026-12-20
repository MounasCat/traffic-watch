// A runner needs only the public origin and Node 22+. All collection, validation,
// leases and persistence stay in the Worker. No browser, AI or repository write.
import { appendFile } from "node:fs/promises";
import { pathToFileURL } from "node:url";

const endpoints = {
  ranks: ["/api/ranks/refresh", 20, ["refreshed"]],
  sources: ["/api/updates/refresh", 40, ["failed", "review", "added"]],
};
const statusPath = "/api/updates/status";
const count = (value) => Number.isSafeInteger(value) && value >= 0;
function originFor(target) {
  const url = new URL(target);
  if (
    url.protocol !== "https:" ||
    url.username ||
    url.password ||
    url.pathname !== "/" ||
    url.search ||
    url.hash ||
    url.port
  )
    throw Error("Expected an HTTPS site origin");
  return url.origin;
}
async function call(fetcher, origin, path) {
  const get = path === statusPath;
  const res = await fetcher(origin + path, {
    method: get ? "GET" : "POST",
    redirect: "error",
    signal: AbortSignal.timeout(get ? 15000 : 75000),
    ...(get
      ? {}
      : { headers: { "Content-Type": "application/json" }, body: "{}" }),
  });
  if (!res.ok) throw Error("HTTP " + res.status);
  const data = await res.json();
  if (!data || typeof data !== "object") throw Error("Invalid response");
  return data;
}
function checkStatus(s) {
  if (
    !["native", "http"].includes(s.scheduler?.mode) ||
    !count(s.pending) ||
    !count(s.inFlight) ||
    !count(s.annual?.added) ||
    (s.annual.records !== undefined && !count(s.annual.records)) ||
    !/^\d{4}-\d{2}-\d{2}$/.test(s.dap?.period)
  )
    throw Error("Unexpected status schema");
  return s;
}
const safeError = (e) =>
  /^HTTP \d{3}$/.test(e?.message)
    ? e.message
    : e?.name === "TimeoutError"
      ? "timeout"
      : "invalid response or connection failure";

async function drain(name, send, expired) {
  const [path, limit, fields] = endpoints[name];
  const total = {
    batches: 0,
    checked: 0,
    ...Object.fromEntries(fields.map((k) => [k, 0])),
  };
  while (total.batches < limit && !expired()) {
    let batch;
    try {
      batch = await send(path);
    } catch (error) {
      return { ...total, error: safeError(error) };
    }
    if (
      !["checked", "pending", ...fields].every((k) => count(batch[k])) ||
      (name === "sources" && !count(batch.inFlight)) ||
      fields.some((k) => batch[k] > batch.checked)
    )
      return { ...total, error: "invalid batch" };
    total.batches++;
    for (const k of ["checked", ...fields]) total[k] += batch[k];
    total.pending = batch.pending;
    if (batch.inFlight) return { ...total, busy: true };
    if (!batch.pending) return total;
    if (!batch.checked) return { ...total, error: "queue stalled" };
  }
  return { ...total, error: "batch or time limit" };
}

export async function refreshSite(
  target,
  { fetcher = fetch, now = Date.now } = {},
) {
  const origin = originFor(target);
  const send = (path) => call(fetcher, origin, path);
  const before = checkStatus(await send(statusPath));
  if (before.scheduler.mode === "native") return { state: "native" };
  // Cap both the number and duration of writes, including when upstreams time out.
  const deadline = now() + 14 * 60_000;
  const [ranks, sources] = await Promise.all(
    Object.keys(endpoints).map((k) => drain(k, send, () => now() >= deadline)),
  );
  const after = checkStatus(await send(statusPath));
  const failures = [];
  for (const [name, result] of Object.entries({ ranks, sources })) {
    if (result.error) failures.push(name + " " + result.error);
    if (
      result.checked &&
      !(
        after.scheduler.lastHttp?.[name]?.finished >
        (before.scheduler.lastHttp?.[name]?.finished ?? 0)
      )
    )
      failures.push(name + " write not confirmed");
  }
  if (
    after.annual.added < before.annual.added + sources.added ||
    after.dap.period < before.dap.period
  )
    failures.push("stored data regressed");
  if (after.pending && !after.inFlight && !sources.busy)
    failures.push("source backlog");
  if (after.dap.outcome?.startsWith("failed:"))
    failures.push("DAP update failed");
  const partial =
    ranks.checked !== ranks.refreshed || sources.failed || sources.review;
  const state = failures.length
    ? "incomplete"
    : sources.busy || after.inFlight
      ? "busy"
      : partial
        ? "partial"
        : sources.checked || ranks.checked
          ? "updated"
          : "not-due";
  return {
    state,
    ranks,
    sources,
    annualAdded: after.annual.added,
    annualRecords: after.annual.records,
    dapPeriod: after.dap.period,
    pending: after.pending,
    inFlight: after.inFlight,
    failures,
  };
}

export function summary(result) {
  const { ranks: r, sources: s } = result;
  if (!r) return "站点已启用原生时钟，本次未触发 HTTP 更新。";
  return [
    "更新状态 " + result.state,
    "排名检查 " + r.checked + " 个，刷新 " + r.refreshed + " 个。",
    "来源检查 " +
      s.checked +
      " 项，年报新增 " +
      s.added +
      " 条，自动收录累计 " +
      result.annualAdded +
      " 条。失败 " +
      s.failed +
      " 项，待核实 " +
      s.review +
      " 项。",
    ...(result.annualRecords == null
      ? []
      : ["年报库共 " + result.annualRecords + " 条。"]),
    "DAP 截止 " +
      result.dapPeriod +
      "，来源待处理 " +
      result.pending +
      " 项，执行中 " +
      result.inFlight +
      " 项。",
    ...result.failures,
  ].join("\n\n");
}
if (
  process.argv[1] &&
  import.meta.url === pathToFileURL(process.argv[1]).href
) {
  try {
    const result = await refreshSite(process.env.TRAFFIC_WATCH_URL);
    const text = summary(result);
    console.log(text);
    if (process.env.GITHUB_STEP_SUMMARY)
      await appendFile(process.env.GITHUB_STEP_SUMMARY, text + "\n");
    if (result.state === "incomplete") process.exitCode = 1;
  } catch (error) {
    console.error("无法完成更新与回读。", safeError(error));
    process.exitCode = 1;
  }
}
