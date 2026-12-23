import { ui } from "./locale.js";
import { dashboardPath, lookupHost } from "./dashboard-path.js";
import { trafficTarget } from "./traffic.js";

export function readSharedTarget(location) {
  const fragment = new URLSearchParams(location.hash.slice(1)).get("site");
  if (fragment) return fragment;
  const legacy = new URLSearchParams(location.search).get("url");
  if (legacy) return legacy;
  return lookupHost(location.pathname);
}

export function sharePath(value, english = false) {
  const url = trafficTarget(value);
  if (url.protocol === "https:" && url.pathname === "/")
    return dashboardPath(`/lookup/${url.hostname}`, english);
  return dashboardPath(`/#site=${encodeURIComponent(url.href)}`, english);
}

export async function readJsonResponse(response) {
  const type = response.headers.get("Content-Type") ?? "";
  const result = type.includes("application/json")
    ? await response.json().catch(() => null)
    : null;
  if (response.ok && result && typeof result === "object") return result;
  const message =
    result?.error ??
    (response.status === 403
      ? ui("查询请求被访问规则拒绝。请稍后重试。")
      : ui("查询服务暂时不可用，请稍后重试。"));
  throw new Error(message);
}
