import { annualIndexFor } from "../cn-reports.js";
import { takeBudget } from "./budget.js";
import { activity, recordBatch } from "../scheduler.js";
import { refreshSources, updateStatus } from "../updates.js";
import { refresh } from "../watch.js";
import { Problem } from "../public-url.js";
import { body, json } from "./http.js";

export async function maintenance(request, env, path) {
  const method = request.method;
  const native = env.UPDATE_MODE === "native";
  if (method === "GET" && path === "/api/updates/status") {
    const [state, scheduler, records] = await Promise.all([
      updateStatus(env.DB),
      activity(env.DB, native),
      annualIndexFor(env.DB),
    ]);
    // Keep total as an alias for jobs for older clients. A job can be a directory or a PDF.
    const annual = {
      ...state.annual,
      jobs: state.annual.total,
      records: records.length,
    };
    return json({ ...state, annual, scheduler });
  }
  if (
    method === "POST" &&
    (path === "/api/updates/refresh" || path === "/api/ranks/refresh")
  ) {
    if (native) throw new Problem("本站已启用内部定时更新。", 403);
    const input = await body(request);
    if (
      !input ||
      typeof input !== "object" ||
      Array.isArray(input) ||
      Object.keys(input).length
    )
      throw new Problem("更新仅接受空对象。");
    await takeBudget(env.DB, request, "refresh");
    const ranks = path === "/api/ranks/refresh";
    const started = Date.now();
    const result = await (ranks ? refresh : refreshSources)(env.DB, started);
    await recordBatch(env.DB, ranks ? "ranks" : "sources", started, result);
    return json(result);
  }
  return null;
}
