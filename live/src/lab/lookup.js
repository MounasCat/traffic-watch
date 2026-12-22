// This is the only network path in the lab. Build the wire object here so a
// caller cannot accidentally include private PV data or the original CSV.
import { publicHost } from "../challenge-score.js";

export async function lookupHosts(hosts, signal, request = fetch) {
  const urls = hosts.map(publicHost);
  const body = JSON.stringify({ urls });
  if (new TextEncoder().encode(body).length > 4096)
    throw Object.assign(new Error("batchSize"), { code: "batchSize" });
  const response = await request("/api/v1/estimates/batch", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    credentials: "omit",
    referrerPolicy: "no-referrer",
    redirect: "error",
    signal,
    body,
  });
  if (!response.ok) {
    const code = response.status === 429 ? "limitTime" : "network";
    throw Object.assign(new Error(code), { code });
  }
  const result = await response.json();
  if (result?.apiVersion !== "v1" || !result.data?.items)
    throw Object.assign(new Error("response"), { code: "response" });
  return result.data.items;
}
